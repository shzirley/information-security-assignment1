#!/usr/bin/env python3
"""Generate shared cross-language RSASSA-PKCS1-v1_5 (SHA-256) test vectors (M3-SEC-01).

Outputs a deterministic synthetic fixture at:
    backend/tests/fixtures/signature_vectors.json

Used by both Python (`tests/test_signature_security.py`) and TypeScript
(`frontend/tests/signing-crypto.unit.mjs`) to verify byte-for-byte parity
between the backend and browser RSASSA implementations.

WARNING: The RSA-3072 key inside this fixture is strictly a disposable synthetic
unit-test key. Never use it for any user account or CA.
"""
import base64
import hashlib
import json
import sys
from pathlib import Path

from Crypto.PublicKey import RSA
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from kyc import pki, signature_rsa  # noqa: E402

OUT_PATH = BACKEND_DIR / 'tests' / 'fixtures' / 'signature_vectors.json'

MESSAGES = [
    b'',
    b'VELTRIX BankKYC Assignment 3 - RSASSA-PKCS1-v1_5 shared vector',
    b'Budi Pratama | HIMA Informatika | DUMMY-2026-001',
    bytes(range(256)),
    b'\x00' * 64 + b'\xff' * 64,
]


def generate_vectors():
    raw_priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    priv_pem = raw_priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode('ascii')
    pub_der = raw_priv.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    pub_pem = raw_priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode('ascii')
    fingerprint = hashlib.sha256(pub_der).hexdigest()

    py_key = RSA.import_key(priv_pem)
    params = signature_rsa.private_params(py_key)
    k = (params['n'].bit_length() + 7) // 8

    vectors = []
    for idx, msg in enumerate(MESSAGES):
        digest = hashlib.sha256(msg).digest()
        em = signature_rsa.emsa_pkcs1_v15_encode(digest, k)
        sig = signature_rsa.sign_pkcs1_v15(params, digest)
        assert signature_rsa.verify_pkcs1_v15(pub_pem, digest, sig)
        vectors.append({
            'id': f'vec-{idx + 1:02d}',
            'message_b64': base64.b64encode(msg).decode('ascii'),
            'sha256_hex': digest.hex(),
            'emsa_hex': em.hex(),
            'signature_b64': base64.b64encode(sig).decode('ascii'),
        })

    # Shared Proof-of-Possession vector
    pop_user_id = 'user-vector-budi'
    pop_challenge_raw = b'0123456789abcdef0123456789abcdef'
    pop_challenge_b64 = base64.b64encode(pop_challenge_raw).decode('ascii')
    pop_msg = pki.pop_message(pop_user_id, pub_der, pop_challenge_raw)
    pop_sig = signature_rsa.sign_pkcs1_v15(params, hashlib.sha256(pop_msg).digest())
    assert pki.verify_pop(pub_pem, pop_user_id, pop_challenge_raw, pop_sig) is True

    payload = {
        'synthetic_test_vector_only': True,
        'algorithm': 'RSASSA-PKCS1-v1_5',
        'hash': 'SHA-256',
        'modulus_bits': 3072,
        'public_exponent': 65537,
        'public_key_pem': pub_pem,
        'private_key_pkcs8_pem': priv_pem,
        'spki_sha256': fingerprint,
        'vectors': vectors,
        'pop_vector': {
            'user_id': pop_user_id,
            'challenge_b64': pop_challenge_b64,
            'canonical_message': pop_msg.decode('utf-8'),
            'signature_b64': base64.b64encode(pop_sig).decode('ascii'),
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    return OUT_PATH


if __name__ == '__main__':
    path = generate_vectors()
    print(f'Wrote shared RSASSA test vectors to {path}')
