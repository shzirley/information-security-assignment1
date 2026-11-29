# ADR: Tanda Tangan Digital pada Formulir PDF KYC (Assignment 3)

* **Status:** Diterima dan diimplementasikan (`kyc/signature_rsa.py`, `kyc/cms.py`, `kyc/pki.py`, `kyc/pdf_signing.py`, `kyc/pdf_verify.py`, `frontend/src/lib/signing-crypto.ts`). Bukti kompatibilitas pembaca PDF pihak ketiga belum direproduksi; lihat bagian Bukti.
* **Tanggal:** 28 November 2026 · **Diperbarui:** 29 November 2026 (sinkronisasi integrasi PDF & bukti E01–E12)
* **Bagian:** M3-SEC-05 (Maleka Ghaniya — Cryptography & Security Lead)
* **Rujukan:** [rencana pengerjaan](../assignment-3/ASSIGNMENT_3_IMPLEMENTATION_PLAN.md) §1, §3, §6–§7 (ancaman R1–R10), [laporan verifikasi](../assignment-3/VERIFICATION.md), dan [team handoff](../assignment-3/TEAM_HANDOFF.md)

## Konteks

Melanjutkan skenario Assignment 2 (pembukaan rekening organisasi HIMA Informatika), Budi (bendahara HIMA, pemohon) perlu menandatangani formulir pembukaan rekening PDF miliknya secara digital. Reviewer bank yang ditugaskan, Andi (penerima berbagi dokumen A2), dan pembaca PDF pihak ketiga (Adobe Acrobat Reader, Foxit, Poppler `pdfsig`) harus dapat memverifikasi secara independen bahwa:

1. Isi formulir PDF tidak berubah sedikit pun sejak ditandatangani (integritas).
2. Tanda tangan dibuat oleh kunci privat yang terdaftar sah atas akun Budi (autentikasi penandatangan & anti-penyangkalan / *non-repudiation*).

Ketentuan tugas mewajibkan logika penandatanganan dan verifikasi ditulis sendiri oleh tim; library hanya diizinkan untuk pembuatan kunci, hashing SHA-256, membaca/menulis struktur PDF, dan encode/decode ASN.1 DER.

## Keputusan Arsitektur

