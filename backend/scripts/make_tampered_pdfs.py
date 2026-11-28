"""Assignment 3 (Jorell, J3-QA-03): Tampered PDF Artifact Generator.

Generates realistic tampered PDF artifacts from a valid synthetic signed KYC form.
Used for automated security tests (T04-T08) and end-to-end tampering verification (E07).

Artifacts produced:
1. signed_valid.pdf: Legitimate digitally signed KYC form (status: VALID)
2. tampered_content.pdf: Altered text in the signed document content (status: INVALID)
3. tampered_contents_hex.pdf: Corrupted CMS hex signature in /Contents (status: INVALID/MALFORMED)
4. tampered_byterange.pdf: Manipulated /ByteRange offsets (status: MALFORMED)
5. tampered_isa_append.pdf: Incremental update appended after signature (status: MODIFIED_AFTER_SIGNING)
6. tampered_transplant.pdf: Valid signature transplanted from another document (status: INVALID)
7. tampered_truncated.pdf: Truncated file ending prematurely (status: MALFORMED)
"""
import hashlib
import io
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from Crypto.PublicKey import RSA
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from kyc import cms, pdf_signing, pdf_verify, pki, signature_rsa

BASE_DIR = Path(__file__).resolve().parents[1]
FIXTURES_DIR = BASE_DIR / "fixtures" / "synthetic_kyc"
OUTPUT_DIR = FIXTURES_DIR / "tampered"
DIGITAL_FORM = FIXTURES_DIR / "bank_account_form_digital.pdf"
BUDI_FORM = FIXTURES_DIR / "bank_account_form_budi.pdf"


def setup_demo_ca_and_signer():
    kek = secrets.token_bytes(32)
    authority = pki.create_authority(kek)

    der = rsa.generate_private_key(65537, 3072).private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    py_key = RSA.import_key(der)
    pem = py_key.publickey().export_key(format="PEM").decode()
    params = signature_rsa.private_params(py_key)

    cert_der, serial, expires_at = pki.issue_certificate(
        pem,
        {"username": "budi", "display_name": "Budi Pratama"},
        authority,
        kek,
    )
    return authority, py_key, params, cert_der


def create_signed_pdf(input_pdf_path: Path, params, cert_der, ca_der) -> bytes:
    with open(input_pdf_path, "rb") as f:
        raw = f.read()

    norm = pdf_signing.normalize(raw)
    prepared, byte_range = pdf_signing.prepare_incremental_update(
        norm,
        signer_name="Budi Pratama",
        reason="Pernyataan kebenaran data pembukaan rekening",
        location="VELTRIX BankKYC",
    )
    digest = pdf_signing.digest_byte_range(prepared, byte_range)
    attrs = cms.build_signed_attrs(digest, cert_der, datetime.now(timezone.utc))
    raw_sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(attrs).digest())
    cms_der = cms.build_signed_data(attrs, raw_sig, [cert_der, ca_der])
    return pdf_signing.embed_cms(prepared, cms_der)


