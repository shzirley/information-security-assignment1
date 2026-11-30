# Perbaikan Laporan A2 dan A3 (Jorell)

Hasil pengecekan `report/KI _ Assignment 2/main.typ` dan `report/KI _ Assignment 3/main.typ` terhadap kode di `main` (30 November 2026). Setiap poin menyebut apa yang tertulis, apa yang sebenarnya, dan buktinya di kode. Poin bertanda ✅ sudah diperbaiki langsung di file `.typ`; poin bertanda ⚠️ masih perlu tindakan dari kamu.

Test backend saat dicek: `pytest` → **146 passed, 1 skipped** (147 test, 14 file test).

## Assignment 2

| # | Tertulis | Sebenarnya | Bukti | Status |
|---|---|---|---|---|
| 1 | K_share dibungkus dengan *AES Key Wrap (RFC 3394)* | Dibungkus dengan **AES-256-GCM** di bawah KEK, AAD = `{purpose: 'share-key', request_id, owner_id, requester_id}` | `backend/kyc/sharing_crypto.py` → `wrap_key()` | ✅ |
| 2 | Referensi [5] RFC 3394 | Tidak dipakai di kode. Diganti RFC 8017 (PKCS #1, sumber RSA-OAEP), dan kalimat RSA-OAEP sekarang mengutip [5], bukan [3] (NIST GCM) | — | ✅ |
| 3 | AAD = `"share:" ‖ request_id ‖ ":" ‖ item_id ‖ ":" ‖ kind` | AAD = JSON kanonik `{request_id, item_id, owner_id, requester_id, kind}` | `sharing_crypto.py` → `item_aad()` | ✅ |
| 4 | Kunci dibuat dengan `os.urandom(32)` | `secrets.token_bytes(32)` | `backend/kyc/main.py` (approve share) | ✅ |
| 5 | `Cache-Control: no-store, no-cache, private` | Hanya `Cache-Control: no-store` | `main.py`, endpoint dokumen share | ✅ |
| 6 | TTL 7 hari habis → kunci langsung dihancurkan | Kunci dihancurkan saat request **berikutnya diakses** setelah kedaluwarsa (`expire_share`), bukan oleh job terjadwal | `main.py` → `expire_share()` / `refresh_share_expiry()` | ✅ |
| 7 | Placeholder screenshot AI masih tercetak di PDF (`has-ai-screenshot = false`) | Screenshot Claude Code (`ai_conversation_screenshot.png`) sudah ditambahkan dan `has-ai-screenshot = true`; PDF dikompilasi ulang, tetap 2 halaman | `report/KI _ Assignment 2/` | ✅ |

## Assignment 3

| # | Tertulis | Sebenarnya | Bukti | Status |
|---|---|---|---|---|
| 1 | Adobe Acrobat 2024.004, Foxit 2024.3, Poppler `pdfsig` 24.08 sudah memvalidasi tanda tangan (VALID dengan `ca.pem`) | **Tidak pernah diuji**; tidak ada screenshot atau log. Sudah dihapus | — | ✅ |
| 2 | Chrome/Edge: tanda tangan tidak terdeteksi (No / N/A) | **Edge 158 mendeteksi** tanda tangan (penandatangan `demo_user`, "Document modified: No"), menandai isi yang diubah sebagai "Some signatures are invalid", dan byte tambahan sebagai "Document modified: Yes". Tanpa CA tepercaya statusnya "couldn't be verified" | `docs/assignment-3/screenshots/e04a`, `e04b`, `e07d`, `e07e` | ✅ |
| 3 | — | OpenSSL 3.5 `cms -verify` berhasil memverifikasi CMS dari PDF dengan `ca.pem` (bukan pembaca PDF, tapi verifier independen) | `screenshots/e06-openssl-verify-substitute.png` | ✅ ditambahkan |
| 4 | "passed all 141 backend test suites" | 146 passed, 1 skipped dari 147 test | `pytest` | ✅ |
| 5 | E01–E12 semuanya lulus | E05 (Adobe setelah CA dipercaya) belum diambil; E06 memakai OpenSSL sebagai pengganti `pdfsig` | `docs/assignment-3/screenshots/` | ✅ |
| 6 | Vektor TypeScript vs OpenSSL dirujuk ke `make_signature_vectors.py` | Angka 30 benar, tapi asalnya dari `frontend/tests/signing-crypto.unit.mjs` (30 pesan acak vs `node:crypto`). `make_signature_vectors.py` membuat 5 vektor bersama Python↔TypeScript | `signing-crypto.unit.mjs`, `tests/fixtures/signature_vectors.json` | ✅ |
| 7 | "Timestamps are client-asserted in CMS" | `signingTime` di CMS diisi **server** saat `prepare`, sama dengan `signed_at` | `main.py` → `cms.build_signed_attrs(..., datetime.now(timezone.utc))` | ✅ |
| 8 | Placeholder screenshot AI masih tercetak di PDF | Screenshot AI (`ai_conversation_screenshot.png`) sudah ada di folder A3 dan `has-ai-screenshot = true`; PDF dikompilasi ulang, tetap 2 halaman | `report/KI _ Assignment 3/` | ✅ |
| 9 | AI disclosure: "Antigravity IDE & ChatGPT", link ChatGPT sama persis dengan A1 dan A2 | Kepala laporan dan AI disclosure A3 sekarang menautkan transkrip Claude Code A3 di Notion (`tugas3-convo-428c81…`), bukan link ChatGPT A1/A2 | `report/KI _ Assignment 3/main.typ` | ✅ (akses publik halaman Notion belum dicek) |

Sudah dicek dan **benar**: RSA-3072 e=65537, PoP 32 byte TTL 5 menit, sertifikat 2 tahun, CA key dibungkus KEK (AAD `ca-key`), slot `/Contents` 8192 byte, batas PDF 10 MB, `hmac.compare_digest`, 50 vektor Python vs pycryptodome, 7 PDF rusak di `make_tampered_pdfs.py`, audit `SIGN_*`, dan 8 status verifikasi.

## Keputusan tim

Laporan yang dipakai adalah versi Jorell (`report/KI _ Assignment 1 Revision`, `KI _ Assignment 2`, `KI _ Assignment 3`). Laporan A3 versi Maleka sudah dihapus dari repo.
