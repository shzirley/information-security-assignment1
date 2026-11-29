# Assignment 3 — Panduan Integrasi & Serah Terima Antar-Anggota (Team Handoff)

**Penyusun:** Jorell (Lead PDF Engineering & Security QA)  
**Tanggal:** 29 November 2026  
**Status Proyek:** Core Engine Selesai (100% Tes Otomatis A3 Lolos: 23 Passed, 1 Skipped)  
**Tujuan Dokumen:** Memberikan panduan teknis yang jelas dan operasional bagi **Angela (Enji)**, **Caca (Jahhaza)**, dan khususnya **Maleka (Leka)** untuk melanjutkan, mengintegrasikan, menguji, dan menyelesaikan Assignment 3.

---

## 1. Ringkasan Status Proyek Terkini

Implementasi Assignment 3 untuk Digital Signature pada VELTRIX BankKYC telah mencapai tahap matang dan teruji:

1. **Backend & Migrasi Skema (Caca - Jahhaza):**
   - Migrasi Alembic `0004_digital_signatures` telah aktif dengan tabel: `user_signing_keys`, `signing_key_challenges`, `pki_authority`, `signature_sessions`, dan `document_signatures`.
   - Endpoint registrasi kunci, session penandatanganan, verifikasi dokumen, dan ekspor Root CA (`/pki/ca.pem`) telah beroperasi dengan CSRF & rate-limiting.
