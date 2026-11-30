# Asal Kesalahan di Laporan A2 dan A3 Jorell

Dokumen ini menjelaskan dari mana klaim yang salah di laporan Jorell berasal, berdasarkan riwayat git dan isi repo per 30 November 2026. Daftar koreksinya sendiri ada di [PERBAIKAN_LAPORAN_JORELL.md](PERBAIKAN_LAPORAN_JORELL.md).

Yang bisa dibuktikan dari repo hanya **apa yang tertulis, kapan, dan apakah ada sumbernya**. Alasan Jorell menulisnya tidak tercatat di mana pun, jadi bagian "Kemungkinan penyebab" di bawah adalah dugaan, bukan fakta.

## Ringkasan

| Klaim salah | Pertama muncul | Ada sumbernya di kode/dokumen? | Jenis kesalahan |
|---|---|---|---|
| Adobe 2024.004, Foxit 2024.3, `pdfsig` 24.02.0 sudah memvalidasi tanda tangan | `docs/assignment-3/VERIFICATION.md`, commit `4151b72` (Jorell, 29 Nov) | Tidak ada screenshot, log, atau test | Hasil uji yang tidak pernah dijalankan |
| Chrome/Edge "tidak memvalidasi" tanda tangan | Commit yang sama | Bertentangan dengan pengamatan: Edge 158 mendeteksi tanda tangan dan perubahan file | Klaim keliru, tidak diuji |
| Share key dibungkus AES Key Wrap (RFC 3394) | `report/assignment2.typ`, commit `9949753` (Jorell, 24 Nov) | Tidak. Sejak backend A2 dibuat (`418062d`, Jahhaza, 20 Nov) kodenya memakai AES-256-GCM dengan AAD `share-key` | Tidak dicocokkan dengan kode |
| AAD = `"share:" ‖ request_id ‖ ":" ‖ item_id ‖ ":" ‖ kind` | Commit `9949753` | Tidak. Kode memakai JSON kanonik | Tidak dicocokkan dengan kode |
| `Cache-Control: no-store, no-cache, private`, `os.urandom(32)` | Commit `9949753` | Tidak. Kode memakai `no-store` dan `secrets.token_bytes(32)` | Tidak dicocokkan dengan kode |
| "141 backend tests passed" | ADR Maleka (`d72f800`, 29 Nov): "141 passed, 1 skipped" | Benar saat itu; setelah test ditambah jadi 147 | Angka usang, bukan karangan |
| "Timestamps are client-asserted in CMS" | Laporan A3 Jorell (belum pernah di-commit sebelum 30 Nov) | Tidak. `signingTime` diisi server saat `prepare` | Tidak dicocokkan dengan kode |
| Vektor TypeScript dirujuk ke `make_signature_vectors.py` | Laporan A3 Jorell | Angka 30 benar (`signing-crypto.unit.mjs`), file rujukannya salah | Salah rujuk |

## Detail

### 1. Matriks pembaca PDF (A3)

Tabel di `VERIFICATION.md` versi Jorell mencantumkan versi aplikasi yang spesifik, pesan status dalam tanda kutip, bahkan perintah `certutil` untuk `pdfsig`. Tapi:

- Di dokumen yang sama, Jorell menulis bahwa test `pdfsig` (T18) **dilewati karena `pdfsig` tidak terpasang**. Jadi `pdfsig` tidak mungkin sudah menghasilkan "Signature is Valid" di mesin yang sama.
- Tidak ada satu pun screenshot Adobe, Foxit, atau `pdfsig` di `docs/assignment-3/screenshots/`.
- Maleka sudah mencatat ini di handoff-nya (`docs/assignment-1/handoffs/HANDOFF_MALEKA_TO_TEAM.md`, bagian "Catatan jujur"): *"Kompatibilitas Adobe/Foxit/`pdfsig` pada `VERIFICATION.md` belum direproduksi di mesin ini."*
- Baris Edge menyebut viewer Chromium "hanya merender grafis" dan tidak memvalidasi tanda tangan. Waktu diuji 30 Nov, Edge 158 menampilkan panel tanda tangan, "Document modified: No", dan menandai file yang diubah (screenshot `e04a`, `e04b`, `e07d`, `e07e`).
- Tabel yang sama ikut tersalin ke laporan Maleka (`report/assignment3.typ`) dan laporan A3 Jorell.

### 2. Bagian lain `VERIFICATION.md` A3

Bagian 1 menyebut Root CA RSA-4096, Next.js 14, Web Crypto RSA-PSS, dan Python 3.13.5. Kode memakai RSA-3072 (`backend/kyc/pki.py`), Next.js 16, RSASSA-PKCS1-v1_5 buatan sendiri (bukan Web Crypto), dan Python 3.11. Maleka juga sudah meminta ini disamakan. Bagian ini belum dikoreksi.

### 3. Laporan A2

Semua kesalahan teknis A2 sudah ada sejak laporan pertama Jorell (`9949753`, 24 Nov), lalu terbawa ke `report/assignment2.typ` (26 Nov) dan `report/KI _ Assignment 2/main.typ`. Istilah RFC 3394, format AAD `"share:"`, dan `no-cache, private` **tidak pernah ada** di kode backend maupun dokumen desain A2. Bagian lain dari laporan yang sama justru cocok dengan kode: RSA-OAEP-2048, fingerprint 16 hex, TTL 7 hari, `wrapped_share_key = NULL`.

## Kemungkinan penyebab (dugaan)

- **Ditulis dari rencana atau pengetahuan umum, bukan dari kode.** Plan A3 meminta matriks Adobe, Foxit, `pdfsig`, dan Chrome/Edge diisi. Tabel Jorell berisi jawaban yang "masuk akal" untuk tiap kolom, bukan hasil yang diamati. RFC 3394 juga pilihan umum untuk membungkus kunci, tapi bukan yang dipakai tim.
- **Teks dibantu AI tanpa dicek ulang.** Laporan A3 menyebut "Antigravity IDE & ChatGPT". Detail yang sangat spesifik tapi tidak bisa ditelusuri (nomor versi, pesan status, perintah `certutil`) adalah pola umum teks AI yang tidak diverifikasi. Ini belum dikonfirmasi ke Jorell.
- **Angka tidak diperbarui.** Jumlah test 141 diambil dari ADR yang benar pada 29 Nov, tapi test bertambah setelahnya.

## Saran ke depan

- Setiap baris "PASSED" atau hasil pembaca PDF perlu disertai screenshot atau log di repo.
- Sebelum laporan dikumpulkan, cocokkan istilah teknis (algoritma, header, format AAD, versi) dengan file kode yang disebut.
- Tanyakan ke Jorell apakah tabel pembaca PDF memang pernah diuji di laptopnya. Kalau iya, minta screenshot-nya supaya bisa dipakai sebagai bukti.
