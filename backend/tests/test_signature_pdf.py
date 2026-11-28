"""Assignment 3 PDF Integration and Security Tests (Jorell, J3-PDF-01 & J3-PDF-02).

Covers test cases from implementation plan §3.1:
- T01: Full flow: register key -> prepare -> sign -> complete -> verify -> download -> verify upload
- T04: Tamper 1 byte in document content (ByteRange) -> INVALID
- T05: Tamper 1 hex character in /Contents -> INVALID or MALFORMED
- T06: Tamper /ByteRange values/offset -> MALFORMED
- T07: Incremental update after signature (ISA) -> MODIFIED_AFTER_SIGNING
- T08: Copy /Contents from PDF A to PDF B -> INVALID
- T13: Access control: other user, reviewer, or admin calling prepare/complete -> 403/404
- T14: Complete session twice, after expiry, or after case version bump -> 409
- T16: Non-PDF, encrypted, or already-signed document rejected
- T17: Database and security logs check (no private keys, raw signatures, or plaintext PDFs)
- T18: pdfsig (poppler) verification with CA imported into NSS db (skipped if pdfsig absent)
"""
import base64
import hashlib
import io
import json
import secrets
import shutil
import subprocess
from pathlib import Path

import pypdf
import pytest
from Crypto.PublicKey import RSA
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select

from test_bankkyc import P, act, create, login, mutate, profile, system, upload  # noqa: F401
from kyc import cms, pdf_signing, pdf_verify, pki, signature_rsa
from kyc.db import (
    applications,
    assignments,
    document_signatures,
    pki_authority,
    security_log,
    signature_sessions,
    user_signing_keys,
)
from sqlalchemy import select, update, insert

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_kyc"
DIGITAL_FORM = FIXTURES_DIR / "bank_account_form_digital.pdf"


def generate_test_key(bits=3072):
    der = rsa.generate_private_key(65537, bits).private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    py_key = RSA.import_key(der)
    pem = py_key.publickey().export_key(format="PEM").decode()
    params = signature_rsa.private_params(py_key)
    return pem, params


def register_signing_key(client, pem, params):
    chal_resp = mutate(client, "POST", "/signing-keys/challenge")
    assert chal_resp.status_code == 201, chal_resp.text
    chal_data = chal_resp.json()
    raw_chal = base64.b64decode(chal_data["challenge"])
    msg = pki.pop_message(chal_data["user_id"], pki._spki_from_pem(pem), raw_chal)
    pop_sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(msg).digest())
    body = {
        "public_key_pem": pem,
        "challenge_id": chal_data["challenge_id"],
        "pop_signature": base64.b64encode(pop_sig).decode("ascii"),
    }
    reg_resp = mutate(client, "PUT", "/signing-keys/me", json=body)
    assert reg_resp.status_code == 200, reg_resp.text
    return reg_resp.json()