| # | Keputusan | Alasan Teknis | Ancaman |
|---|---|---|---|
| **D1 / ADR-04** | Penandatanganan dilakukan **100% di browser**; private key hanya ada di file `.pem` lokal milik pemohon (*zero-knowledge server storage*) | Jika server memegang private key, admin atau penyerang yang menguasai server bisa menandatangani dokumen atas nama Budi sehingga tanda tangan kehilangan sifat non-repudiasi. Server hanya menjalankan tahap `prepare` dan `complete`. | **R1** |
| **D2** | Pasangan kunci tanda tangan **terpisah** dari kunci RSA-OAEP Assignment 2 | Memisahkan fungsi enkripsi dan tanda tangan (*key separation*). Rotasi kunci berbagi A2 tidak membatalkan tanda tangan lama, dan pencabutan kunci tanda tangan tidak memutus sesi berbagi A2. | **R7** |
| **D3** | **RSA-3072**, eksponen publik $e = 65537$ | Berdasarkan NIST SP 800-57, RSA-2048 hanya direkomendasikan hingga 2030. Arsip dokumen KYC perbankan disimpan bertahun-tahun sehingga kekuatan kunci 128-bit ekuivalen (RSA-3072) lebih sesuai. | **R8** |
| **D4** | **RSASSA-PKCS1-v1_5 dengan SHA-256** (bukan RSA-PSS) | Didukung luas secara natif untuk `/SubFilter /adbe.pkcs7.detached` pada Adobe Reader, Foxit, dan `pdfsig`. Sifatnya deterministik sehingga output implementasi tim (Python & TypeScript) dapat diuji identik byte demi byte melawan `pycryptodome` dan OpenSSL. | Bonus PDF reader |
| **D5** | Logika RSA ditulis sendiri: `EMSA-PKCS1-v1_5`, `RSASP1` (CRT + **blinding** acak $r$), `RSAVP1` | Memenuhi syarat tugas. Blinding $m \cdot r^e \bmod n$ mengurangi kebocoran *timing* operasi BigInt; setiap signature diverifikasi ulang dengan `RSAVP1` sebelum dikembalikan agar kesalahan CRT (*Bellcore fault attack*) tidak membocorkan faktor prima $p, q$. | **R6** |
| **D6** | Verifikasi **encode-then-compare**: membangun ulang blok EMSA dari SHA-256 lalu membandingkannya utuh memakai `hmac.compare_digest`; menolak $e \neq 65537$, kunci $< 2048$ bit, $s \ge n$, dan hash lemah (SHA-1/MD5) | Verifier yang mem-parsing padding secara longgar rentan terhadap pemalsuan Bleichenbacher (2006) untuk eksponen kecil ($e = 3$). Perbandingan utuh waktu-konstan menutup celah tersebut sepenuhnya. | **R6** |
| **D7 / ADR-01** | Wadah **CMS SignedData detached** (`/SubFilter /adbe.pkcs7.detached`, `econtent: None`) dengan atribut terotentikasi `contentType`, `signingTime`, `messageDigest`, dan `signingCertificateV2` yang diurutkan leksikografis sesuai DER | Standar universal yang dikenali langsung oleh Adobe Reader, Foxit, dan `pdfsig` tanpa dependensi PAdES-B-LT/XMLDSig yang berat. `signingCertificateV2` mengikat tanda tangan ke sertifikat penandatangan sehingga sertifikat tidak dapat ditukar (*certificate substitution*), sedangkan urutan DER `SET OF` (tag `0x31`) menjaga konsistensi hash dengan OpenSSL. | **R3** |
| **D8 / ADR-02** | **VELTRIX Demo CA** menerbitkan sertifikat X.509 v3 (masa berlaku CA 10 tahun, user 2 tahun) setelah **Proof of Possession (PoP)** berbasis tantangan nonce acak 32-byte sekali pakai (TTL 5 menit) yang terikat `user_id` dan `spki_sha256` | Pembaca PDF pihak ketiga memerlukan sertifikat X.509 untuk menampilkan identitas penandatangan. PoP mencegah penyerang mendaftarkan *public key* milik orang lain atas akunnya (*Key Substitution Attack*). | **R4** |
| **D9** | Kunci privat CA dibungkus **AES-256-GCM** dengan Master KEK yang sudah ada (`VELTRIX_KEK_V1_BASE64`) dan AAD (`purpose='ca-key'`, `id`) di tabel `pki_authority` | Tidak menambah rahasia baru di `.env`; kebocoran file SQLite saja tidak cukup bagi penyerang untuk mengekstrak kunci CA dan menerbitkan sertifikat palsu. | **R1** |
| **D10 / ADR-03** | Penandatanganan PDF melalui **ISO 32000-1 incremental update** (normalisasi xref klasik `pypdf`, placeholder `/ByteRange` 36 karakter, celah `/Contents` tepat 8192 byte) dan verifikasi ketat **single-signature + $b + c == \text{len}(\text{file})$** | Mencegah **Incremental Saving Attack (ISA / Shadow Attack)**: byte apa pun setelah rentang yang ditandatangani langsung ditolak dengan status `MODIFIED_AFTER_SIGNING`. Verifier membaca `/ByteRange` lewat `pypdf`, memeriksa batas celah `<` dan `>` pada byte mentah, lalu membandingkan hex `/Contents` mentah dengan `/Contents` versi `pypdf` (`kyc/pdf_verify.py`). | **R2, R10** |
| **D11** | Verifikasi pratinjau di browser: klien mengunduh prepared PDF dari `/preview` (`Cache-Control: no-store`), menghitung ulang SHA-256 atas `byte_range`, lalu mencocokkannya dengan `digest` dari server dan `messageDigest` di `signed_attrs` sebelum menandatangani (`frontend/src/features/kyc/signing.tsx`, `digestByteRange` + `messageDigestOf`) | Mencegah server yang disusupi menyodorkan hash formulir lain yang berbeda dari dokumen yang dilihat pemohon. Prioritas P1 pada rencana; sudah terimplementasi. | **R5** |
| **D12** | Library dibatasi hanya untuk: pembuatan kunci (Web Crypto browser, `cryptography` untuk CA), SHA-256, encode/decode DER (`asn1crypto`), dan pembacaan/penulisan PDF (`pypdf`) | Mematuhi batas tugas. `cryptography` dipilih untuk pembangkitan kunci CA RSA-3072 (~0,13 detik vs ~11 detik pada `pycryptodome`) tanpa menyentuh logika signing/verifikasi buatan sendiri. | — |
| **D13** | Pemisahan status verifikasi eksplisit: `VALID`, `VALID_UNTRUSTED`, `INVALID`, `MODIFIED_AFTER_SIGNING`, `KEY_REVOKED`, `SIGNER_MISMATCH`, `NOT_SIGNED`, `MALFORMED` + pesan tetap di UI | Mencegah pengguna salah menafsirkan "tanda tangan valid" sebagai "isi dokumen pasti benar secara hukum". Setiap kegagalan menampilkan penyebab teknis yang jelas. | **R9** |

## Bukti Verifikasi (Terintegrasi)

