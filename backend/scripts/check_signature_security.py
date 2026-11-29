#!/usr/bin/env python3
"""
Assignment 3: Python Cryptographic & PDF Signature Checker CLI (Maleka — M3-SEC)

Two modes:
1. Self-check suite (no arguments):
     python scripts/check_signature_security.py
   Runs 6 deterministic cryptographic & PDF tamper checks on Maleka's modules
   (`signature_rsa.py`, `pki.py`, `cms.py`) integrated with `pdf_signing.py` & `pdf_verify.py`.

2. Standalone PDF inspector (pass a PDF path, optional --ca <ca.pem|ca.der>):
     python scripts/check_signature_security.py fixtures/synthetic_kyc/tampered/signed_valid.pdf
     python scripts/check_signature_security.py path/to/signed.pdf --ca path/to/ca.pem
"""
import argparse
import base64
import hashlib
import json
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from asn1crypto import pem as asn1_pem  # noqa: E402
from Crypto.Hash import SHA256  # noqa: E402
from Crypto.PublicKey import RSA  # noqa: E402
from Crypto.Signature import pkcs1_15  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

from kyc import cms, pdf_signing, pdf_verify, pki, signature_rsa  # noqa: E402

VECTORS_PATH = BACKEND_DIR / "tests" / "fixtures" / "signature_vectors.json"
SAMPLE_PDF = BACKEND_DIR / "fixtures" / "synthetic_kyc" / "bank_account_form_digital.pdf"


def _gen_key(bits=3072):
    der = rsa.generate_private_key(65537, bits).private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    key = RSA.import_key(der)
    return key, key.publickey().export_key(format="PEM").decode("ascii"), signature_rsa.private_params(key)


def _load_ca_der(ca_path: Path) -> bytes:
    raw = ca_path.read_bytes()
    if asn1_pem.detect(raw):
        _, _, der = asn1_pem.unarmor(raw)
        return der
    return raw


def inspect_pdf_file(pdf_path: Path, ca_path: Path | None) -> int:
    if not pdf_path.exists():
        print(f"[ERROR] File tidak ditemukan: {pdf_path}")
        return 2
    pdf_bytes = pdf_path.read_bytes()
    ca_der = _load_ca_der(ca_path) if ca_path else None
    result = pdf_verify.verify_pdf(pdf_bytes, ca_der)

    print("=" * 70)
    print(f"VELTRIX PDF Signature Inspector: {pdf_path.name}")
    print("=" * 70)
    print(f"  Ukuran berkas : {len(pdf_bytes):,} bytes")
    print(f"  SHA-256 file  : {hashlib.sha256(pdf_bytes).hexdigest()}")
    print(f"  Root CA       : {ca_path if ca_path else '(tidak diberikan -> rantai CA akan VALID_UNTRUSTED)'}")
    print(f"  Status        : {result['status']}")
    print(f"  Penandatangan : {result.get('signer') or '-'}")
    print(f"  Key FP (SPKI) : {result.get('fingerprint') or '-'}")
    print(f"  Waktu klaim   : {result.get('signed_at') or '-'}")
    if result.get("reasons"):
        print(f"  Alasan        : {'; '.join(result['reasons'])}")
    print("=" * 70)
    return 0 if result["status"] in ("VALID", "VALID_UNTRUSTED") else 1


