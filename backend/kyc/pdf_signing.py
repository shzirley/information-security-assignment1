"""Assignment 3 (Jorell, J3-PDF-01 & J3-PDF-02): PDF Incremental Signing Engine.

ISO 32000 digital signature preparation and embedding for /adbe.pkcs7.detached.
Written by the team without external high-level signature libraries:
- Normalization via pypdf (classic xref table)
- Assert signable (rejects encrypted, pre-existing /Sig, and /SigFlags)
- Manual incremental update generation (ISO 32000-1 §7.5.6 and §12.8)
- Exact ByteRange placeholder placement and fixed-width patching
- Digest calculation over byte ranges [0, a] and [b, L-b]
- Embedding CMS SignedData hex string into the /Contents gap
"""
import io
import re
import hashlib
from datetime import datetime, timezone
from typing import List, Tuple

import pypdf
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    IndirectObject,
    NameObject,
    NumberObject,
)

MAX_PDF_SIZE = 10_000_000
CONTENTS_HEX_LEN = 16384  # 8192 bytes = 16384 hex chars
MAX_CMS_SIZE = 8192
BYTERANGE_PLACEHOLDER = b'[0 ########## ########## ##########]'


def _pdf_escape_string(text: str) -> str:
    """Escapes special characters in PDF literal string syntax: ( ... )."""
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _pdf_date_format(dt: datetime | None = None) -> str:
    """Formats datetime according to PDF date specification: D:YYYYMMDDHHmmSS+00'00'."""
    if dt is None:
        dt = datetime.now(timezone.utc)
    return dt.strftime("D:%Y%m%d%H%M%S+00'00'")


def normalize(pdf_bytes: bytes) -> bytes:
    """Normalizes PDF by re-writing with pypdf using classic xref tables.
    
    Strict validation ensures clean xref offsets for subsequent incremental updates.
    """
    if not pdf_bytes.startswith(b'%PDF-'):
        raise ValueError('File bukan berkas PDF yang valid (header %PDF- tidak ditemukan).')
    if len(pdf_bytes) > MAX_PDF_SIZE:
        raise ValueError('Ukuran PDF melebihi batas 10 MB.')

    try:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes), strict=True)
    except Exception as exc:
        raise ValueError(f'Struktur PDF tidak dapat dibaca dengan aman: {exc}') from exc

    if reader.is_encrypted:
        raise ValueError('PDF terenkripsi tidak didukung untuk penandatanganan.')

    writer = pypdf.PdfWriter(clone_from=reader)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def assert_signable(pdf_bytes: bytes) -> None:
    """Validates that the PDF is suitable for a single digital signature.
    
    Rejects:
    - Non-PDF headers or files exceeding 10 MB
    - Encrypted PDFs
    - PDFs that already contain a /Sig field or active /SigFlags
    """
    if not pdf_bytes.startswith(b'%PDF-'):
        raise ValueError('File bukan berkas PDF yang valid.')
    if len(pdf_bytes) > MAX_PDF_SIZE:
        raise ValueError('Ukuran PDF melebihi batas 10 MB.')

    try:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes), strict=True)
    except Exception as exc:
        raise ValueError(f'Struktur PDF tidak dapat dibaca dengan aman: {exc}') from exc

    if reader.is_encrypted:
        raise ValueError('PDF terenkripsi tidak dapat ditandatangani.')

    # Check existing signature fields in Form AcroForm
    fields = reader.get_fields()
    if fields:
        for field_name, field in fields.items():
            if field.get('/FT') == '/Sig':
                raise ValueError('PDF sudah memiliki tanda tangan digital (hanya 1 tanda tangan diizinkan).')

    # Check trailer Catalog /AcroForm /SigFlags
    if '/Root' in reader.trailer:
        root = reader.trailer['/Root'].get_object()
        if '/AcroForm' in root:
            acro = root['/AcroForm'].get_object()
            sig_flags = acro.get('/SigFlags')
            if isinstance(sig_flags, int) and (sig_flags & 1 != 0 or sig_flags & 2 != 0):
                raise ValueError('PDF sudah memiliki konfigurasi SigFlags tanda tangan.')
            existing_fields = acro.get('/Fields')
            if isinstance(existing_fields, (list, ArrayObject)):
                for f_ref in existing_fields:
                    f_obj = f_ref.get_object() if hasattr(f_ref, 'get_object') else None
                    if isinstance(f_obj, dict) and f_obj.get('/FT') == '/Sig':
                        raise ValueError('PDF sudah memiliki field tanda tangan di AcroForm.')


