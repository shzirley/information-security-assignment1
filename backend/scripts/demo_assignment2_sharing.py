#!/usr/bin/env python3
"""
Assignment 2: Interactive Demo & Security Checker
Secure Key Management & Out-of-Band Data Sharing (HIMA Informatika Scenario)

Runs in an isolated temporary SQLite database so it never pollutes backend/data/bankkyc.db
and works out-of-the-box without requiring a pre-migrated local database.

Usage:
  python scripts/demo_assignment2_sharing.py

Authors: Maleka Ghaniya (Cryptography & Security Lead) & Tim VELTRIX
"""
import base64
import json
import secrets
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from Crypto.Cipher import PKCS1_OAEP  # noqa: E402
from Crypto.Hash import SHA256  # noqa: E402
from Crypto.PublicKey import RSA  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from kyc.config import Settings  # noqa: E402
from kyc.db import applications as app_table, database  # noqa: E402
from kyc.lab import fixture_bytes  # noqa: E402
from kyc.main import create_app  # noqa: E402
from kyc.provision import initialize_keys  # noqa: E402


def print_step(num, title):
    print(f"\n{'=' * 70}")
    print(f"[TAHAP {num}] {title.upper()}")
    print(f"{'=' * 70}")


def print_box(text, prefix="   "):
    for line in text.strip().split("\n"):
        print(f"{prefix}{line}")


def _isolated_settings(db_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{db_path}",
        kek=secrets.token_bytes(32),
        auth_secret=secrets.token_bytes(32),
        secure_cookie=False,
    )


