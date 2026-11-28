"""Assignment 3 (Jorell, J3-PDF-02 part 2): PDF Signature Verification & Anti-ISA Engine.

Implements steps 1-4 of the verification specification (implementation plan §1.7):
1. Format & size validation (%PDF- header, size <= 10 MB, readable by pypdf)
2. Single signature field validation (FT == /Sig, SubFilter == /adbe.pkcs7.detached)
3. ByteRange validation ([0, a, b, c], exact gap boundaries <...>)
   - Anti-Incremental Saving Attack (ISA) & Shadow Attack: checks b + c == len(file).
     If b + c < len(file), returns MODIFIED_AFTER_SIGNING.
4. Raw hex /Contents consistency check with pypdf parsed contents.
5-9. Delegates CMS cryptographic verification to kyc.cms.parse_and_verify.
"""
import io
import re
import hashlib
from datetime import datetime
from typing import Any, Dict, Optional

import pypdf
from asn1crypto import cms as asn1_cms

from . import cms

MAX_PDF_SIZE = 10_000_000


def _result(
    status: str,
    reason: Optional[str] = None,
    signer: Optional[str] = None,
    fingerprint: Optional[str] = None,
    signed_at: Optional[str] = None,
) -> Dict[str, Any]:
    return {
        'status': status,
        'reasons': [reason] if reason else [],
        'signer': signer,
        'fingerprint': fingerprint,
        'signed_at': signed_at,
    }


def _try_extract_signer_meta(raw_contents: bytes) -> Dict[str, Optional[str]]:
    """Attempts to extract signer CN, SPKI fingerprint, and signingTime from raw CMS.
    
    Used to enrich metadata even when the document was modified after signing or invalid.
    """
    meta: Dict[str, Optional[str]] = {'signer': None, 'fingerprint': None, 'signed_at': None}
    try:
        c_info = asn1_cms.ContentInfo.load(raw_contents)
        if c_info['content_type'].native != 'signed_data':
            return meta
        signed_data = c_info['content']
        signer_info = signed_data['signer_infos'][0]
        sid = signer_info['sid'].chosen
        certs = signed_data['certificates']
        signer_cert = next(
            (c.chosen for c in certs
             if c.name == 'certificate' and c.chosen.serial_number == sid['serial_number'].native),
            None
        )
        if signer_cert is not None:
            meta['signer'] = signer_cert.subject.native.get('common_name')
            meta['fingerprint'] = hashlib.sha256(signer_cert.public_key.dump()).hexdigest()

        attrs = cms._attributes(signer_info)
        st = attrs.get('signing_time')
        if st is not None and isinstance(st.native, datetime):
            meta['signed_at'] = st.native.isoformat()
    except Exception:
        pass
    return meta


