# Progres Assignment 3: Tanda Tangan Digital PDF KYC

Status per 30 November 2026. Ringkasan apa yang sudah selesai, buktinya di mana, dan apa yang masih kurang. Rencana lengkap: [ASSIGNMENT_3_IMPLEMENTATION_PLAN.md](ASSIGNMENT_3_IMPLEMENTATION_PLAN.md). Bukti uji: [VERIFICATION.md](VERIFICATION.md).

## Ringkasan

| Bagian | Status |
|---|---|
| Implementasi (backend, frontend, kripto, PDF) | Selesai |
| Test otomatis | Lolos: backend 146 passed, 1 skipped; frontend `npm run test:signing` 8 passed |
| Bukti E2E E01–E12 | 11 dari 12 ada screenshot; E05 belum |
| Bonus pembaca PDF pihak ketiga (§3.3) | Edge sudah diuji; Adobe terpasang tapi belum diuji |
| Laporan ≤ 2 halaman | Dipakai versi Jorell: `report/KI _ Assignment 3/main.typ` (2 halaman, klaim sudah dikoreksi); screenshot AI sudah terpasang dan PDF dikompilasi ulang |
| AI disclosure | Laporan A2 dan A3 menyebut Claude Code dan menautkan transkripnya di Notion; link percakapan AI anggota lain belum dikonfirmasi |

## Yang sudah selesai

### Backend (Jahhaza)
- Skema tanda tangan, provisioning CA, dan alur API kunci serta tanda tangan PDF: `prepare` → `complete`, verifikasi, rotasi kunci.
- Kontrak API dan pemeriksaan backend tercatat di `backend/README.md`.

### Frontend (Angela)
- `frontend/src/lib/signing-crypto.ts`: RSASSA-PKCS1-v1_5 + SHA-256 buatan sendiri di browser (CRT, blinding, encode-then-compare), RSA-3072, dibandingkan dengan OpenSSL.
- `frontend/src/features/kyc/signing.tsx`:
  - panel kunci tanda tangan (buat, rotasi, proof of possession);
  - modal tanda tangan dengan pratinjau dan cek digest di browser (WYSIWYS);
  - panel verifikasi untuk pemohon dan reviewer;
  - halaman `/verify` untuk mengunggah PDF dan mengunduh `ca.pem`.
- Menu "Verifikasi PDF" untuk semua peran.

### Kripto dan PKI (Maleka)
- `backend/kyc/signature_rsa.py`: RSASSA-PKCS1-v1_5 sendiri, termasuk pengecekan SPKI, modulus, dan blinding.
- `backend/kyc/pki.py`: VELTRIX Demo CA, proof of possession, dan penerbitan sertifikat X.509 v3. Kunci CA dibungkus KEK.
- `backend/kyc/cms.py`: CMS SignedData detached (`/adbe.pkcs7.detached`).
- Vektor uji bersama Python↔TypeScript, suite keamanan forensik, CLI `check_signature_security.py`.
- ADR: `docs/decisions/ADR_DIGITAL_SIGNATURE.md`.

### PDF dan QA (Jorell)
- `backend/kyc/pdf_signing.py`: tanda tangan incremental update ISO 32000, slot `/Contents` 8192 byte, `/ByteRange` menutup seluruh berkas.
- `backend/kyc/pdf_verify.py`: verifikasi dengan pengecekan anti incremental-save attack.
- `scripts/make_tampered_pdfs.py`: membuat 7 varian PDF rusak.
- `scripts/verify_assignment3_e2e.py`: suite skenario E2E.

## Bukti E2E (screenshot di `screenshots/`)