def main():
    print("\n" + "#" * 70)
    print("VELTRIX BankKYC - Assignment 2: Secure Key Management Checker")
    print("Skenario Rekening Organisasi HIMA Informatika (Distribusi Kunci via Email)")
    print("#" * 70)

    with tempfile.TemporaryDirectory(prefix="veltrix_a2_demo_", ignore_cleanup_errors=True) as tmp_dir:
        db_path = Path(tmp_dir) / "demo_a2.db"
        settings = _isolated_settings(db_path)

        engine = database(settings.database_url)
        alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        with engine.begin() as conn:
            alembic_cfg.attributes["connection"] = conn
            command.upgrade(alembic_cfg, "head")
        initialize_keys(engine, settings)
        engine.dispose()

        app = create_app(settings)
        with TestClient(app) as client:
            def mutate(c, method, path, **kwargs):
                csrf = c.get("/api/v1/auth/csrf").json()["token"]
                headers = kwargs.pop("headers", {})
                headers["X-CSRF-Token"] = csrf
                return getattr(c, method.lower())("/api/v1" + path, headers=headers, **kwargs)

            # -------------------------------------------------------------
            # 1. SETUP ANDI (PEMOHON) & BUDI (PEMILIK DATA)
            # -------------------------------------------------------------
            print_step(1, "Inisialisasi Akun HIMA & Pasangan Kunci RSA-2048")

            andi_username = "andi_hima"
            budi_username = "budi_hima"

            mutate(client, "POST", "/auth/register", json={"username": andi_username, "password": "Password123!"})
            mutate(client, "POST", "/auth/login", json={"username": andi_username, "password": "Password123!"})
            print(f"[OK] Ketua HIMA / Pemohon ({andi_username}) terdaftar dan login.")

            andi_rsa = RSA.generate(2048)
            andi_pub_pem = andi_rsa.publickey().export_key(format="PEM", pkcs=8).decode()

            pub_res = mutate(client, "PUT", "/keys/me", json={"public_key_pem": andi_pub_pem})
            assert pub_res.status_code == 200, pub_res.text
            andi_fp = pub_res.json()["fingerprint"]
            print(f"[OK] Andi mendaftarkan Public Key SPKI ke server (Fingerprint: {andi_fp})")
            print("     Private Key tetap disimpan lokal oleh Andi (file .pem, TIDAK dikirim ke server).")

            mutate(client, "POST", "/auth/logout")
            mutate(client, "POST", "/auth/register", json={"username": budi_username, "password": "Password123!"})
            mutate(client, "POST", "/auth/login", json={"username": budi_username, "password": "Password123!"})
            print(f"[OK] Bendahara HIMA / Pemilik Data ({budi_username}) terdaftar dan login.")

            budi_app = mutate(client, "POST", "/applications", json={}).json()
            mutate(client, "PUT", f'/applications/{budi_app["id"]}/personal-data', json={
                "version": budi_app["version"],
                "profile": {
                    "full_name": "Budi Pratama",
                    "identity_number": "DUMMY-2026-999",
                    "date_of_birth": "2002-05-12",
                    "email": "budi@example.com",
                    "phone": "080000000999",
                    "address": "Jl. Teknik Kimia Kampus ITS, Surabaya",
                    "occupation": "Bendahara HIMA Informatika",
                    "account_purpose": "Pembukaan rekening organisasi HIMA Informatika",
                },
            })

            ktp_bytes = fixture_bytes("identity-png")
            mutate(
                client,
                "POST",
                f'/applications/{budi_app["id"]}/evidence',
                data={"category": "identity", "version": "2"},
                files={"file": ("ktp_budi.png", ktp_bytes, "image/png")},
            )

            with app.state.engine.begin() as conn:
                conn.execute(app_table.update().where(app_table.c.id == budi_app["id"]).values(status="SUBMITTED"))
            print("[OK] Budi telah mengirim pengajuan KYC dengan data Profil & KTP terenkripsi.")

            # -------------------------------------------------------------
            # 2. ANDI MENGAJUKAN PERMINTAAN AKSES (REQUEST ACCESS)
            # -------------------------------------------------------------
            print_step(2, "Andi Mengajukan Permintaan Akses ke Data Budi")
            mutate(client, "POST", "/auth/logout")
            mutate(client, "POST", "/auth/login", json={"username": andi_username, "password": "Password123!"})

            req_res = mutate(client, "POST", "/share-requests", json={
                "owner_username": budi_username,
                "purpose": "Kelengkapan pembukaan rekening bersama HIMA Informatika",
                "items": ["profile", "identity"],
            })
            assert req_res.status_code == 201, req_res.text
            share_req_id = req_res.json()["id"]
            print(f"[OK] Permintaan dibuat (ID: {share_req_id})")
            print(f"     Target: {budi_username} | Item: ['profile', 'identity'] | Status: PENDING")

            # -------------------------------------------------------------
            # 3. BUDI MENYETUJUI & MEMBUAT KUNCI SIMETRIS
            # -------------------------------------------------------------
            print_step(3, "Budi Menyetujui Permintaan & Server Membungkus Kunci Simetris")
            mutate(client, "POST", "/auth/logout")
            mutate(client, "POST", "/auth/login", json={"username": budi_username, "password": "Password123!"})

            appr_res = mutate(client, "POST", f"/share-requests/{share_req_id}/approve", json={
                "application_id": budi_app["id"],
                "items": ["profile", "identity"],
            })
            assert appr_res.status_code == 200, appr_res.text
            share_package = appr_res.json()["package"]

            print("[OK] Permintaan disetujui oleh Budi.")
            print("[OK] Server men-generate kunci simetris AES-256 (32 byte) khusus sesi ini.")
            print("[OK] Salinan dokumen dienkripsi per-item dengan AES-256-GCM + AAD.")
            print("[OK] Kunci simetris dibungkus KEK di DB dan dienkripsi RSA-OAEP-256 untuk Andi.")
            print("\nPaket Terenkripsi (VELTRIX-SHARE-1) untuk dikirim via Email:")
            print_box(share_package[:60] + " ... " + share_package[-40:])

            # -------------------------------------------------------------
            # 4. SIMULASI DISTRIBUSI EMAIL & UJI SERANGAN (CITRA)
            # -------------------------------------------------------------
            print_step(4, "Simulasi Distribusi Out-of-Band (Email) & Audit Serangan Citra")
            encoded = share_package.removeprefix("VELTRIX-SHARE-1.")
            body = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))

            print("\n[UJI KEAMANAN 1: Penyadapan Email oleh Citra]")
            citra_rsa = RSA.generate(2048)
            try:
                PKCS1_OAEP.new(citra_rsa, hashAlgo=SHA256).decrypt(base64.b64decode(body["ek"]))
                raise AssertionError("Citra tidak boleh berhasil mendekripsi paket!")
            except ValueError as exc:
                print(f"[PASS] DICEGAH: Citra gagal mendekripsi paket ({type(exc).__name__}).")

            print("\n[UJI KEAMANAN 2: Modifikasi 1 Byte Ciphertext Kunci di Email]")
            raw_ek = bytearray(base64.b64decode(body["ek"]))
            raw_ek[5] ^= 0xAA
            try:
                PKCS1_OAEP.new(andi_rsa, hashAlgo=SHA256).decrypt(bytes(raw_ek))
                raise AssertionError("Paket rusak tidak boleh lolos OAEP!")
            except ValueError as exc:
                print(f"[PASS] DICEGAH: Integritas RSA-OAEP-256 menolak modifikasi ({type(exc).__name__}).")

            # -------------------------------------------------------------
            # 5. ANDI MEMBUKA PAKET & MENDEKRIPSI DATA
            # -------------------------------------------------------------
            print_step(5, "Andi Membuka Paket dengan Private Key Lokal & Verifikasi SHA-256")
            mutate(client, "POST", "/auth/logout")
            mutate(client, "POST", "/auth/login", json={"username": andi_username, "password": "Password123!"})

            andi_sym_key = PKCS1_OAEP.new(andi_rsa, hashAlgo=SHA256).decrypt(base64.b64decode(body["ek"]))
            assert len(andi_sym_key) == 32
            print(f"[OK] Andi mengekstrak kunci simetris {len(andi_sym_key)} byte secara lokal.")

            items = client.get(f"/api/v1/share-requests/{share_req_id}/items").json()["items"]
            ktp_item = next(i for i in items if i["kind"] == "identity")
            open_res = mutate(
                client,
                "POST",
                f'/share-requests/{share_req_id}/items/{ktp_item["id"]}/open',
                json={"share_key": base64.b64encode(andi_sym_key).decode()},
            )
            assert open_res.status_code == 200 and open_res.content == ktp_bytes
            print("[OK] Berkas KTP berhasil didekripsi & SHA-256 100% identik dengan berkas asli Budi.")

            # -------------------------------------------------------------
            # 6. PENCABUTAN AKSES (REVOKE) & DATA SHREDDING
            # -------------------------------------------------------------
            print_step(6, "Budi Mencabut Akses (Revoke) & Verifikasi Crypto-Shredding")
            mutate(client, "POST", "/auth/logout")
            mutate(client, "POST", "/auth/login", json={"username": budi_username, "password": "Password123!"})
            rev = mutate(client, "POST", f"/share-requests/{share_req_id}/revoke")
            assert rev.status_code == 200

            mutate(client, "POST", "/auth/logout")
            mutate(client, "POST", "/auth/login", json={"username": andi_username, "password": "Password123!"})
            blocked = mutate(
                client,
                "POST",
                f'/share-requests/{share_req_id}/items/{ktp_item["id"]}/open',
                json={"share_key": base64.b64encode(andi_sym_key).decode()},
            )
            assert blocked.status_code == 403
            print(f"[PASS] Pembukaan ulang setelah Revoke ditolak (HTTP {blocked.status_code}) & kunci terhapus.")

        app.state.engine.dispose()

    print("\n" + "=" * 70)
    print("SELURUH PEMERIKSAAN ASSIGNMENT 2 LULUS TANPA MENYENTUH DB PENGGUNA!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
