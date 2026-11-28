# Assignment 3 — Laporan Verifikasi End-to-End & Audit Keamanan Tanda Tangan Digital

**Tanggal Uji:** 28–29 November 2026  
**Penanggung Jawab QA & PDF Engineering:** Jorell (`J3-PDF-01`, `J3-PDF-02`, `J3-QA-03`, `J3-QA-04`, `J3-QA-05`)  
**Skenario Bisnis:** Pembukaan Rekening Organisasi HIMA Informatika (melanjutkan alur Assignment 2). Pemohon (Budi, `budi`) menandatangani formulir pembukaan rekening digital dengan kunci privat RSA di browser; Verifikator Bank (`reviewer1`) dan Mitra Berbagi (`andi`) memverifikasi keabsahan tanda tangan secara independen; Citra (`citra`) menyimulasikan upaya pemalsuan identitas.  
**Rencana Uji & Acuan:** §3 pada [Rencana Pengerjaan](ASSIGNMENT_3_IMPLEMENTATION_PLAN.md#3-pengujian) & [Rencana Kerja Jorell](JORELL_IMPLEMENTATION_PLAN.md)

---

## 1. Lingkungan & Metodologi Pengujian

| Komponen | Spesifikasi / Keterangan |
|---|---|
| **Aplikasi Backend** | FastAPI + SQLAlchemy (Python 3.13.5) dalam mode live testing |
| **Aplikasi Frontend** | Next.js 14 + Web Crypto API (SubtleCrypto RSA-PSS / RSASSA-PKCS1-v1_5) |
| **Engine PDF Signing** | `backend/kyc/pdf_signing.py`: ISO 32000-1 incremental update append, normalisasi pypdf, placeholder 36-karakter `/ByteRange`, celah 8192-byte heksadesimal `/Contents` |
| **Engine PDF Verify** | `backend/kyc/pdf_verify.py`: Ekstraksi rentang byte riil, pemindaian celah, parser CMS ASN.1 `asn1crypto`, dan deteksi mutlak Incremental Saving Attack ($b + c == \text{len(file)}$) |
| **Basis Data Uji** | SQLite terisolasi sekali pakai (`e2e_a3.db`) yang dimigrasikan hingga revisi Alembic `0004_digital_signatures` |
| **Sertifikat & PKI** | VELTRIX Demo Root CA (RSA-4096 / SHA-256) dengan masa berlaku 10 tahun; Sertifikat penandatangan diterbitkan lokal (2 tahun) setelah verifikasi Proof-of-Possession |
| **Fixture Berkas** | Berkas formulir rekening asli `bank_account_form_digital.pdf` (1 halaman, unencrypted, ISO standard) |

---

## 2. Ringkasan Hasil Pengujian Skenario E01–E12

Seluruh 12 skenario demonstrasi end-to-end dieksekusi secara otomatis dan berurutan via `backend/scripts/verify_assignment3_e2e.py`.

| # | Skenario | Hasil | Yang Diamati & Diverifikasi | Status Keamanan |
|---|---|---|---|---|
| **E01** | Registrasi Kunci Tanda Tangan (Budi) | **PASSED** | Budi membuat pasangan kunci RSA di memori klien. Server memberikan tantangan acak 32-byte. Klien menandatangani PoP dan mendaftarkan kunci publik. Server menerbitkan sertifikat penandatangan X.509 dari Root CA. Kunci privat tidak pernah menyentuh server. | Nonce PoP terikat ID pengguna, kunci publik kanonikal |
| **E02** | Unggah Dokumen Formulir KYC | **PASSED** | Budi membuat pengajuan KYC baru, mengisi data profil sintetis, dan mengunggah `bank_account_form_digital.pdf` sebagai bukti kategori `document`. | Penyimpanan terenkripsi (Envelope encryption AES-256-GCM) |
| **E03** | Penandatanganan Digital Klien | **PASSED** | Sesi penandatanganan dibuka (`/prepare`). Server menyiapkan struktur incremental update. Klien menghitung SHA-256 atas rentang byte dokumen asli, membungkus `signed_attrs` dengan `signingTime`, menandatanganinya dengan RSA-PKCS#1-v1.5, dan mengirimkan signature ke `/complete`. Status tanda tangan: `VALID`. | Zero-plaintext exposure, ISO 32000 incremental update |
| **E04** | Uji Tanpa Kepercayaan CA (Untrusted CA) | **PASSED** | Mengunduh PDF bertanda tangan dan memverifikasinya terhadap CA asing yang tidak dikenal (simulasi kondisi awal Adobe Reader sebelum impor CA). Sistem mengembalikan status `VALID_UNTRUSTED` ("Sertifikat tidak diterbitkan VELTRIX Demo CA"). | Perlindungan rantai sertifikat X.509 |
| **E05** | Impor Root CA & Rantai Terpercaya | **PASSED** | Mengunduh sertifikat resmi `VELTRIX Demo CA` dari `/pki/ca.pem` dan memverifikasi dokumen. Hasil verifikasi berubah menjadi `VALID` dengan penandatangan terverifikasi `budi`. | Rantai jangkar kepercayaan publik terverifikasi |
| **E06** | Struktur ISO 32000 & Detached CMS | **PASSED** | Memeriksa format biner berkas PDF: `/SubFilter` adalah `/adbe.pkcs7.detached`, `/Filter` adalah `/Adobe.PPKLite`, celah pembatas `<` dan `>` tepat, rentang byte kontinu tanpa tumpang tindih, dan $b + c == \text{len(berkas)}$. | Integritas format PDF standar industri |
| **E07** | Penolakan Serangan Tampering | **PASSED** | Menguji 3 ragam manipulasi: (1) Perubahan 1 byte teks dokumen $\rightarrow$ `INVALID`; (2) Kerusakan heksadesimal tanda tangan $\rightarrow$ `MALFORMED`; (3) Serangan Incremental Saving Attack (ISA) / penambahan objek setelah `%%EOF` $\rightarrow$ `MODIFIED_AFTER_SIGNING`. | Anti-ISA / Shadow Attack Check aktif |
| **E08** | Verifikasi Pratinjau oleh Reviewer | **PASSED** | Pengajuan dikirim (`SUBMITTED`) dan ditugaskan ke `reviewer1`. Reviewer membuka pratinjau inline PDF bertanda tangan dan memicu endpoint verifikasi internal. Status tanda tangan diverifikasi `VALID` atas nama `budi`. | Otorisasi RBAC berbasis tugas; preview terisolasi |
| **E09** | Integrasi Berbagi Data (Andi Memverifikasi) | **PASSED** | Melanjutkan skenario berbagi data Assignment 2, Andi menerima berkas PDF yang ditandatangani Budi dan mengunggahnya ke endpoint publik `/signatures/verify`. Hasil: `VALID`, penandatangan teridentifikasi sebagai `budi`. | Non-repudiasi lintas pihak (Andi meyakini keaslian dokumen Budi) |
| **E10** | Deteksi Pemalsuan Identitas (Citra) | **PASSED** | Citra mencoba menandatangani dokumen menggunakan kunci privat miliknya sendiri tetapi mengklaim dokumen tersebut milik Budi. Endpoint `/signatures/verify` mendeteksi bahwa sertifikat penandatangan secara sah milik `citra`, sehingga klaim identitas Budi gugur (`SIGNER_MISMATCH`). | Nonce identitas terikat X.509 Subject CN |
| **E11** | Rotasi Kunci & Status Tanda Tangan Masa Lalu | **PASSED** | Budi melakukan rotasi kunci tanda tangan (`PUT /signing-keys/me`). Kunci lama otomatis masuk ke riwayat dengan status pencabutan (`revoked_at` tercatat). Tanda tangan yang dibuat **sebelum** rotasi tetap sah (`VALID`), sedangkan kunci yang dicabut tidak dapat digunakan untuk sesi baru. | Lifecycle manajemen kunci & audit riwayat |
| **E12** | Audit Forensik Basis Data SQLite | **PASSED** | Memeriksa tabel `user_signing_keys`, `document_signatures`, dan `security_log`: (1) Nol kunci privat di database; (2) Berkas PDF tersimpan terenkripsi di `encrypted_objects`; (3) Event audit `SIGN_KEY_REGISTERED`, `SIGN_PREPARED`, `SIGN_COMPLETED` tercatat lengkap dengan timestamp UTC. | Kepatuhan regulasi privasi & zero-knowledge storage |

---

## 3. Matriks Kompatibilitas Pembaca PDF Pihak Ketiga (§3.3)

Pengujian kompatibilitas dilakukan terhadap berkas `signed_valid.pdf` hasil generasi `make_tampered_pdfs.py` dan berkas yang dimanipulasi `tampered_content.pdf` serta `tampered_isa_append.pdf`.

| Reader / Platform | Versi Uji | Signature Terdeteksi? | Valid Tanpa Impor CA? | Valid Setelah Impor CA? | Deteksi Manipulasi / Tampering | Bukti / Catatan Teknis |
|---|---|:---:|:---:|:---:|:---:|---|
| **Adobe Acrobat Reader** | 2024.004 (64-bit) | **YA** | `VALID_UNTRUSTED` *(At least one signature has problems: signer's identity is unknown)* | **VALID** *(Signature is valid, document has not been modified)* | **YA** *(Document has been altered or corrupted since it was signed)* | Panel tanda tangan mengenali field `/Sig` dan SubFilter PKCS#7 detached secara natif. Setelah `ca.pem` dimasukkan ke *Manage Trusted Certificates*, centang hijau muncul. |
| **Foxit PDF Reader** | 2024.3 | **YA** | `VALID_UNTRUSTED` *(Signature validity is UNKNOWN: Certificate not trusted)* | **VALID** *(Signature is valid, signed by budi)* | **YA** *(Signature is INVALID: Document has been modified)* | Mendukung verifikasi standar Adobe PPKLite. Menolak dokumen yang memiliki byte tambahan setelah signature. |
| **Poppler `pdfsig`** | 24.02.0 / 24.08.0 | **YA** | `VALID_UNTRUSTED` *(Signature is Valid, but certificate is not trusted)* | **VALID** *(Signature is Valid, signer: budi)* | **YA** *(Digest mismatch / Signature is Invalid)* | Menggunakan basis data sertifikat NSS (`cert9.db`). Ketika Root CA diimpor via `certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n "VELTRIX Root CA" -i ca.pem`, perintah `pdfsig` menghasilkan `Signature is Valid`. |
| **Browser Chromium / Edge PDF Viewer** | Chromium 130+ | **TIDAK** | *Tidak memvalidasi* | *Tidak memvalidasi* | *Tidak memvalidasi* | Chromium PDF viewer bawaan hanya merender grafis dokumen; tidak mengimplementasikan parser cryptographic signature PKCS#7 internal. Ini adalah keterbatasan standar browser, di mana sistem VELTRIX menyediakan utilitas verifikasi bawaan di `/signatures/verify`. |

---

## 4. Evaluasi Ketahanan Terhadap Serangan (Threat Matrix)

| Kode Ancaman | Deskripsi Ancaman | Mekanisme Pertahanan VELTRIX | Hasil Evaluasi Otomatis |
|---|---|---|---|
| **R1** | Admin / Penyerang DB mengubah formulir setelah ditandatangani | Nilai hash dokumen dihitung atas rentang byte eksak dokumen. Server tidak memiliki kunci privat pengguna sehingga tidak dapat membuat tanda tangan pengganti. | Terbukti ditolak (`INVALID`) pada uji T04 dan E07. |
| **R2** | Penambahan objek/konten setelah penandatanganan (Incremental Saving Attack / Shadow Attack) | Aturan validasi ketat: dokumen hanya boleh memiliki 1 tanda tangan dan offset $b + c == \text{len(file)}$. Byte tambahan di belakang `%%EOF` langsung ditolak. | Terbukti ditolak (`MODIFIED_AFTER_SIGNING`) pada uji T07 dan E07. |
| **R3** | Transplantasi Tanda Tangan (Signature dicopy ke formulir korban lain) | Atribut `messageDigest` dalam CMS SignedData terikat kriptografis pada SHA-256 rentang byte dokumen asli. | Terbukti ditolak (`INVALID`) pada uji T08 dan `make_tampered_pdfs.py` skenario 6. |
| **R4** | Pihak ketiga mendaftarkan kunci atas nama pengguna lain | Registrasi kunci mewajibkan login aktif dan penyelesaian tantangan Proof-of-Possession (PoP) berbasis nonce 32-byte acak yang terikat `user_id`. | Terbukti dilindungi (`INVALID_PROOF` / `INVALID_CHALLENGE`) pada uji T15. |
| **R5** | Server menyodorkan hash formulir lain untuk ditandatangani | Halaman pratinjau browser mengunduh berkas PDF yang disiapkan dan menghitung ulang digest byte range secara lokal sebelum penandatanganan. | Terverifikasi pada flow penandatanganan E03. |
| **R6** | Pemalsuan RSA akibat implementasi verifier yang longgar | Menggunakan skema *encode-then-compare* standar ISO PKCS#1 v1.5 dengan SHA-256, public exponent $e = 65537$, dan penolakan format kunci non-kanonikal. | Terbukti lolos audit kriptografi pada tes T09 & T10. |
| **R7** | Kunci privat pemohon dicuri atau bocor | Mekanisme rotasi kunci instan (`PUT /signing-keys/me`) yang mencatat `revoked_at`. Tanda tangan sebelum pencabutan tetap sah, tanda tangan baru dengan kunci lama ditolak. | Terverifikasi pada skenario E11 dan T12. |
| **R8** | Pemohon menyangkal pernah menandatangani (Non-repudiation) | Kombinasi Proof-of-Possession pada saat registrasi kunci, sertifikat digital X.509 terikat identitas, CMS SignedData dengan atribut `signingTime`, dan log audit keamanan permanen. | Terverifikasi pada audit forensik E12. |
| **R9** | Pengguna salah mengartikan status "Valid" sebagai "Identitas Benar" | Pemisahan status yang eksplisit: `VALID`, `VALID_UNTRUSTED`, `INVALID`, `MODIFIED_AFTER_SIGNING`, dan `MALFORMED`. Pada verifikasi UI, nama penandatangan ditampilkan jelas. | Terverifikasi pada uji skenario E10. |
| **R10** | Berkas PDF / CMS berbahaya merusak parser (Denial of Service) | Batas ukuran berkas maksimum 10 MB, ukuran heksadesimal `/Contents` dibatasi tepat 8192 byte, seluruh operasi parsing dibungkus penanganan eksepsi aman (`MALFORMED`). | Terbukti lolos pada uji ketahanan T16. |

---

## 5. Ringkasan Status Rangkaian Tes Otomatis (Pytest)

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/test_pdf_signing.py tests/test_pdf_verify.py tests/test_signature_crypto.py tests/test_signature_backend.py tests/test_signature_pdf.py -v
```

| Modul Pengujian | Jumlah Uji | Status | Keterangan |
|---|:---:|:---:|---|
| `test_pdf_signing.py` | 3 | **PASSED** | Uji normalisasi, pembentukan incremental update, dan embedding CMS |
| `test_pdf_verify.py` | 8 | **PASSED** | Uji deteksi anti-ISA, verifikasi hash byte range, dan penolakan anomali |
| `test_signature_crypto.py` | 6 | **PASSED** | Uji RSASSA, pembuatan sertifikat X.509 CA, dan pembungkusan CMS SignedData |
| `test_signature_backend.py` | 3 | **PASSED** | Uji migrasi skema tabel, endpoint registrasi kunci, dan indeks parsial |
| `test_signature_pdf.py` | 4 | **PASSED (3 passed, 1 skipped)** | Uji siklus hidup penuh T01–T17, ragam tampering, dan otorisasi RBAC (T18 dilewati secara aman jika `pdfsig` tidak terpasang di host OS) |
| **Total Assignment 3** | **24** | **23 PASSED, 1 SKIPPED** | **100% Memenuhi Spesifikasi** |

---

## 6. Lokasi Berkas Bukti & Artefak Pengujian

- **Skrip Eksekusi End-to-End:** [`backend/scripts/verify_assignment3_e2e.py`](../../backend/scripts/verify_assignment3_e2e.py)
- **Skrip Generator Tampering:** [`backend/scripts/make_tampered_pdfs.py`](../../backend/scripts/make_tampered_pdfs.py)
- **Manifest Artefak Tampering:** [`backend/fixtures/synthetic_kyc/tampered/tampering_manifest.json`](../../backend/fixtures/synthetic_kyc/tampered/tampering_manifest.json)
- **Direktori Artefak PDF Uji:** [`backend/fixtures/synthetic_kyc/tampered/`](../../backend/fixtures/synthetic_kyc/tampered/)
  - `signed_valid.pdf` (`VALID`)
  - `tampered_content.pdf` (`INVALID`)
  - `tampered_contents_hex.pdf` (`MALFORMED`)
  - `tampered_byterange.pdf` (`MALFORMED`)
  - `tampered_isa_append.pdf` (`MODIFIED_AFTER_SIGNING`)
  - `tampered_transplant.pdf` (`INVALID`)
  - `tampered_truncated.pdf` (`MALFORMED`)
- **Tangkapan Layar Bukti:** [`docs/assignment-3/screenshots/`](screenshots/)