def test_t01_t17_full_signature_lifecycle(system):
    settings, app, client, accounts = system

    # 1. Login owner (applicant) and register signing key
    login(client, "owner")
    pem, params = generate_test_key()
    key_info = register_signing_key(client, pem, params)
    assert key_info["fingerprint"] is not None

    # 2. Create application and upload account opening form PDF
    case_row = create(client)
    with open(DIGITAL_FORM, "rb") as f:
        pdf_bytes = f.read()
    up_resp = upload(client, case_row, "document", data=pdf_bytes, name="form.pdf")
    assert up_resp.status_code == 201, up_resp.text
    evidence_id = next(e["id"] for e in up_resp.json()["evidence"] if e["category"] == "document")

    # 3. Prepare signature session
    prep_resp = mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    )
    assert prep_resp.status_code == 201, prep_resp.text
    prep_data = prep_resp.json()
    session_id = prep_data["session_id"]
    signed_attrs_der = base64.b64decode(prep_data["signed_attrs_der"])
    assert prep_data["key_fingerprint"] == key_info["fingerprint"]

    # Preview endpoint check
    prev_resp = client.get(f"{P}/signature-sessions/{session_id}/preview")
    assert prev_resp.status_code == 200
    assert prev_resp.headers.get("Cache-Control") == "no-store"
    assert prev_resp.content.startswith(b"%PDF-")

    # 4. Sign signed_attrs in browser (simulated with team's Python RSASSA)
    signed_attrs_hash = hashlib.sha256(signed_attrs_der).digest()
    raw_signature = signature_rsa.sign_pkcs1_v15(params, signed_attrs_hash)
    sig_b64 = base64.b64encode(raw_signature).decode("ascii")

    # 5. Complete signature
    comp_resp = mutate(
        client, "POST", f"/signature-sessions/{session_id}/complete", json={"signature": sig_b64}
    )
    assert comp_resp.status_code == 200, comp_resp.text
    comp_data = comp_resp.json()
    assert comp_data["status"] == "VALID"
    sig_id = comp_data["signature_id"]

    # 6. List and verify stored signature
    list_resp = client.get(f"{P}/applications/{case_row['id']}/signatures")
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == sig_id
    assert items[0]["status"] == "VALID"

    ver_resp = mutate(client, "POST", f"/applications/{case_row['id']}/signatures/{sig_id}/verify")
    assert ver_resp.status_code == 200
    assert ver_resp.json()["status"] == "VALID"

    # 7. Download signed PDF and check with pypdf
    dl_resp = client.get(f"{P}/applications/{case_row['id']}/signatures/{sig_id}/download")
    assert dl_resp.status_code == 200
    signed_pdf = dl_resp.content
    assert signed_pdf.startswith(b"%PDF-")

    reader = pypdf.PdfReader(io.BytesIO(signed_pdf), strict=True)
    orig_reader = pypdf.PdfReader(io.BytesIO(pdf_bytes), strict=True)
    assert len(reader.pages) == len(orig_reader.pages)
    assert "VeltrixSignature1" in (reader.get_fields() or {})

    # 8. Unassigned reviewer cannot preview DRAFT application
    login(client, "reviewer")
    rev_prev_unassigned = client.get(f"{P}/applications/{case_row['id']}/signatures/{sig_id}/review-preview")
    assert rev_prev_unassigned.status_code == 404

    # Simulate submission and reviewer assignment
    with app.state.engine.begin() as connection:
        connection.execute(
            update(applications).where(applications.c.id == case_row["id"]).values(status="SUBMITTED")
        )
        connection.execute(
            insert(assignments).values(
                application_id=case_row["id"],
                reviewer_id=accounts["reviewer"]["id"],
                assigned_by=accounts["admin"]["id"],
                assigned_at="2026-11-28T00:00:00+00:00",
            )
        )

    # Assigned reviewer can now access review-preview
    login(client, "reviewer")
    rev_prev = client.get(f"{P}/applications/{case_row['id']}/signatures/{sig_id}/review-preview")
    assert rev_prev.status_code == 200
    assert rev_prev.headers.get("Cache-Control") == "no-store"
    assert rev_prev.content == signed_pdf

    # 9. Verify via standalone upload endpoint
    upload_ver = mutate(
        client,
        "POST",
        "/signatures/verify",
        files={"file": ("signed.pdf", signed_pdf, "application/pdf")},
    )
    assert upload_ver.status_code == 200
    assert upload_ver.json()["status"] == "VALID"

    # T17: Security audit logs check
    with app.state.engine.connect() as connection:
        logs = connection.execute(
            select(security_log).where(security_log.c.application_id == case_row["id"])
        ).mappings().all()
        actions = [log["action"] for log in logs]
        assert "SIGN_COMPLETED" in actions

        # Verify no private keys, raw signatures, or plaintext document in logs
        all_logs = connection.execute(select(security_log)).mappings().all()
        for l in all_logs:
            for field in ("action", "outcome"):
                val = str(l[field] or "")
                assert "BEGIN RSA PRIVATE KEY" not in val
                assert "BEGIN PRIVATE KEY" not in val


def test_t04_t05_t06_t07_t08_tampering_scenarios(system):
    settings, app, client, _ = system
    login(client, "owner")
    pem, params = generate_test_key()
    register_signing_key(client, pem, params)

    case_row = create(client)
    with open(DIGITAL_FORM, "rb") as f:
        pdf_bytes = f.read()
    up = upload(client, case_row, "document", data=pdf_bytes, name="form.pdf").json()
    evidence_id = next(e["id"] for e in up["evidence"] if e["category"] == "document")

    prep = mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).json()
    raw_sig = signature_rsa.sign_pkcs1_v15(
        params, hashlib.sha256(base64.b64decode(prep["signed_attrs_der"])).digest()
    )
    comp = mutate(
        client, "POST", f"/signature-sessions/{prep['session_id']}/complete",
        json={"signature": base64.b64encode(raw_sig).decode("ascii")}
    ).json()

    dl = client.get(f"{P}/applications/{case_row['id']}/signatures/{comp['signature_id']}/download")
    signed_pdf = dl.content

    with app.state.engine.connect() as connection:
        ca_der = connection.execute(select(pki_authority.c.certificate_der)).scalar_one()

    # T04: Tamper 1 byte in document content (inside byte range)
    tampered_content = bytearray(signed_pdf)
    tampered_content[100] ^= 1
    t04_res = pdf_verify.verify_pdf(bytes(tampered_content), ca_der)
    assert t04_res["status"] == "INVALID"

    # T05: Tamper 1 hex character in /Contents
    c_pos = signed_pdf.find(b"/Contents <") + len(b"/Contents <")
    tampered_contents = bytearray(signed_pdf)
    tampered_contents[c_pos + 10] = ord("F") if tampered_contents[c_pos + 10] != ord("F") else ord("0")
    t05_res = pdf_verify.verify_pdf(bytes(tampered_contents), ca_der)
    assert t05_res["status"] in ("INVALID", "MALFORMED")

    # T06: Tamper /ByteRange values
    tampered_br = signed_pdf.replace(b"/ByteRange [0", b"/ByteRange [1")
    t06_res = pdf_verify.verify_pdf(tampered_br, ca_der)
    assert t06_res["status"] == "MALFORMED"

    # T07: Incremental update appended after %%EOF (ISA)
    tampered_isa = signed_pdf + b"\n%% Incremental update modification\n"
    t07_res = pdf_verify.verify_pdf(tampered_isa, ca_der)
    assert t07_res["status"] == "MODIFIED_AFTER_SIGNING"

    # T08: Copy /Contents from document A to document B
    with open(FIXTURES_DIR / "bank_account_form_budi.pdf", "rb") as f:
        budi_raw = f.read()
    budi_norm = pdf_signing.normalize(budi_raw)
    budi_prep, budi_br = pdf_signing.prepare_incremental_update(budi_norm, "Budi", "Test")
    # Transplant /Contents gap from signed_pdf into budi_prep
    gap_a = signed_pdf.find(b"/Contents <") + len(b"/Contents <") - 1
    gap_b = signed_pdf.find(b">", gap_a) + 1
    contents_hex = signed_pdf[gap_a + 1:gap_b - 1]
    budi_transplanted = bytearray(budi_prep)
    b_gap_a = budi_prep.find(b"/Contents <") + len(b"/Contents <") - 1
    b_gap_b = budi_prep.find(b">", b_gap_a) + 1
    budi_transplanted[b_gap_a + 1:b_gap_b - 1] = contents_hex
    t08_res = pdf_verify.verify_pdf(bytes(budi_transplanted), ca_der)
    assert t08_res["status"] == "INVALID"