| ID | Skenario | Bukti |
|---|---|---|
| E01 | Buat kunci tanda tangan dan daftarkan dengan PoP | `e01-signing-key.png` |
| E02 | Pengajuan dengan formulir PDF, belum ditandatangani | `e02-case-with-pdf-form.png` |
| E03 | Tanda tangani di browser, hasil VALID | `e03a-sign-modal.png`, `e03b-signed.png`, `e03c-signature-valid.png` |
| E04 | PDF bertanda tangan dibuka di Edge | `e04a-edge-signed-banner.png`, `e04b-edge-signature-untrusted.png` |
| E05 | Pembaca PDF setelah CA dipercaya | **Belum** |
| E06 | Verifikasi di luar VELTRIX | `e06-openssl-verify-substitute.png` (OpenSSL, pengganti `pdfsig`) |
| E07 | PDF diubah atau ditambah byte setelah ditandatangani | `e07a`–`e07c` (halaman `/verify`), `e07d`, `e07e` (Edge) |
| E08 | Reviewer memverifikasi sebelum memutuskan | `e08-reviewer-verifies.png` |
| E09 | Andi membuka formulir yang dibagikan dan memverifikasinya | `e09a-andi-opens-shared-form.png`, `e09b-andi-verifies-shared-form.png` |
| E10 | Formulir Budi ditandatangani Citra, penanda tangan tampil sebagai Citra | `e10-citra-signed-form.png` |
| E11 | Rotasi kunci: tanda tangan lama tetap valid, kunci lama ditolak | `e11a-key-rotated.png`, `e11b-old-signature-still-valid.png`, `e11c-old-key-rejected.png` |
| E12 | Isi database: hanya metadata, sertifikat publik, dan ciphertext | `e12-database.png` |

## Pembaca PDF pihak ketiga (bonus §3.3)

| Pembaca | Hasil |
|---|---|
| Microsoft Edge 158 | Tanda tangan terdeteksi, "Document modified: No". Isi diubah → "Some signatures are invalid". Byte ditambah → "Document modified: Yes". Tanpa CA tepercaya: "couldn't be verified". |
| OpenSSL 3.5 `cms -verify` | CMS dari PDF valid terhadap `ca.pem` (bukan pembaca PDF). |
| Adobe Acrobat Reader | Sudah terpasang di laptop Angela, belum diuji. |
| Foxit, `pdfsig` | Belum diuji. |

## Yang masih kurang

1. **E05:** buka `signed.pdf` di Adobe, impor `ca.pem` sebagai sertifikat tepercaya, lalu screenshot status valid. Setelah itu matriks pembaca di `VERIFICATION.md` dan laporan diperbarui.
2. **Laporan:** tim memakai versi Jorell (`report/KI _ Assignment 1 Revision`, `KI _ Assignment 2`, `KI _ Assignment 3`).
   - Klaim yang salah di A2 dan A3 sudah dikoreksi; daftarnya di `report/PERBAIKAN_LAPORAN_JORELL.md`.
   - ~~Placeholder screenshot AI di A2 dan A3~~ Selesai: keduanya memakai screenshot asli (`has-ai-screenshot = true`) dan PDF sudah dikompilasi ulang (2 halaman).
   - Laporan versi Maleka (`report/assignment3.typ`) sudah dihapus dari repo. Screenshot AI Maleka tetap ada di `report/ai_conversation_maleka_1.jpg` dan `ai_conversation_maleka_2.jpg`, bisa dipasang di laporan Jorell.
3. **AI disclosure:** Claude Code sudah disebut di laporan A2 dan A3, dengan transkrip di Notion (A2: `tugas-3-428c81…`, A3: `tugas3-convo-428c81…`). Yang tersisa: setiap anggota memastikan link percakapan AI-nya sendiri tercantum, dan halaman Notion bisa dibuka publik.
4. **Checklist DoD** di `ASSIGNMENT_3_IMPLEMENTATION_PLAN.md` belum dicentang.
5. **`VERIFICATION.md` (Jorell):** tabel pembaca sudah dikoreksi. Bagian 1 dan 2 masih menyebut fakta yang tidak sesuai kode: Root CA RSA-4096 (seharusnya 3072), Next.js 14 (seharusnya 16), RSA-PSS (seharusnya PKCS#1 v1.5), Python 3.13.5 (seharusnya 3.11).