2. **Kriptografi & PKI (Maleka - Leka):**
   - Modul `kyc/signature_rsa.py` (RSASSA-PKCS1-v1_5 dengan hashing SHA-256 dan eksponen $e = 65537$).
   - Modul `kyc/pki.py` (Otoritas Sertifikasi Root CA lokal VELTRIX, penerbitan sertifikat X.509, dan verifikasi Proof-of-Possession).
   - Modul `kyc/cms.py` (Penyusunan atribut `signed_attrs`, hashing digest byte range, dan pembentukan paket CMS SignedData detached berstandar RFC 5652 / PKCS#7).
3. **Engine PDF & Security QA (Jorell):**
   - Modul `kyc/pdf_signing.py`: Normalisasi xref pypdf, kalkulasi placeholder `/ByteRange` 36 karakter, penyisipan celah 8192-byte `/Contents`, dan injeksi biner incremental update ISO 32000-1.
   - Modul `kyc/pdf_verify.py`: Parser struktur PDF, pemindaian celah heksadesimal, ekstraksi CMS ASN.1, penghitungan SHA-256 byte range, serta **deteksi mutlak serangan Incremental Saving Attack (ISA / Shadow Attack) melalui validasi $b + c == \text{len(berkas)}$**.
   - Skrip generator tampering `backend/scripts/make_tampered_pdfs.py` memproduksi 7 varian berkas PDF cacat dan manifest audit.
   - Skrip verifikasi end-to-end `backend/scripts/verify_assignment3_e2e.py` mengeksekusi skenario E01 hingga E12 secara otomatis dan seluruhnya lolos (**ALL PASSED**).
   - Laporan audit verifikasi lengkap disusun pada `docs/assignment-3/VERIFICATION.md`.
4. **Frontend & UI (Angela - Enji):**
   - Halaman registrasi kunci tanda tangan di browser (`/profile/signing-keys`).
   - Modal penandatanganan formulir rekening berbasis Web Crypto API.
   - Halaman verifikasi publik `/signatures/verify`.

---

## 2. Panduan Khusus per Anggota Tim

---

### A. Untuk Maleka (Leka — Crypto & Security Lead)

Halo Leka! Fondasi kriptografi yang kamu rancang (`signature_rsa.py`, `pki.py`, dan `cms.py`) telah terintegrasi sempurna dengan engine PDF (`pdf_signing.py` dan `pdf_verify.py`). Berikut poin-poin yang perlu kamu perhatikan dan tindak lanjuti:

#### 1. Arsitektur CMS & Interoperabilitas PDF
- **Detached Signature:** Pastikan kamu mengingat bahwa tanda tangan kita adalah *detached* (`/SubFilter /adbe.pkcs7.detached`). Di dalam CMS `SignedData`, `encap_content_info` memiliki `econtent: None`. Isi dokumen PDF tidak dimasukkan ke dalam CMS, melainkan nilai SHA-256 dari byte range dokumen dimasukkan ke dalam atribut terotentikasi `messageDigest`.
- **Signed Attributes Hashing:** Urutan atribut di `signed_attrs` (DER SET OF) diatur otomatis oleh `asn1crypto` secara leksikografis sesuai aturan DER. Hash yang ditandatangani oleh RSA klien adalah `SHA256(signed_attrs_der)`.
- **Masa Berlaku Sertifikat:** Root CA diset 10 tahun, sertifikat penandatangan pengguna diset 2 tahun. Kunci privat CA dilindungi KEK menggunakan AES-256-GCM pada tabel `pki_authority`.

#### 2. Tugas Maleka yang Perlu Diselesaikan (Deliverables M3-SEC-04 & M3-SEC-05):
1. **Penyusunan Architecture Decision Record (ADR):**
   - Buat berkas `docs/assignment-3/ADR_DIGITAL_SIGNATURE.md` (atau sesuai struktur dokumentasi).
   - Topik utama yang wajib diulas:
     - **ADR-01:** Pemilihan CMS SignedData Detached PKCS#7 (`adbe.pkcs7.detached`) dibandingkan PAdES-B-LT atau XMLDSig (kompatibilitas universal dengan Adobe Reader dan kesederhanaan implementasi tanpa dependensi raksasa).
     - **ADR-02:** Skema Registrasi Kunci dengan Proof of Possession (PoP) berbasis nonce 32-byte acak terikat `user_id` untuk mencegah serangan *Key Substitution Attack* (R4).
     - **ADR-03:** Mitigasi Serangan Manipulasi Lanjutan (Incremental Saving Attack & Shadow Attack) melalui formula ketat $b + c == \text{len(file)}$ dan pembatasan single-signature (R2).
     - **ADR-04:** Kunci Privat 100% di Sisi Klien (Browser Web Crypto API / local pem) dengan zero-knowledge server storage (R1).
2. **Koordinasi Laporan Akhir Typst (`report/assignment3.typ`):**
   - Bagian teori kriptografi, pemodelan ancaman R1–R10, dan diagram urutan kunci akan menggunakan materi yang kamu susun. Jorell akan memadukannya dengan matriks hasil uji dan grafik performa/kompatibilitas.

---

### B. Untuk Angela (Enji — Frontend & UI Lead)

Halo Enji! UI dan integrasi Web Crypto API di sisi frontend sudah hampir rampung. Berikut panduan teknis agar alur frontend berjalan mulus dengan engine yang baru diimplementasikan:

#### 1. Kontrak Alur Penandatanganan Klien (Client-Side Signing)
Saat pengguna menekan tombol "Tandatangani Formulir":
1. **Langkah 1 (Prepare):** Frontend memanggil:
   ```http
   POST /api/v1/applications/{case_id}/evidence/{evidence_id}/signatures/prepare
   ```
   Server mengembalikan:
   ```json
   {
     "session_id": "...",
     "signed_attrs_der": "<base64_string>",
     "key_fingerprint": "...",
     "signer_certificate_der": "<base64_string>",
     "expires_at": "..."
   }
   ```
2. **Langkah 2 (Sign via Web Crypto API):**
   - Lakukan decode `signed_attrs_der` dari Base64 menjadi `ArrayBuffer`.
   - Hitung digest: `const hash = await crypto.subtle.digest("SHA-256", signedAttrsBuffer);`.
   - Lakukan penandatanganan dengan private key pengguna:
     ```javascript
     const signatureBuffer = await crypto.subtle.sign(
       { name: "RSASSA-PKCS1-v1_5" },
       privateKey,
       hash
     );
     ```
   - Lakukan encode signature menjadi Base64 string.
3. **Langkah 3 (Complete):** Kirim signature ke server:
   ```http
   POST /api/v1/signature-sessions/{session_id}/complete
   Content-Type: application/json

   {
     "signature": "<base64_signature>"
   }
   ```
   Server mengembalikan: `{"signature_id": "...", "status": "VALID"}`.

#### 2. Halaman Verifikasi Publik (`/signatures/verify`)
- Pastikan form upload file multipart menerima field `file` berformat PDF.
- Response yang dikembalikan server memiliki struktur:
  ```json
  {
    "status": "VALID | VALID_UNTRUSTED | MODIFIED_AFTER_SIGNING | INVALID | MALFORMED | NOT_SIGNED",
    "reasons": ["..."],
    "signer": "budi",
    "fingerprint": "...",
    "signed_at": "2026-11-28T17:53:03+00:00"
  }
  ```
- **Tampilan UI:** Tampilkan badge hijau untuk `VALID`, kuning untuk `VALID_UNTRUSTED` (dengan petunjuk untuk mengunduh Root CA di `/pki/ca.pem`), dan merah untuk `MODIFIED_AFTER_SIGNING`, `INVALID`, atau `MALFORMED`.

#### 3. Pratinjau Dokumen Bertanda Tangan untuk Reviewer
- Endpoint `GET /api/v1/applications/{case_id}/signatures/{sig_id}/review-preview` mengembalikan *raw stream* berkas PDF bertanda tangan dengan header `Content-Disposition: inline`.
- Reviewer dapat melihat badge validitas tanda tangan di panel review aplikasi tanpa perlu keluar dari aplikasi KYC.

---

### C. Untuk Caca (Jahhaza — Backend & Database Lead)

Halo Caca! Arsitektur endpoint dan tabel migrasi yang kamu siapkan sudah bekerja sangat baik. Berikut hal-hal teknis yang perlu dijaga:

#### 1. Keamanan & Integritas Penyimpanan
- **Enkripsi At-Rest:** Berkas PDF hasil penandatanganan disimpan ke tabel `encrypted_objects` (terenkripsi menggunakan kunci simetris KEK dan DEK per objek). Tabel `document_signatures` hanya menyimpan foreign key `signed_object_id`, nilai hash `signed_sha256`, dan metadata status verifikasi.
- **Log Keamanan (Security Log):** Pastikan event `SIGN_KEY_REGISTERED`, `SIGN_KEY_REVOKED`, `SIGN_PREPARED`, `SIGN_COMPLETED`, dan `SIGN_REJECTED` terus tercatat secara konsisten untuk keperluan audit regulasi perbankan.

#### 2. Ketersediaan Endpoint Ekspor CA
- Pastikan endpoint `GET /api/v1/pki/ca.pem` tetap dapat diakses publik tanpa login, agar pembaca PDF pihak ketiga (Adobe Reader / Foxit) dapat mengunduh sertifikat Root CA untuk diimpor ke trusted store.

---

## 3. Cara Menjalankan Seluruh Pengujian (Quick Run Commands)

Bagi seluruh anggota tim yang ingin menjalankan pengujian di lingkungan lokal masing-masing:

### 1. Masuk ke Virtual Environment Backend
```powershell
cd backend
.venv\Scripts\Activate.ps1
```

### 2. Jalankan Rangkaian Tes Otomatis Pytest
```powershell
.venv\Scripts\python.exe -m pytest tests/test_pdf_signing.py tests/test_pdf_verify.py tests/test_signature_crypto.py tests/test_signature_backend.py tests/test_signature_pdf.py -v
```
*(Hasil yang diharapkan: 23 passed, 1 skipped)*

### 3. Jalankan Generator Berkas Tampering
```powershell
.venv\Scripts\python.exe scripts/make_tampered_pdfs.py
```
*(Hasil: Menghasilkan 7 berkas PDF uji coba di `backend/fixtures/synthetic_kyc/tampered/` dan sebuah berkas `tampering_manifest.json`)*

### 4. Jalankan Skrip Verifikasi End-to-End (E01–E12)
```powershell
.venv\Scripts\python.exe scripts/verify_assignment3_e2e.py
```
*(Hasil: Menjalankan skenario E01 hingga E12 secara otomatis dan mencetak `ALL END-TO-END SCENARIOS (E01-E12) PASSED SUCCESSFULLY!`)*

---

## 4. Checklist Penuntasan Tugas Tim (Roadmap Menuju Deadline)

| Tugas | Penanggung Jawab | Status | Catatan / Action Item |
|---|---|:---:|---|
| Modul Penandatanganan PDF (`pdf_signing.py`) | Jorell | **SELESAI** | Lolos ISO 32000 incremental update |
| Modul Verifikasi PDF (`pdf_verify.py`) | Jorell | **SELESAI** | Lolos verifikasi hash & anti-ISA |
| Rangkaian Tes Otomatis T01–T17 | Jorell & Tim | **SELESAI** | 23 passed di Pytest |
| Generator Tampering (`make_tampered_pdfs.py`) | Jorell | **SELESAI** | 7 artefak PDF terbentuk |
| Verifikasi End-to-End E01–E12 | Jorell | **SELESAI** | Seluruh skenario lolos |
| Dokumen Laporan Verifikasi (`VERIFICATION.md`) | Jorell | **SELESAI** | Matriks kompatibilitas §3.3 terisi |
| Architecture Decision Record (ADR) | Maleka | **SELESAI** | `docs/decisions/ADR_DIGITAL_SIGNATURE.md` (D1–D13). Bukti kompatibilitas reader belum direproduksi; butuh screenshot E04–E07 |
| Shared Vectors & Forensic Security Suite (`M3-SEC-01`/`04`) | Maleka | **SELESAI** | `backend/scripts/make_signature_vectors.py`, `backend/tests/test_signature_security.py` (6 tes), tes silang Python ↔ TS di `signing-crypto.unit.mjs`. Cara pakai: `docs/assignment-1/handoffs/HANDOFF_MALEKA_TO_TEAM.md` §6 |
| Pengambilan Tangkapan Layar UI Live | Angela & Jorell | *Pending* | Ambil screenshot UI sesuai daftar E01–E12 |
| Penyusunan Laporan Akhir Typst (`report/assignment3.typ`) | Jorell & Maleka | **DRAF SIAP** | Terkompilasi, 2 halaman. Tinggal isi tautan percakapan AI dan lampirkan screenshot reader |
| Latihan Presentasi & Demo Sistem | Seluruh Tim | *Pending* | Jadwalkan sebelum pengumpulan |

---
*Dokumen ini diperbarui secara berkala sebagai panduan resmi sinkronisasi kerja tim VELTRIX BankKYC.*