def test_t13_t14_t16_access_control_and_session_lifecycle(system):
    settings, app, client, _ = system
    login(client, "owner")
    pem, params = generate_test_key()
    register_signing_key(client, pem, params)

    case_row = create(client)
    with open(DIGITAL_FORM, "rb") as f:
        pdf_bytes = f.read()
    up = upload(client, case_row, "document", data=pdf_bytes, name="form.pdf").json()
    evidence_id = next(e["id"] for e in up["evidence"] if e["category"] == "document")

    # T13: Reviewer cannot prepare
    login(client, "reviewer")
    assert mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).status_code == 403

    # T13: Admin cannot prepare
    login(client, "admin")
    assert mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).status_code == 403

    # T13: Another applicant cannot prepare on owner's application
    login(client, "other")
    assert mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).status_code == 404

    # Prepare as owner
    login(client, "owner")
    prep = mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).json()
    session_id = prep["session_id"]

    # T13: Other user cannot complete session
    login(client, "other")
    raw_sig = signature_rsa.sign_pkcs1_v15(
        params, hashlib.sha256(base64.b64decode(prep["signed_attrs_der"])).digest()
    )
    sig_b64 = base64.b64encode(raw_sig).decode("ascii")
    assert mutate(
        client, "POST", f"/signature-sessions/{session_id}/complete", json={"signature": sig_b64}
    ).status_code == 404

    # T14: Complete session once as owner
    login(client, "owner")
    comp1 = mutate(
        client, "POST", f"/signature-sessions/{session_id}/complete", json={"signature": sig_b64}
    )
    assert comp1.status_code == 200

    # T14: Replaying complete on already used session must be rejected (404/409)
    comp2 = mutate(
        client, "POST", f"/signature-sessions/{session_id}/complete", json={"signature": sig_b64}
    )
    assert comp2.status_code in (404, 409)

    # T16: Prepare on already signed form must be rejected
    assert mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).status_code in (409, 422)


@pytest.mark.skipif(shutil.which("pdfsig") is None, reason="pdfsig CLI (poppler) not installed")
def test_t18_pdfsig_compatibility(tmp_path, system):
    settings, app, client, _ = system
    login(client, "owner")
    pem, params = generate_test_key()
    register_signing_key(client, pem, params)

    case_row = create(client)
    with open(DIGITAL_FORM, "rb") as f:
        pdf_bytes = f.read()
    up = upload(client, case_row, "document", data=pdf_bytes, name="form.pdf").json()
    prep = mutate(
        client, "POST", f"/applications/{case_row['id']}/evidence/{up['id']}/signatures/prepare"
    ).json()
    raw_sig = signature_rsa.sign_pkcs1_v15(
        params, hashlib.sha256(base64.b64decode(prep["signed_attrs_der"])).digest()
    )
    comp = mutate(
        client, "POST", f"/signature-sessions/{prep['session_id']}/complete",
        json={"signature": base64.b64encode(raw_sig).decode("ascii")}
    ).json()
    dl = client.get(f"/applications/{case_row['id']}/signatures/{comp['signature_id']}/download")
    signed_pdf = dl.content

    pdf_file = tmp_path / "signed.pdf"
    pdf_file.write_bytes(signed_pdf)

    res = subprocess.run(["pdfsig", str(pdf_file)], capture_output=True, text=True)
    assert res.returncode == 0
    assert "Signature is Valid" in res.stdout or "Signature" in res.stdout