def prepare_incremental_update(
    pdf_bytes: bytes,
    signer_name: str,
    reason: str,
    location: str = 'VELTRIX BankKYC',
    signing_time: datetime | None = None,
) -> Tuple[bytes, List[int]]:
    """Appends an ISO 32000 incremental update containing a signature dictionary & widget.
    
    Returns:
        (prepared_pdf_bytes, byte_range)
    where byte_range is [0, a, b, L-b].
    """
    assert_signable(pdf_bytes)

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes), strict=True)
    size = reader.trailer['/Size']
    root_id = reader.trailer['/Root'].indirect_reference.idnum
    page_id = reader.pages[0].indirect_reference.idnum

    sig_id = size
    widget_id = size + 1
    new_size = size + 2

    # Find previous startxref offset
    matches = list(re.finditer(rb'startxref\s+(\d+)\s+%%EOF', pdf_bytes))
    if not matches:
        raise ValueError('Penanda startxref tidak ditemukan dalam PDF.')
    prev_startxref = int(matches[-1].group(1))

    # Signature and Annotation Objects
    contents_placeholder = '0' * CONTENTS_HEX_LEN
    m_date = _pdf_date_format(signing_time)
    safe_signer = _pdf_escape_string(signer_name)
    safe_reason = _pdf_escape_string(reason)
    safe_location = _pdf_escape_string(location)

    sig_obj = (
        f"{sig_id} 0 obj\n"
        f"<<\n"
        f"  /Type /Sig\n"
        f"  /Filter /Adobe.PPKLite\n"
        f"  /SubFilter /adbe.pkcs7.detached\n"
        f"  /ByteRange {BYTERANGE_PLACEHOLDER.decode('ascii')}\n"
        f"  /Contents <{contents_placeholder}>\n"
        f"  /M ({m_date})\n"
        f"  /Name ({safe_signer})\n"
        f"  /Reason ({safe_reason})\n"
        f"  /Location ({safe_location})\n"
        f">>\n"
        f"endobj\n"
    ).encode('latin1')

    widget_obj = (
        f"{widget_id} 0 obj\n"
        f"<<\n"
        f"  /Type /Annot\n"
        f"  /Subtype /Widget\n"
        f"  /FT /Sig\n"
        f"  /T (VeltrixSignature1)\n"
        f"  /V {sig_id} 0 R\n"
        f"  /F 132\n"
        f"  /Rect [0 0 0 0]\n"
        f"  /P {page_id} 0 R\n"
        f">>\n"
        f"endobj\n"
    ).encode('latin1')

    # Update Page 1 (/Annots)
    p1 = reader.pages[0].get_object()
    annots = p1.get('/Annots')
    if annots is None:
        p1[NameObject('/Annots')] = ArrayObject([IndirectObject(widget_id, 0, None)])
    else:
        annots.append(IndirectObject(widget_id, 0, None))

    buf_p1 = io.BytesIO()
    p1.write_to_stream(buf_p1)
    p1_obj = f"{page_id} 0 obj\n".encode('ascii') + buf_p1.getvalue() + b"\nendobj\n"

    # Update Catalog Root (/AcroForm)
    cat = reader.trailer['/Root'].get_object()
    cat[NameObject('/AcroForm')] = DictionaryObject({
        NameObject('/Fields'): ArrayObject([IndirectObject(widget_id, 0, None)]),
        NameObject('/SigFlags'): NumberObject(3),
    })
    buf_cat = io.BytesIO()
    cat.write_to_stream(buf_cat)
    cat_obj = f"{root_id} 0 obj\n".encode('ascii') + buf_cat.getvalue() + b"\nendobj\n"

    # Track object offsets in the incremental section
    offsets = {}
    curr_offset = len(pdf_bytes)

    offsets[sig_id] = curr_offset
    curr_offset += len(sig_obj)

    offsets[widget_id] = curr_offset
    curr_offset += len(widget_obj)

    offsets[page_id] = curr_offset
    curr_offset += len(p1_obj)

    offsets[root_id] = curr_offset
    curr_offset += len(cat_obj)

    # Group modified object IDs into contiguous xref sections
    sorted_ids = sorted(offsets.keys())
    ranges = []
    for obj_id in sorted_ids:
        if not ranges or ranges[-1][-1] != obj_id - 1:
            ranges.append([obj_id])
        else:
            ranges[-1].append(obj_id)

    xref_lines = ['xref\n']
    for r_group in ranges:
        start_id = r_group[0]
        count = len(r_group)
        xref_lines.append(f"{start_id} {count}\n")
        for o_id in r_group:
            xref_lines.append(f"{offsets[o_id]:010d} 00000 n \n")

    xref_bytes = ''.join(xref_lines).encode('latin1')
    xref_offset = curr_offset

    # Original Trailer /ID retention
    orig_id = reader.trailer.get('/ID')
    if orig_id:
        id_buf = io.BytesIO()
        orig_id.write_to_stream(id_buf)
        id_entry = f"  /ID {id_buf.getvalue().decode('latin1')}\n"
    else:
        id_entry = ''

    trailer_bytes = (
        f"trailer\n"
        f"<<\n"
        f"  /Size {new_size}\n"
        f"  /Root {root_id} 0 R\n"
        f"  /Prev {prev_startxref}\n"
        f"{id_entry}"
        f">>\n"
        f"startxref\n"
        f"{xref_offset}\n"
        f"%%EOF\n"
    ).encode('latin1')

    full = bytearray(pdf_bytes + sig_obj + widget_obj + p1_obj + cat_obj + xref_bytes + trailer_bytes)

    # Locate /Contents <...> gap
    marker = b'/Contents <'
    marker_pos = full.find(marker)
    if marker_pos == -1:
        raise ValueError('Placeholder /Contents tidak ditemukan.')
    gap_start = marker_pos + len(marker) - 1  # position of '<'
    gap_end = full.find(b'>', gap_start) + 1  # position after '>'

    a = gap_start
    b = gap_end
    L = len(full)
    c = L - b
    byte_range = [0, a, b, c]

    # Patch ByteRange placeholder: left-aligned with spaces
    br_str = f"[0 {a:<10d} {b:<10d} {c:<10d}]".encode('ascii')
    if len(br_str) != len(BYTERANGE_PLACEHOLDER):
        raise ValueError(f"Ukuran ByteRange ({len(br_str)}) tidak cocok dengan placeholder ({len(BYTERANGE_PLACEHOLDER)}).")

    br_pos = full.find(BYTERANGE_PLACEHOLDER)
    if br_pos == -1:
        raise ValueError('Placeholder ByteRange tidak ditemukan.')
    full[br_pos:br_pos + len(br_str)] = br_str

    return bytes(full), byte_range


