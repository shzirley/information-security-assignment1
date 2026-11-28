"""Tests for Jorell's PDF Incremental Signing Engine (J3-PDF-01 & J3-PDF-02 part 1)."""
import io
import hashlib
import secrets
from pathlib import Path

import pytest
import pypdf

from kyc import pdf_signing

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_kyc"
DIGITAL_FORM = FIXTURES_DIR / "bank_account_form_digital.pdf"
BUDI_FORM = FIXTURES_DIR / "bank_account_form_budi.pdf"
SCANNED_FORM = FIXTURES_DIR / "bank_account_form_scanned.pdf"


def test_normalize_and_assert_signable():
    with open(DIGITAL_FORM, "rb") as f:
        raw = f.read()

    norm = pdf_signing.normalize(raw)
    assert norm.startswith(b"%PDF-")
    assert b"startxref" in norm
    assert norm.rstrip().endswith(b"%%EOF")

    pdf_signing.assert_signable(norm)

    with pytest.raises(ValueError, match="bukan berkas PDF"):
        pdf_signing.normalize(b"Not a PDF file at all")

    with pytest.raises(ValueError, match="bukan berkas PDF"):
        pdf_signing.assert_signable(b"Not a PDF file at all")


def test_prepare_incremental_update_all_fixtures():
    for fixture_path in [DIGITAL_FORM, BUDI_FORM, SCANNED_FORM]:
        with open(fixture_path, "rb") as f:
            raw = f.read()

        norm = pdf_signing.normalize(raw)
        prepared, byte_range = pdf_signing.prepare_incremental_update(
            norm,
            signer_name="Budi Pratama",
            reason="Pernyataan kebenaran data KYC",
            location="VELTRIX BankKYC",
        )

        assert len(byte_range) == 4
        assert byte_range[0] == 0
        a, b, c = byte_range[1], byte_range[2], byte_range[3]
        assert a > 0
        assert b > a
        assert b + c == len(prepared)

        # Verify parsed structure with pypdf
        reader = pypdf.PdfReader(io.BytesIO(prepared), strict=True)
        assert len(reader.pages) >= 1
        fields = reader.get_fields()
        assert fields is not None
        assert "VeltrixSignature1" in fields
        sig_entry = fields["VeltrixSignature1"]
        assert sig_entry.get("/FT") == "/Sig"
        sig_dict = sig_entry.get("/V")
        assert sig_dict.get("/SubFilter") == "/adbe.pkcs7.detached"
        assert sig_dict.get("/Filter") == "/Adobe.PPKLite"
        assert list(sig_dict.get("/ByteRange")) == byte_range
        assert sig_dict.get("/Name") == "Budi Pratama"
        assert sig_dict.get("/Reason") == "Pernyataan kebenaran data KYC"

        # Preparing again on already prepared/signed PDF must be rejected
        with pytest.raises(ValueError, match="sudah memiliki tanda tangan"):
            pdf_signing.prepare_incremental_update(prepared, "Budi", "Test")


def test_digest_and_embed_cms():
    with open(DIGITAL_FORM, "rb") as f:
        raw = f.read()

    norm = pdf_signing.normalize(raw)
    prepared, byte_range = pdf_signing.prepare_incremental_update(
        norm, signer_name="Budi Pratama", reason="Formulir KYC"
    )

    digest_before = pdf_signing.digest_byte_range(prepared, byte_range)
    assert len(digest_before) == 32

    # Verify digest calculation manually
    a, b, c = byte_range[1], byte_range[2], byte_range[3]
    manual_digest = hashlib.sha256(prepared[0:a] + prepared[b:b+c]).digest()
    assert digest_before == manual_digest

    # Test embed_cms with synthetic CMS bytes
    synthetic_cms = secrets.token_bytes(2500)
    signed_pdf = pdf_signing.embed_cms(prepared, synthetic_cms)
    assert len(signed_pdf) == len(prepared)

    # Embedding does not alter bytes covered by byte_range!
    digest_after = pdf_signing.digest_byte_range(signed_pdf, byte_range)
    assert digest_before == digest_after

    # Test embed_cms size limit
    oversized_cms = secrets.token_bytes(8193)
    with pytest.raises(ValueError, match="melebihi batas 8192"):
        pdf_signing.embed_cms(prepared, oversized_cms)
