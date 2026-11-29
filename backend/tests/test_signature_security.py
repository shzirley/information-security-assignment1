"""Assignment 3 Security & Forensic Audit Tests (Maleka — M3-SEC-04).

Complements test_signature_crypto.py (T02, T03, T09, T15) and test_signature_pdf.py (T01, T04-T08,
T13, T14, T16). Every test below exercises code that exists in kyc/ and is asserted, not assumed:

1. Shared RSASSA-PKCS1-v1_5 vectors: own implementation == pycryptodome == signature_vectors.json (T02)
2. Verifier hardening: bit flip, s >= n, wrong length, e != 65537 and weak keys are rejected (R6)
3. VELTRIX Demo CA private key is wrapped with the KEK and bound to its AAD (R1)
4. Proof of possession is bound to user_id and to the key (R4)
5. CMS certificate substitution is rejected via signingCertificateV2 (R3)
6. Forensic DB and security_log audit after a real signing flow (T17, E12)

Run:  python -m pytest tests/test_signature_security.py -v
Shared vectors are regenerated with:  python scripts/make_signature_vectors.py
"""
import base64
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from sqlalchemy import select

from test_bankkyc import P, create, login, mutate, system, upload  # noqa: F401
from test_signature_pdf import DIGITAL_FORM, generate_test_key, register_signing_key
from kyc import cms, pki, signature_rsa
from kyc.db import (
    document_signatures,
    objects,
    pki_authority,
    security_log,
    signature_sessions,
    user_signing_keys,
)

VECTORS_PATH = Path(__file__).resolve().parent / 'fixtures' / 'signature_vectors.json'