def patch_byte_range(full_bytes: bytearray, byte_range: List[int]) -> None:
    """Patches the byte_range into the placeholder in-place."""
    if len(byte_range) != 4:
        raise ValueError('ByteRange harus berisi tepat 4 elemen [0, a, b, c].')
    a, b, c = byte_range[1], byte_range[2], byte_range[3]
    br_str = f"[0 {a:<10d} {b:<10d} {c:<10d}]".encode('ascii')
    pos = full_bytes.find(BYTERANGE_PLACEHOLDER)
    if pos == -1:
        raise ValueError('Placeholder ByteRange tidak ditemukan untuk di-patch.')
    full_bytes[pos:pos + len(br_str)] = br_str


def digest_byte_range(pdf_bytes: bytes, byte_range: List[int]) -> bytes:
    """Calculates SHA-256 digest over the signed byte ranges: file[0:a] || file[b:b+c]."""
    if len(byte_range) != 4:
        raise ValueError('ByteRange harus berupa 4 bilangan bulat.')
    a0, len0, a1, len1 = byte_range
    if a0 != 0:
        raise ValueError('ByteRange harus diawali dengan offset 0.')
    if a1 < len0:
        raise ValueError('Rentang ByteRange saling tumpang tindih.')
    if len0 + len1 > len(pdf_bytes):
        raise ValueError('Panjang ByteRange melebihi ukuran file.')

    part1 = pdf_bytes[0:len0]
    part2 = pdf_bytes[a1:a1 + len1]
    return hashlib.sha256(part1 + part2).digest()


def embed_cms(prepared_pdf: bytes, cms_der: bytes) -> bytes:
    """Embeds detached CMS SignedData DER as uppercase hex into the /Contents gap.
    
    Rejects CMS exceeding 8192 bytes.
    """
    if len(cms_der) > MAX_CMS_SIZE:
        raise ValueError(f'CMS SignedData ({len(cms_der)} byte) melebihi batas {MAX_CMS_SIZE} byte.')

    cms_hex = cms_der.hex().upper().ljust(CONTENTS_HEX_LEN, '0').encode('ascii')
    marker = b'/Contents <'
    marker_pos = prepared_pdf.find(marker)
    if marker_pos == -1:
        raise ValueError('Placeholder /Contents tidak ditemukan dalam prepared PDF.')

    gap_start = marker_pos + len(marker) - 1  # position of '<'
    gap_end = prepared_pdf.find(b'>', gap_start) + 1  # position after '>'
    if gap_end == 0:
        raise ValueError('Penutup celah /Contents (>) tidak ditemukan.')

    expected_len = CONTENTS_HEX_LEN + 2  # including < and >
    actual_len = gap_end - gap_start
    if actual_len != expected_len:
        raise ValueError(f'Ukuran celah /Contents ({actual_len}) tidak sesuai ({expected_len}).')

    out = bytearray(prepared_pdf)
    out[gap_start + 1:gap_end - 1] = cms_hex
    return bytes(out)