def extract_signature(pdf_bytes: bytes) -> Dict[str, Any]:
    """Reads /ByteRange and /Contents from raw bytes and pypdf object tree.
    
    Enforces verification rules 1-4. Returns an extraction dictionary with status 'EXTRACTED'
    on success, or a result dictionary with status 'NOT_SIGNED', 'MALFORMED', or
    'MODIFIED_AFTER_SIGNING' on failure.
    """
    if not isinstance(pdf_bytes, (bytes, bytearray)) or not pdf_bytes.startswith(b'%PDF-'):
        return _result('NOT_SIGNED', 'Berkas bukan PDF yang valid atau kosong.')

    if len(pdf_bytes) > MAX_PDF_SIZE:
        return _result('MALFORMED', 'Ukuran berkas melebihi batas maksimum 10 MB.')

    try:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes), strict=True)
    except Exception as exc:
        return _result('MALFORMED', f'Struktur berkas PDF tidak dapat dibaca: {exc}')

    if reader.is_encrypted:
        return _result('MALFORMED', 'PDF terenkripsi tidak didukung untuk verifikasi tanda tangan.')

    # Step 2: Exactly one /Sig field
    fields = reader.get_fields() or {}
    sig_fields = [f for f in fields.values() if f.get('/FT') == '/Sig']

    # Fallback to catalog AcroForm inspection if fields map is empty
    if not sig_fields and '/Root' in reader.trailer:
        root = reader.trailer['/Root'].get_object()
        if '/AcroForm' in root:
            acro = root['/AcroForm'].get_object()
            acro_fields = acro.get('/Fields') or []
            for f_ref in acro_fields:
                f_obj = f_ref.get_object() if hasattr(f_ref, 'get_object') else f_ref
                if isinstance(f_obj, dict) and f_obj.get('/FT') == '/Sig':
                    sig_fields.append(f_obj)

    if not sig_fields:
        return _result('NOT_SIGNED', 'Dokumen tidak memiliki tanda tangan digital.')

    if len(sig_fields) > 1:
        return _result('MALFORMED', 'Dokumen memiliki lebih dari satu tanda tangan digital (hanya 1 didukung).')

    sig_field = sig_fields[0]
    sig_dict = sig_field.get('/V')
    if hasattr(sig_dict, 'get_object'):
        sig_dict = sig_dict.get_object()

    if not isinstance(sig_dict, dict):
        return _result('NOT_SIGNED', 'Field tanda tangan tidak memiliki kamus nilai (/V).')

    if sig_dict.get('/SubFilter') != '/adbe.pkcs7.detached':
        return _result('MALFORMED', f"SubFilter '{sig_dict.get('/SubFilter')}' tidak diizinkan; hanya /adbe.pkcs7.detached.")

    if sig_dict.get('/Filter') != '/Adobe.PPKLite':
        return _result('MALFORMED', f"Filter '{sig_dict.get('/Filter')}' tidak diizinkan; hanya /Adobe.PPKLite.")

    # Step 3: ByteRange validation & Anti-ISA
    byte_range = sig_dict.get('/ByteRange')
    if not byte_range or len(byte_range) != 4:
        return _result('MALFORMED', 'Format /ByteRange pada tanda tangan tidak valid.')

    try:
        a0, len0, a1, len1 = (int(x) for x in byte_range)
    except (ValueError, TypeError):
        return _result('MALFORMED', 'Nilai /ByteRange harus berupa 4 bilangan bulat.')

    if a0 != 0 or len0 <= 0 or a1 <= len0 or len1 <= 0:
        return _result('MALFORMED', 'Nilai offset /ByteRange tidak valid atau tumpang tindih.')

    # Check boundaries of the /Contents gap: file[len0] must be '<' and file[a1 - 1] must be '>'
    if len0 >= len(pdf_bytes) or a1 > len(pdf_bytes):
        return _result('MALFORMED', 'Offset /ByteRange berada di luar rentang berkas.')

    if pdf_bytes[len0:len0 + 1] != b'<' or pdf_bytes[a1 - 1:a1] != b'>':
        return _result('MALFORMED', 'Celah /ByteRange tidak persis membatasi string heksadesimal /Contents.')

    raw_hex_bytes = pdf_bytes[len0 + 1:a1 - 1].strip()
    try:
        raw_contents_bytes = bytes.fromhex(raw_hex_bytes.decode('ascii'))
    except (ValueError, UnicodeDecodeError):
        return _result('MALFORMED', 'Isi celah /Contents bukan representasi heksadesimal yang valid.')

    meta = _try_extract_signer_meta(raw_contents_bytes)

    # CRITICAL Anti-ISA Check: b + c == len(pdf_bytes)
    # If b + c < len(pdf_bytes), content has been appended after the signature was generated
    if a1 + len1 < len(pdf_bytes):
        return _result(
            'MODIFIED_AFTER_SIGNING',
            'Ditemukan byte tambahan setelah tanda tangan (indikasi Incremental Saving Attack atau modifikasi lanjutan).',
            **meta
        )

    if a1 + len1 > len(pdf_bytes):
        return _result('MALFORMED', 'Rentang ByteRange melebihi panjang berkas PDF.')

    # Step 4: Consistency check between raw hex contents and pypdf parsed contents
    pypdf_contents = sig_dict.get('/Contents')
    if pypdf_contents is None:
        return _result('MALFORMED', 'Field /Contents tidak ditemukan oleh parser PDF.')

    pypdf_contents_bytes = bytes(pypdf_contents)
    if raw_contents_bytes != pypdf_contents_bytes:
        return _result('MALFORMED', 'Isi /Contents mentah berbeda dengan hasil bacaan parser PDF.')

    # Digest calculation over byte range
    content_digest = hashlib.sha256(pdf_bytes[0:len0] + pdf_bytes[a1:a1 + len1]).digest()

    return {
        'status': 'EXTRACTED',
        'byte_range': [a0, len0, a1, len1],
        'raw_contents': raw_contents_bytes,
        'content_digest': content_digest,
        'sig_dict': sig_dict,
        **meta,
    }


def verify_pdf(pdf_bytes: bytes, ca_der: Optional[bytes]) -> Dict[str, Any]:
    """Executes the complete verification suite according to specification §1.7.
    
    1-4: Checks PDF structure, single signature, ByteRange boundaries, Anti-ISA, contents consistency.
    5-9: Delegates CMS SignedData parsing, certificate chain validation, and RSASSA verification to kyc.cms.
    """
    extraction = extract_signature(pdf_bytes)
    if extraction['status'] != 'EXTRACTED':
        return _result(
            extraction['status'],
            extraction['reasons'][0] if extraction.get('reasons') else None,
            signer=extraction.get('signer'),
            fingerprint=extraction.get('fingerprint'),
            signed_at=extraction.get('signed_at'),
        )

    return cms.parse_and_verify(
        extraction['raw_contents'],
        extraction['content_digest'],
        ca_der,
    )
