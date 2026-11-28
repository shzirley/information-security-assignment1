"""Tests for Jorell's PDF Signature Verification & Anti-ISA Engine (J3-PDF-02 part 2)."""
import io
import secrets
import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pytest
import pypdf
from Crypto.PublicKey import RSA
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

from kyc import pdf_signing, pdf_verify, cms, pki, signature_rsa

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_kyc"
DIGITAL_FORM = FIXTURES_DIR / "bank_account_form_digital.pdf"
KEK = secrets.token_bytes(32)


@pytest.fixture(scope="module")
def ca():
    return pki.create_authority(KEK)


@pytest.fixture(scope="module")
def signer_key_and_cert(ca):
    der = rsa.generate_private_key(65537, 3072).private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    py_key = RSA.import_key(der)
    pem = py_key.publickey().export_key(format="PEM").decode()
    params = signature_rsa.private_params(py_key)
    cert_der, serial, expires_at = pki.issue_certificate(
        pem,
        {"username": "budi", "display_name": "Budi Pratama"},
        ca,
        KEK,
    )
    return py_key, params, cert_der


@pytest.fixture(scope="module")
def valid_signed_pdf(ca, signer_key_and_cert):
    _, params, cert_der = signer_key_and_cert
    with open(DIGITAL_FORM, "rb") as f:
        raw = f.read()

    norm = pdf_signing.normalize(raw)
    prepared, byte_range = pdf_signing.prepare_incremental_update(
        norm, signer_name="Budi Pratama", reason="Pernyataan kebenaran data KYC"
    )
    digest = pdf_signing.digest_byte_range(prepared, byte_range)
    attrs = cms.build_signed_attrs(digest, cert_der, datetime.now(timezone.utc))
    raw_sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(attrs).digest())
    cms_der = cms.build_signed_data(attrs, raw_sig, [cert_der, ca["certificate_der"]])
    return pdf_signing.embed_cms(prepared, cms_der)


def test_verify_valid_signed_pdf(valid_signed_pdf, ca):
    result = pdf_verify.verify_pdf(valid_signed_pdf, ca["certificate_der"])
    assert result["status"] == "VALID"
    assert result["signer"] == "Budi Pratama"
    assert result["fingerprint"] is not None
    assert result["signed_at"] is not None
    assert not result["reasons"]


def test_verify_untrusted_ca(valid_signed_pdf):
    # Foreign CA authority
    foreign_ca = pki.create_authority(secrets.token_bytes(32))
    result = pdf_verify.verify_pdf(valid_signed_pdf, foreign_ca["certificate_der"])
    assert result["status"] == "VALID_UNTRUSTED"
    assert "Sertifikat tidak diterbitkan VELTRIX Demo CA" in result["reasons"][0]


def test_verify_unsigned_pdf(ca):
    with open(DIGITAL_FORM, "rb") as f:
        raw = f.read()
    result = pdf_verify.verify_pdf(raw, ca["certificate_der"])
    assert result["status"] == "NOT_SIGNED"
    assert "tidak memiliki tanda tangan digital" in result["reasons"][0]


def test_verify_tampered_document_content(valid_signed_pdf, ca):
    # Alter 1 byte in the original document content (part 0 of ByteRange)
    tampered = bytearray(valid_signed_pdf)
    tampered[100] ^= 1
    result = pdf_verify.verify_pdf(bytes(tampered), ca["certificate_der"])
    assert result["status"] == "INVALID"
    assert "tidak sama dengan messageDigest" in result["reasons"][0]


def test_verify_tampered_hex_contents(valid_signed_pdf, ca):
    # Corrupt 1 hex character in the /Contents field
    idx = valid_signed_pdf.find(b"/Contents <") + len(b"/Contents <")
    tampered = bytearray(valid_signed_pdf)
    tampered[idx + 10] = ord("F") if tampered[idx + 10] != ord("F") else ord("0")
    result = pdf_verify.verify_pdf(bytes(tampered), ca["certificate_der"])
    # Corrupting raw hex can either make CMS ASN.1 malformed or fail signature verification
    assert result["status"] in ("MALFORMED", "INVALID")


def test_verify_modified_after_signing_isa(valid_signed_pdf, ca):
    # Incremental Saving Attack: appending content after %%EOF
    appended = valid_signed_pdf + b"\n%% Incremental update post-signature\n"
    result = pdf_verify.verify_pdf(appended, ca["certificate_der"])
    assert result["status"] == "MODIFIED_AFTER_SIGNING"
    assert "Ditemukan byte tambahan setelah tanda tangan" in result["reasons"][0]
    # Signer metadata is preserved for auditing
    assert result["signer"] == "Budi Pratama"
    assert result["fingerprint"] is not None


def test_verify_tampered_byterange(valid_signed_pdf, ca):
    tampered = valid_signed_pdf.replace(b"/ByteRange [0", b"/ByteRange [1")
    result = pdf_verify.verify_pdf(tampered, ca["certificate_der"])
    assert result["status"] == "MALFORMED"


def test_verify_non_pdf(ca):
    result = pdf_verify.verify_pdf(b"Not a PDF file at all", ca["certificate_der"])
    assert result["status"] == "NOT_SIGNED"