def generate_all():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[*] Generating tampered PDF artifacts in: {OUTPUT_DIR}")

    authority, _, params, cert_der = setup_demo_ca_and_signer()
    ca_der = authority["certificate_der"]

    # 1. Valid signed PDF
    valid_pdf = create_signed_pdf(DIGITAL_FORM, params, cert_der, ca_der)
    valid_path = OUTPUT_DIR / "signed_valid.pdf"
    valid_path.write_bytes(valid_pdf)
    res_valid = pdf_verify.verify_pdf(valid_pdf, ca_der)
    print(f"  [1] signed_valid.pdf -> {res_valid['status']} (expected: VALID)")
    assert res_valid["status"] == "VALID"

    # 2. Tampered content (change 1 byte in document content)
    tampered_content = bytearray(valid_pdf)
    tampered_content[120] ^= 1
    content_path = OUTPUT_DIR / "tampered_content.pdf"
    content_path.write_bytes(tampered_content)
    res_content = pdf_verify.verify_pdf(bytes(tampered_content), ca_der)
    print(f"  [2] tampered_content.pdf -> {res_content['status']} (expected: INVALID)")
    assert res_content["status"] == "INVALID"

    # 3. Tampered contents hex (corrupt 1 hex byte in /Contents)
    c_pos = valid_pdf.find(b"/Contents <") + len(b"/Contents <")
    tampered_hex = bytearray(valid_pdf)
    tampered_hex[c_pos + 12] = ord("F") if tampered_hex[c_pos + 12] != ord("F") else ord("0")
    hex_path = OUTPUT_DIR / "tampered_contents_hex.pdf"
    hex_path.write_bytes(tampered_hex)
    res_hex = pdf_verify.verify_pdf(bytes(tampered_hex), ca_der)
    print(f"  [3] tampered_contents_hex.pdf -> {res_hex['status']} (expected: INVALID or MALFORMED)")
    assert res_hex["status"] in ("INVALID", "MALFORMED")

    # 4. Tampered ByteRange (tamper offsets)
    tampered_br = valid_pdf.replace(b"/ByteRange [0", b"/ByteRange [1")
    br_path = OUTPUT_DIR / "tampered_byterange.pdf"
    br_path.write_bytes(tampered_br)
    res_br = pdf_verify.verify_pdf(tampered_br, ca_der)
    print(f"  [4] tampered_byterange.pdf -> {res_br['status']} (expected: MALFORMED)")
    assert res_br["status"] == "MALFORMED"

    # 5. Incremental update after signing (Incremental Saving Attack - ISA)
    idx_sx = valid_pdf.rfind(b"startxref\n")
    prev_startxref = int(valid_pdf[idx_sx + 10:].split()[0])
    isa_obj_offset = len(valid_pdf)
    isa_obj = b"12 0 obj\n<< /Type /Annot /Subtype /Text /Contents (TAMPERED AFTER SIGNATURE) >>\nendobj\n"
    isa_xref_offset = len(valid_pdf) + len(isa_obj)
    isa_xref = (
        f"xref\n"
        f"0 1\n0000000000 65535 f \n"
        f"12 1\n{isa_obj_offset:010d} 00000 n \n"
        f"trailer\n<< /Size 13 /Prev {prev_startxref} >>\n"
        f"startxref\n{isa_xref_offset}\n%%EOF\n"
    ).encode("ascii")
    tampered_isa = valid_pdf + isa_obj + isa_xref
    isa_path = OUTPUT_DIR / "tampered_isa_append.pdf"
    isa_path.write_bytes(tampered_isa)
    res_isa = pdf_verify.verify_pdf(tampered_isa, ca_der)
    print(f"  [5] tampered_isa_append.pdf -> {res_isa['status']} (expected: MODIFIED_AFTER_SIGNING)")
    assert res_isa["status"] == "MODIFIED_AFTER_SIGNING"

    # 6. Transplant signature from document A to document B
    with open(BUDI_FORM, "rb") as f:
        budi_raw = f.read()
    budi_norm = pdf_signing.normalize(budi_raw)
    budi_prep, _ = pdf_signing.prepare_incremental_update(budi_norm, "Budi", "Transplant Test")
    gap_a = valid_pdf.find(b"/Contents <") + len(b"/Contents <") - 1
    gap_b = valid_pdf.find(b">", gap_a) + 1
    contents_hex = valid_pdf[gap_a + 1:gap_b - 1]
    budi_transplanted = bytearray(budi_prep)
    b_gap_a = budi_prep.find(b"/Contents <") + len(b"/Contents <") - 1
    b_gap_b = budi_prep.find(b">", b_gap_a) + 1
    budi_transplanted[b_gap_a + 1:b_gap_b - 1] = contents_hex
    transplant_path = OUTPUT_DIR / "tampered_transplant.pdf"
    transplant_path.write_bytes(budi_transplanted)
    res_transplant = pdf_verify.verify_pdf(bytes(budi_transplanted), ca_der)
    print(f"  [6] tampered_transplant.pdf -> {res_transplant['status']} (expected: INVALID)")
    assert res_transplant["status"] == "INVALID"

    # 7. Truncated PDF (incomplete file missing xref/trailer)
    truncated = valid_pdf[:500]
    trunc_path = OUTPUT_DIR / "tampered_truncated.pdf"
    trunc_path.write_bytes(truncated)
    res_trunc = pdf_verify.verify_pdf(truncated, ca_der)
    print(f"  [7] tampered_truncated.pdf -> {res_trunc['status']} (expected: MALFORMED)")
    assert res_trunc["status"] == "MALFORMED"

    # Write summary manifest
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "signer": "Budi Pratama",
        "artifacts": {
            "signed_valid.pdf": {"status": res_valid["status"], "reasons": res_valid["reasons"]},
            "tampered_content.pdf": {"status": res_content["status"], "reasons": res_content["reasons"]},
            "tampered_contents_hex.pdf": {"status": res_hex["status"], "reasons": res_hex["reasons"]},
            "tampered_byterange.pdf": {"status": res_br["status"], "reasons": res_br["reasons"]},
            "tampered_isa_append.pdf": {"status": res_isa["status"], "reasons": res_isa["reasons"]},
            "tampered_transplant.pdf": {"status": res_transplant["status"], "reasons": res_transplant["reasons"]},
            "tampered_truncated.pdf": {"status": res_trunc["status"], "reasons": res_trunc["reasons"]},
        },
    }
    manifest_path = OUTPUT_DIR / "tampering_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[+] Manifest written to: {manifest_path}")
    print("[+] All tampered artifacts generated and verified successfully!")


if __name__ == "__main__":
    generate_all()