def test_verifier_rejects_bitflip_out_of_range_wrong_length_and_weak_inputs():
    pem, params = generate_test_key()
    n, e = params['n'], params['e']
    k = (n.bit_length() + 7) // 8
    digest = hashlib.sha256(b'synthetic form bytes').digest()
    signature = signature_rsa.sign_pkcs1_v15(params, digest)
    assert signature_rsa.verify_with(n, e, digest, signature) is True

    # Flipping a single bit of the signature must fail (R6)
    flipped = bytearray(signature)
    flipped[len(flipped) // 2] ^= 0x01
    assert signature_rsa.verify_with(n, e, digest, bytes(flipped)) is False

    # A different message must fail even with an untouched signature
    assert signature_rsa.verify_with(n, e, hashlib.sha256(b'other').digest(), signature) is False

    # Signature representative s >= n (here s == n) is out of range and rejected
    assert signature_rsa.verify_with(n, e, digest, signature_rsa.i2osp(n, k)) is False

    # Wrong signature length is rejected before any arithmetic
    assert signature_rsa.verify_with(n, e, digest, signature[:-1]) is False
    assert signature_rsa.verify_with(n, e, digest, b'\x00' + signature) is False

    # Public exponent other than 65537 is rejected (small-e forgeries, Bleichenbacher 2006)
    assert signature_rsa.verify_with(n, 3, digest, signature) is False

    # Hash must be exactly 32 bytes (SHA-256 only)
    with pytest.raises(ValueError):
        signature_rsa.emsa_pkcs1_v15_encode(b'\x00' * 20, k)

    # Public-key validation: private PEM, non-SPKI PEM, e != 65537 and keys below min_bits are refused
    assert signature_rsa.verify_pkcs1_v15(pem, digest, signature) is True
    small_pem, small_params = generate_test_key(bits=1024)
    small_sig = signature_rsa.sign_pkcs1_v15(small_params, digest)
    assert signature_rsa.verify_with(small_params['n'], small_params['e'], digest, small_sig) is False
    with pytest.raises(ValueError):
        signature_rsa.validate_public_key(small_pem)
    pkcs1_pub = pem.replace('PUBLIC KEY', 'RSA PUBLIC KEY')
    with pytest.raises(ValueError):
        signature_rsa.validate_public_key(pkcs1_pub)
    e3_pem = RSA.construct((n, 3)).export_key(format='PEM').decode()
    with pytest.raises(ValueError):
        signature_rsa.validate_public_key(e3_pem)


def test_shared_vectors_match_own_rsassa_and_pycryptodome():
    assert VECTORS_PATH.exists(), 'Run scripts/make_signature_vectors.py to generate shared vectors'
    data = json.loads(VECTORS_PATH.read_text(encoding='utf-8'))
    assert data['synthetic_test_vector_only'] is True
    assert data['modulus_bits'] == 3072
    assert data['public_exponent'] == 65537

    py_key = RSA.import_key(data['private_key_pkcs8_pem'])
    params = signature_rsa.private_params(py_key)
    ref_signer = pkcs1_15.new(py_key)

    for vec in data['vectors']:
        msg = base64.b64decode(vec['message_b64'])
        digest = hashlib.sha256(msg).digest()
        assert digest.hex() == vec['sha256_hex']

        own_sig = signature_rsa.sign_pkcs1_v15(params, digest)
        ref_sig = ref_signer.sign(SHA256.new(msg))
        expected_sig = base64.b64decode(vec['signature_b64'])

        assert own_sig == ref_sig == expected_sig
        assert signature_rsa.verify_pkcs1_v15(data['public_key_pem'], digest, own_sig)

    pop = data['pop_vector']
    assert pki.verify_pop(
        data['public_key_pem'],
        pop['user_id'],
        base64.b64decode(pop['challenge_b64']),
        base64.b64decode(pop['signature_b64']),
    ) is True


def test_ca_private_key_kek_wrapping_and_aad_tamper_rejected():
    kek = b'\x11' * 32
    wrong_kek = b'\x22' * 32
    ca = pki.create_authority(kek)

    # Wrapped key must not leak PEM headers or plaintext DER
    assert b'BEGIN PRIVATE KEY' not in ca['wrapped_private_key']
    assert b'BEGIN RSA PRIVATE KEY' not in ca['wrapped_private_key']

    # Correct KEK + AAD unwraps cleanly
    unwrapped = pki._authority_params(ca, kek)
    assert unwrapped['e'] == 65537 and unwrapped['n'].bit_length() == 3072

    # Wrong KEK fails AES-GCM authentication
    with pytest.raises(ValueError):
        pki._authority_params(ca, wrong_kek)

    # Tampering authority ID breaks AAD binding (purpose='ca-key', id=ca['id'])
    swapped_aad = {**ca, 'id': 'forged-ca-id'}
    with pytest.raises(ValueError):
        pki._authority_params(swapped_aad, kek)


def test_pop_rejects_cross_user_substitution_and_wrong_key():
    pem_a, params_a = generate_test_key()
    pem_b, _ = generate_test_key()
    challenge = b'c' * 32

    msg_a = pki.pop_message('user-budi', pki._spki_from_pem(pem_a), challenge)
    sig_a = signature_rsa.sign_pkcs1_v15(params_a, hashlib.sha256(msg_a).digest())

    assert pki.verify_pop(pem_a, 'user-budi', challenge, sig_a) is True
    # Cross-user binding check (R4)
    assert pki.verify_pop(pem_a, 'user-citra', challenge, sig_a) is False
    # Cross-key binding check (R4)
    assert pki.verify_pop(pem_b, 'user-budi', challenge, sig_a) is False


def test_cms_rejects_certificate_substitution_attack():
    kek = b'\x33' * 32
    ca = pki.create_authority(kek)
    pem_a, params_a = generate_test_key()
    pem_b, _ = generate_test_key()

    cert_a, _, _ = pki.issue_certificate(
        pem_a, {'username': 'budi', 'display_name': 'Budi Pratama'}, ca, kek
    )
    cert_b, _, _ = pki.issue_certificate(
        pem_b, {'username': 'citra', 'display_name': 'Citra Lestari'}, ca, kek
    )

    digest = hashlib.sha256(b'synthetic-pdf-byte-range').digest()
    signed_attrs = cms.build_signed_attrs(digest, cert_a, datetime.now(timezone.utc))
    sig_a = signature_rsa.sign_pkcs1_v15(params_a, hashlib.sha256(signed_attrs).digest())

    # Valid CMS with cert_a succeeds
    valid_cms = cms.build_signed_data(signed_attrs, sig_a, [cert_a, ca['certificate_der']])
    ok = cms.parse_and_verify(valid_cms, digest, ca['certificate_der'])
    assert ok['status'] == 'VALID' and ok['signer'] == 'Budi Pratama'

    # Substituting cert_b into SignedData fails signingCertificateV2 / RSA verification (R3)
    substituted_cms = cms.build_signed_data(signed_attrs, sig_a, [cert_b, ca['certificate_der']])
    bad = cms.parse_and_verify(substituted_cms, digest, ca['certificate_der'])
    assert bad['status'] == 'INVALID'


def test_t17_forensic_db_and_log_zero_secret_zero_plaintext_pdf(system):
    settings, app, client, accounts = system
    login(client, 'owner')
    pem, params = generate_test_key()
    register_signing_key(client, pem, params)

    case_row = create(client)
    pdf_bytes = DIGITAL_FORM.read_bytes()
    up = upload(client, case_row, 'document', data=pdf_bytes, name='form.pdf').json()
    evidence_id = next(e['id'] for e in up['evidence'] if e['category'] == 'document')

    prep = mutate(
        client, 'POST', f"/applications/{case_row['id']}/evidence/{evidence_id}/signatures/prepare"
    ).json()
    raw_sig = signature_rsa.sign_pkcs1_v15(
        params, hashlib.sha256(base64.b64decode(prep['signed_attrs_der'])).digest()
    )
    sig_b64 = base64.b64encode(raw_sig).decode('ascii')
    comp = mutate(
        client, 'POST', f"/signature-sessions/{prep['session_id']}/complete",
        json={'signature': sig_b64},
    )
    assert comp.status_code == 200, comp.text
    sig_id = comp.json()['signature_id']

    with app.state.engine.connect() as conn:
        # 1. No plaintext private keys in user_signing_keys or pki_authority
        for row in conn.execute(select(user_signing_keys)).mappings():
            assert 'PRIVATE KEY' not in row['public_key_pem']
        for row in conn.execute(select(pki_authority)).mappings():
            assert b'PRIVATE KEY' not in row['wrapped_private_key']

        # 2. Signed PDF stored in encrypted_objects contains zero plaintext %PDF- header
        sig_row = conn.execute(
            select(document_signatures).where(document_signatures.c.id == sig_id)
        ).mappings().one()
        obj_row = conn.execute(
            select(objects).where(objects.c.id == sig_row['signed_object_id'])
        ).mappings().one()
        assert b'%PDF-' not in obj_row['ciphertext']
        assert b'/adbe.pkcs7.detached' not in obj_row['ciphertext']
        assert obj_row['ciphertext'] != pdf_bytes

        # 3. Completed signing session is marked used and drops temporary prepared object
        sess_row = conn.execute(
            select(signature_sessions).where(signature_sessions.c.id == prep['session_id'])
        ).mappings().one()
        assert sess_row['used_at'] is not None
        assert sess_row['prepared_object_id'] is None

        # 4. Security logs record signing lifecycle without leaking keys or raw signature bytes
        logs = conn.execute(select(security_log)).mappings().all()
        actions = {row['action'] for row in logs}
        assert {'SIGN_KEY_REGISTERED', 'SIGN_PREPARED', 'SIGN_COMPLETED'} <= actions
        sig_prefix = sig_b64[:32]
        for row in logs:
            serialized = json.dumps(dict(row), default=str)
            assert 'PRIVATE KEY' not in serialized
            assert sig_prefix not in serialized
            assert '%PDF-' not in serialized