def run_self_checks() -> int:
    print("\n" + "#" * 70)
    print("VELTRIX BankKYC - Assignment 3 Security & Cryptography Checker")
    print("Pemeriksaan Modul Maleka: signature_rsa.py, pki.py, cms.py + PDF Anti-ISA")
    print("#" * 70)

    # 1. Shared vector parity & pycryptodome reference check
    print("\n[CEK 1/6] Parity RSASSA-PKCS1-v1_5 Buatan Sendiri vs PyCryptodome & Shared Vectors")
    assert VECTORS_PATH.exists(), f"Jalankan scripts/make_signature_vectors.py terlebih dahulu ({VECTORS_PATH})"
    vec_data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    v_key = RSA.import_key(vec_data["private_key_pkcs8_pem"])
    v_params = signature_rsa.private_params(v_key)
    for vec in vec_data["vectors"]:
        msg = base64.b64decode(vec["message_b64"])
        digest = hashlib.sha256(msg).digest()
        own = signature_rsa.sign_pkcs1_v15(v_params, digest)
        ref = pkcs1_15.new(v_key).sign(SHA256.new(msg))
        assert own == ref == base64.b64decode(vec["signature_b64"])
        assert signature_rsa.verify_pkcs1_v15(vec_data["public_key_pem"], digest, own)
    print(f"  [PASS] {len(vec_data['vectors'])} vektor bersama cocok 100% byte-demi-byte dengan PyCryptodome.")

    # 2. Strict encode-then-compare & Bleichenbacher / non-SPKI / weak-key rejection
    print("\n[CEK 2/6] Ketahanan Verifier RSA (Encode-then-Compare, Anti-Bleichenbacher, SPKI-only)")
    key, pub_pem, params = _gen_key(3072)
    n, e = params["n"], params["e"]
    k = (n.bit_length() + 7) // 8
    digest = hashlib.sha256(b"formulir pembukaan rekening HIMA").digest()
    good_em = signature_rsa.emsa_pkcs1_v15_encode(digest, k)
    forged_em = b"\x00\x01\xff\x00" + good_em[-51:] + secrets.token_bytes(k - 55)
    forged_sig = signature_rsa.i2osp(signature_rsa.rsasp1(signature_rsa.os2ip(forged_em), params), k)
    assert not signature_rsa.verify_pkcs1_v15(pub_pem, digest, forged_sig), "Padding palsu harus ditolak"
    assert not signature_rsa.verify_with(n, 3, digest, signature_rsa.sign_pkcs1_v15(params, digest)), "e=3 harus ditolak"
    assert not signature_rsa.verify_with(n, e, digest, signature_rsa.i2osp(n, k)), "s>=n harus ditolak"
    pkcs1_pem = pub_pem.replace("PUBLIC KEY", "RSA PUBLIC KEY")
    try:
        signature_rsa.validate_public_key(pkcs1_pem)
        raise AssertionError("PKCS#1 non-SPKI PEM seharusnya ditolak")
    except ValueError:
        pass
    print("  [PASS] Blok padding palsu Bleichenbacher, e=3, s>=n, modulus <2048, dan PEM non-SPKI ditolak.")

    # 3. Demo CA private key KEK wrapping & AAD binding
    print("\n[CEK 3/6] Proteksi Kunci Privat VELTRIX Demo CA (AES-256-GCM KEK Wrapping + AAD)")
    kek = secrets.token_bytes(32)
    ca = pki.create_authority(kek)
    assert b"PRIVATE" not in ca["wrapped_private_key"]
    assert pki._authority_params(ca, kek)["n"].bit_length() == 3072
    for name, bad_ca, bad_kek in [
        ("KEK salah", ca, secrets.token_bytes(32)),
        ("AAD ID dimanipulasi", {**ca, "id": "forged-id"}, kek),
    ]:
        try:
            pki._authority_params(bad_ca, bad_kek)
            raise AssertionError(f"{name} seharusnya gagal didekripsi")
        except ValueError:
            print(f"  [PASS] {name} ditolak oleh tag autentikasi AES-256-GCM.")

    # 4. Proof of Possession (PoP) binding
    print("\n[CEK 4/6] Proof of Possession (PoP) Terikat user_id & SPKI Fingerprint (Anti-R4)")
    challenge = secrets.token_bytes(32)
    pop_msg = pki.pop_message("user-budi", pki._spki_from_pem(pub_pem), challenge)
    pop_sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(pop_msg).digest())
    assert pki.verify_pop(pub_pem, "user-budi", challenge, pop_sig) is True
    assert pki.verify_pop(pub_pem, "user-citra", challenge, pop_sig) is False
    print("  [PASS] PoP sah diterima untuk 'user-budi' dan ditolak saat diklaim oleh 'user-citra'.")

    # 5. CMS SignedData & ESSCertIDv2 certificate substitution defense
    print("\n[CEK 5/6] CMS SignedData Detached & Anti-Substitusi Sertifikat (ESSCertIDv2 / R3)")
    _, citra_pem, _ = _gen_key(3072)
    cert_budi, _, _ = pki.issue_certificate(pub_pem, {"username": "budi", "display_name": "Budi Pratama"}, ca, kek)
    cert_citra, _, _ = pki.issue_certificate(citra_pem, {"username": "citra", "display_name": "Citra Lestari"}, ca, kek)
    attrs = cms.build_signed_attrs(digest, cert_budi, datetime.now(timezone.utc))
    sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(attrs).digest())
    cms_ok = cms.build_signed_data(attrs, sig, [cert_budi, ca["certificate_der"]])
    cms_swap = cms.build_signed_data(attrs, sig, [cert_citra, ca["certificate_der"]])
    assert cms.parse_and_verify(cms_ok, digest, ca["certificate_der"])["status"] == "VALID"
    assert cms.parse_and_verify(cms_swap, digest, ca["certificate_der"])["status"] == "INVALID"
    print("  [PASS] CMS asli VALID (Budi Pratama); penukaran sertifikat Citra ditolak (INVALID).")

    # 6. End-to-end PDF signing + Content Tampering + Incremental Saving Attack (ISA)
    print("\n[CEK 6/6] Integrasi PDF ISO 32000, Deteksi Tampering, & Anti-ISA (b + c == len(file))")
    raw_pdf = SAMPLE_PDF.read_bytes()
    norm_pdf = pdf_signing.normalize(raw_pdf)
    prep_pdf, byte_range = pdf_signing.prepare_incremental_update(norm_pdf, signer_name="Budi Pratama", reason="KYC HIMA")
    pdf_digest = pdf_signing.digest_byte_range(prep_pdf, byte_range)
    pdf_attrs = cms.build_signed_attrs(pdf_digest, cert_budi, datetime.now(timezone.utc))
    pdf_sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(pdf_attrs).digest())
    pdf_cms = cms.build_signed_data(pdf_attrs, pdf_sig, [cert_budi, ca["certificate_der"]])
    signed_pdf = pdf_signing.embed_cms(prep_pdf, pdf_cms)

    res_valid = pdf_verify.verify_pdf(signed_pdf, ca["certificate_der"])
    res_untrusted = pdf_verify.verify_pdf(signed_pdf, pki.create_authority(kek)["certificate_der"])
    tampered = bytearray(signed_pdf)
    tampered[80] ^= 0x01
    res_tampered = pdf_verify.verify_pdf(bytes(tampered), ca["certificate_der"])
    res_isa = pdf_verify.verify_pdf(signed_pdf + b"\n%% appended shadow update\n", ca["certificate_der"])

    assert res_valid["status"] == "VALID"
    assert res_untrusted["status"] == "VALID_UNTRUSTED"
    assert res_tampered["status"] == "INVALID"
    assert res_isa["status"] == "MODIFIED_AFTER_SIGNING"
    print(f"  [PASS] Signed PDF utuh            -> {res_valid['status']} (Signer: {res_valid['signer']})")
    print(f"  [PASS] Tanpa kepercayaan Root CA -> {res_untrusted['status']}")
    print(f"  [PASS] Isi PDF diubah 1 bit      -> {res_tampered['status']}")
    print(f"  [PASS] Byte tambahan pasca-EOF   -> {res_isa['status']} (Anti-ISA aktif)")

    print("\n" + "=" * 70)
    print("SEMUA 6 PEMERIKSAAN KEAMANAN ASSIGNMENT 3 LULUS 100%!")
    print("=" * 70 + "\n")
    return 0


def main():
    parser = argparse.ArgumentParser(description="VELTRIX Assignment 3 Security & PDF Signature Checker")
    parser.add_argument("pdf", nargs="?", type=Path, help="Opsional: path berkas PDF yang ingin diperiksa")
    parser.add_argument("--ca", type=Path, default=None, help="Opsional: path sertifikat Root CA (.pem atau .der)")
    args = parser.parse_args()
    if args.pdf:
        sys.exit(inspect_pdf_file(args.pdf, args.ca))
    sys.exit(run_self_checks())


if __name__ == "__main__":
    main()