| Klaim Keamanan | Bukti Otomatis & Empiris |
|---|---|
| RSASSA buatan tim identik dengan library pembanding (Python & Browser) | `test_t02_own_rsassa_matches_pycryptodome` (50 pesan), `test_shared_vectors_match_own_rsassa_and_pycryptodome` (vektor bersama Python ↔ TS via `scripts/make_signature_vectors.py`), dan `npm run test:signing` (browser vs OpenSSL, 30 pesan + shared vectors) — **identik byte demi byte**. |
| Pemalsuan padding Bleichenbacher ($e = 3$) & algoritma lemah (SHA-1/MD5) ditolak | `test_t09_lenient_padding_and_small_exponent_are_rejected`, `test_t05_t10_tampered_signature_and_weak_digest_algorithm`. |
| Sertifikat X.509 & CMS sesuai standar | `test_openssl_accepts_our_certificate_and_cms`: `openssl cms -verify` menerima CMS buatan tim dan rantai sertifikat lolos. Dijalankan dengan OpenSSL 3.5.6 (Git for Windows); tes ini otomatis di-*skip* bila `openssl` tidak ada di `PATH`. |
| Anti-tampering, transplantasi tanda tangan, substitusi sertifikat, & Anti-ISA ($b + c == \text{len}(\text{file})$) | `test_pdf_verify.py`, `test_t04_t05_t06_t07_t08_tampering_scenarios`, `test_cms_rejects_certificate_substitution_attack`, 7 artefak `scripts/make_tampered_pdfs.py`, dan skenario E07. |
| Verifier RSA menolak bit-flip, $s \ge n$, panjang salah, $e \ne 65537$, dan kunci lemah | `test_verifier_rejects_bitflip_out_of_range_wrong_length_and_weak_inputs`, `test_t09_lenient_padding_and_small_exponent_are_rejected`. |
| PoP, rotasi kunci, & kunci CA terbungkus KEK + AAD | `test_t15_proof_of_possession`, `test_pop_rejects_cross_user_substitution_and_wrong_key`, `test_ca_key_is_wrapped_and_certificates_chain`, `test_ca_private_key_kek_wrapping_and_aad_tamper_rejected`, E01 & E11. |
| Audit forensik database & log (nol private key, nol raw signature di log, nol PDF plaintext) | `test_t17_forensic_db_and_log_zero_secret_zero_plaintext_pdf`, `test_t01_t17_full_signature_lifecycle`, dan E12. |
| Alur lengkap E01–E12 | `scripts/verify_assignment3_e2e.py` melaporkan seluruh skenario lulus pada SQLite sekali pakai. |
| Kompatibilitas pembaca PDF pihak ketiga | **Belum direproduksi oleh penulis ADR ini.** Matriks Adobe Acrobat Reader / Foxit / `pdfsig` hanya bersumber dari [VERIFICATION.md](../assignment-3/VERIFICATION.md) §3 (Jorell). Tes otomatis `test_t18_pdfsig_compatibility` di-*skip* karena `pdfsig` (poppler) tidak terpasang di mesin ini. Klaim kompatibel harus disertai screenshot (E04–E06) sebelum dipakai di laporan. |
| Tidak ada regresi Assignment 1 & 2 (T19) | Seluruh suite backend dijalankan penuh: **141 passed, 1 skipped (OpenSSL tidak di `PATH`), 4 deselected** (3 tes OCR gambar yang butuh model PaddleOCR, sama seperti handoff Jahhaza, dan `test_t18_pdfsig_compatibility`). |

## Konsekuensi dan Batasan

1. **Server berperan sebagai Demo CA:** Server yang jahat secara teoritis dapat menerbitkan sertifikat untuk kunci palsu atas nama Budi, meski tidak dapat memalsukan tanda tangan menggunakan kunci *asli* Budi. Mitigasinya adalah tampilan fingerprint kunci ke pemilik serta jejak audit `SIGN_KEY_REGISTERED`. Sistem perbankan produksi wajib menggunakan CA teregulasi (PSrE) dan HSM terpisah.
2. **Tanpa Time-Stamp Authority (RFC 3161):** `signingTime` di dalam CMS adalah klaim waktu penandatangan; waktu otoritatif yang dipercaya hanya `signed_at` di database VELTRIX.
3. **Tanpa CRL/OCSP publik:** Status pencabutan kunci (`KEY_REVOKED`) hanya diketahui oleh verifier VELTRIX, sedangkan Adobe/Foxit/`pdfsig` pihak ketiga tidak memeriksa pencabutan secara daring.
4. **BigInt di browser tidak *constant-time*:** Blinding mengurangi risiko serangan *timing*, namun tidak menghilangkannya secara mutlak di lingkungan JS.
5. **File `.pem` kunci privat tanpa passphrase:** Mengikuti kebijakan Assignment 2; enkripsi file `.pem` dengan PBKDF2 + AES-GCM dicatat sebagai pengembangan lanjutan (P2).
6. **Satu penandatangan per PDF & normalisasi byte:** Dokumen hanya mendukung satu signature field (multi-signature bertingkat di luar lingkup). Normalisasi `pypdf` mengubah struktur byte (bukan tampilan visual) agar kompatibel dengan incremental update, sementara berkas unggahan asli tetap disimpan terpisah.
7. **Data sintetis:** Seluruh identitas, KTP, formulir, dan sertifikat bersifat akademik/sintetis.
