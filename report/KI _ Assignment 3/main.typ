// ============================================================
// VELTRIX BankKYC -- Assignment 3: Digital Signatures & PDF Integrity
// ============================================================

// ---------- Toggle: set to true once ai_conversation_screenshot.jpeg is in report/ ----------
#let has-ai-screenshot = true

// ---------- Warna (sama dengan definisi xcolor di LaTeX) ----------
#let ink    = rgb("#17253A")
#let accent = rgb("#155BC5")
#let muted  = rgb("#485569")

// ---------- Halaman: A4, dua kolom, footer bernomor ----------
#set document(title: "VELTRIX BankKYC: ISO 32000 Digital Signatures, CMS SignedData, and Incremental-Update Integrity for KYC Form Authentication")
#set page(
  paper: "a4",
  margin: (top: 1.55cm + 3.1pt, bottom: 1.48cm, left: 1.6cm, right: 1.6cm),
  columns: 2,
  footer-descent: 0.35cm - 2pt,
  footer: context align(center, text(size: 8pt, fill: muted)[
    VELTRIX BankKYC #h(1em) | #h(1em) Academic prototype #h(1em) | #h(1em) #counter(page).display()/#counter(page).final().first()
  ]),
)
#set columns(gutter: 0.68cm)

// ---------- Teks ----------
#set text(font: "New Computer Modern", size: 10pt, lang: "en")
#set par(justify: true, leading: 0.481em, spacing: 0.711em, first-line-indent: 0pt)
#show link: set text(fill: accent)

// ---------- Heading (titlesec compact) ----------
#set heading(numbering: "1.")
#show heading: it => {
  let num = if it.numbering != none {
    numbering(it.numbering, ..counter(heading).at(it.location())) + h(0.45em)
  }
  set par(justify: false)
  if it.level == 1 {
    block(
      sticky: true,
      above: 14pt,
      below: 8pt,
      text(size: 10pt, weight: "bold", fill: ink, num + it.body),
    )
  } else {
    block(
      sticky: true,
      above: 10pt,
      below: 7pt,
      text(size: 9pt, weight: "bold", fill: accent, num + it.body),
    )
  }
}

// ---------- Daftar poin ----------
#set list(tight: true, indent: 0.45em, body-indent: 0.5em)
#show list: it => block(above: 8pt, below: 7pt, it)
#set enum(tight: true, indent: 0.45em, body-indent: 0.5em)
#show enum: it => block(above: 8pt, below: 7pt, it)

// ---------- Monospace (kode inline) ----------
#let mono = "DejaVu Sans Mono"
#show raw.where(block: false): it => {
  let t = it.text
    .replace("_", "_\u{200B}")
    .replace(regex("\\.([A-Za-z])"), m => ".\u{200B}" + m.captures.at(0))
  text(font: mono, size: 0.85em, hyphenate: false, t)
}

// ---------- Math ----------
#show math.equation.where(block: true): set block(above: 6pt, below: 6pt)

// ---------- Tabel & caption ----------
#set figure.caption(separator: [: ])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set text(size: 8pt)
#set figure(gap: 4pt)
#show figure: set block(above: 14pt, below: 11pt)

// ============================================================
// Judul (membentang dua kolom)
// ============================================================
#place(
  top + center,
  scope: "parent",
  float: true,
  clearance: 13pt,
  {
    set align(center)
    set par(justify: false, spacing: 0pt)
    v(6pt)
    text(size: 14.4pt, weight: "bold", fill: ink)[
      #set par(leading: 3.1pt)
      VELTRIX BankKYC: ISO 32000 Digital Signatures, CMS SignedData, \
      and Incremental-Update Integrity for KYC Form Authentication
    ]
    v(7pt)
    text(size: 8pt)[
      #set par(leading: 6.2pt)
      Jahhaza Assiqoyah Nurul Hidayah (5025241019) #h(0.4em)•#h(0.4em) Maleka Ghaniya (5025241189) \
      Jorell Ramos Sinaga (5025241202) #h(0.4em)•#h(0.4em) Angela Vania Sugiyono (5025241226)
    ]
    v(8pt)
    text(size: 8pt)[
      *Code:* #link("https://github.com/shzirley/information-security-assignment1")[github.com/shzirley/information-security-assignment1]
      #h(1em)
      *AI transcript:* #link("https://app.notion.com/p/tugas3-convo-428c81a95b6380a88e0ed13ac0f88f30")[Claude Code conversation]
    ]
    v(9pt)
    line(length: 100%, stroke: 0.8pt + accent)
  },
)

// ============================================================
// Isi
// ============================================================
= Scenario, Actors, and Regulatory Drivers
*Setting and business necessity.* While Assignments 1 and 2 established AES-256-GCM encrypted evidence storage and secure cross-applicant document sharing, customer onboarding mandates an immutable audit trail when account declarations leave the security boundary of the vault. Under Indonesia's Electronic Information and Transactions Law (UU ITE 11/2008 as amended by UU 1/2024, Art. 11) [1], Financial Services Authority regulation POJK 21/2023 on Digital Commercial Banking [2], and the Personal Data Protection Act (UU PDP 27/2022) [3], financial institutions must guarantee signer non-repudiation and tamper-evidence for digital KYC declarations. Encrypting PDF documents at rest secures confidentiality within `bankkyc.db`, but once exported or submitted to auditors, the document must remain self-verifying, proving signer authenticity and bitstream integrity.

*Actors and operational workflow.* The signature ecosystem coordinates three distinct actors:
- *Budi (Applicant / Signer):* Completes the account opening form, generates an asymmetric signing key locally, registers his certified public key, and digitally signs the standardized KYC declaration PDF (`bank_account_form_digital.pdf`).
- *Bank Reviewer / Compliance Officer:* Inspects submitted onboarding packages, validates the cryptographic signature against the bank's PKI, and verifies that the document byte-range contains no unauthorized post-signing modifications.
- *Citra (Adversary):* Attempts unauthorized form alteration, visual overlay replacement (Incremental Save Attacks), signature stripping, or identity impersonation.

*Key generation, separation, and PoP registration (`DEC3-02`, `DEC3-03`, `DEC3-06`).* Applicants generate a dedicated RSA-3072 ($e = 65537$) signing keypair locally inside the browser using Web Crypto, downloading the private key as a `.pem` file. This key is kept strictly isolated from the RSA-OAEP sharing key (Assignment 2), ensuring that sharing key rotations never invalidate historical document signatures. To defeat public-key substitution attacks (`R4`), the `/signing-keys/me` endpoint enforces Proof-of-Possession (PoP): the applicant signs a single-use 32-byte server challenge nonce bound to `user_id` and SPKI digest (5-minute TTL). Upon PoP verification, the VELTRIX Demo Root CA issues a 2-year X.509 v3 signer certificate. The CA private key is encrypted at rest in `pki_authority` via AES-256-GCM under the master KEK with contextual AAD (`purpose='ca-key'`).

= Architecture and Cryptographic Rationale
*ISO 32000-1 incremental update signing (`DEC3-05`, `DEC3-08`).* Conforming to ISO 32000-1 §12.8 [4], VELTRIX signs PDF documents without altering original bytes. The base document is normalized via `pypdf`, and an incremental update is appended containing a Signature Dictionary (`/Type /Sig`), visual appearance (`/FT /Sig`), and SubFilter `/adbe.pkcs7.detached`. To break the circular dependency of embedding a cryptographic signature inside the file being signed, the engine preallocates an 8,192-byte hexadecimal placeholder in `/Contents` and specifies byte boundaries via `/ByteRange [0 a b c]`. The digest spans all bytes from `0` to `a` (preceding `/Contents`) and `b` to `b+c` (following `/Contents` to the exact end of file):
$ "ByteRange" = [0, a, b, c] #h(1em) ("where" #h(0.3em) b + c = "filesize") $
Before signing, the browser client fetches `/preview` (`Cache-Control: no-store`) and independently recalculates the byte-range digest to verify that the server-prepared envelope matches the rendered document bitstream (`R5`).

*Cryptographic primitives and side-channel hardening (`DEC3-04`).* Rather than relying on external blackbox libraries, VELTRIX implements `EMSA-PKCS1-v1_5` with SHA-256 in both TypeScript (`signing-crypto.ts`) and Python (`signature_rsa.py`). `RSASP1` executes with Chinese Remainder Theorem (CRT) acceleration, hardened by random multiplicative blinding ($m dot r^e mod n$) to eliminate timing leakage and self-check verification (`RSAVP1`) against CRT fault injection. Verification executes strict *encode-then-compare* via constant-time `hmac.compare_digest`. Enforcing $e = 65537$, $s < n$, and full-block equality defeats Bleichenbacher lenient-padding forgeries (`R6`). Document hash and `signingTime` are encapsulated in DER authenticated attributes (`signedAttrs`), ensuring metadata cannot be manipulated independently.

*Anti-Incremental-Save-Attack (Anti-ISA) defense (`DEC3-07`).* While ISO 32000 permits post-signing incremental updates, visual overlays can alter document semantics without breaking the original signed byte-range (Shadow Attacks). VELTRIX's verification engine strictly enforces an anti-ISA invariant:
$ b + c = "len"("PDF") $
Any byte appended beyond boundary $b + c$ immediately flags the file as `MODIFIED_AFTER_SIGNING`, rejecting post-signing tampering (`R2`). The verifier outputs explicit granular statuses (`VALID`, `VALID_UNTRUSTED`, `INVALID`, `MODIFIED_AFTER_SIGNING`, `KEY_REVOKED`, `SIGNER_MISMATCH`, `NOT_SIGNED`, `MALFORMED`), preventing cryptographic validity from being misconstrued as identity truth (`R9`).

#pagebreak()

= Threat Model and Security Evaluation
*Adversaries and attack surfaces.* The digital signature architecture is evaluated against malicious tampering, structural stripping, visual overwrites, and certificate impersonation. @tab:threat-analysis maps primary threat vectors (`R1`--`R10`) to cryptographic mitigations and automated verification evidence.

#figure(
  placement: auto,
  caption: [Threat modeling, attack vectors, and design resilience analysis (`R1`--`R10`).],
  {
    set text(size: 7.2pt, hyphenate: false)
    set par(justify: false, leading: 0.44em)
    table(
      columns: (0.45fr, 1.15fr, 1.8fr, 0.6fr),
      align: (center, left, left, center),
      stroke: none,
      inset: (x, y) => (
        left:   if x == 0 { 0pt } else { 2.5pt },
        right:  if x == 3 { 0pt } else { 2.5pt },
        top:    if y == 0 or y == 1 { 1.8pt + 2.5pt } else { 1.8pt },
        bottom: if y == 0 { 1.8pt + 2.5pt } else if y == 10 { 1.8pt + 1.5pt } else { 1.8pt },
      ),
      table.hline(stroke: 0.8pt),
      table.header(
        [*ID*], [*Threat Vector*], [*Mitigation & Cryptographic Proof*], [*Result*],
        table.hline(stroke: 0.4pt),
      ),
      [R1], [Admin/DB alters form], [Client-only private key; byte-range SHA-256; CA key under KEK+AAD.], [PASS (T04)],
      [R2], [Post-sign append (ISA)], [Anti-ISA check ($b + c < "len"$) yields `MODIFIED_AFTER_SIGNING`.], [PASS (T07)],
      [R3], [Signature transplant], [`messageDigest` binds bytes; `signingCertificateV2` binds cert.], [PASS (T08)],
      [R4], [Key registration spoof], [Auth session + single-use 32B PoP challenge bound to user & SPKI.], [PASS (T15)],
      [R5], [Server feeds fake hash], [Browser fetches `/preview` and recalculates byte-range digest locally.], [PASS (E03)],
      [R6], [Lenient RSA forgery], [Encode-then-compare, $e=65537$, CRT blinding; SHA-1/MD5 rejected.], [PASS (T02)],
      [R7], [Leaked private key], [Key rotation sets `revoked_at`; historical signatures valid, new rejected.], [PASS (T12)],
      [R8], [Signer repudiation], [PoP + X.509 cert + `SIGN_*` audit log + authoritative server timestamp.], [PASS (T17)],
      [R9], [Validity misreading], [Granular 8-status model (`SIGNER_MISMATCH`, `VALID_UNTRUSTED`).], [PASS (T11)],
      [R10], [Malformed PDF DoS], [10 MB file cap, 8192B hex gap bound, safe exception handling.], [PASS (T16)],
      table.hline(stroke: 0.8pt),
    )
  },
) <tab:threat-analysis>

*Empirical verification and standards conformance.* The backend suite passed 146 of 147 tests (1 skipped), and the end-to-end scenarios `E01`--`E12` were captured in the browser (`E05` pending; `E06` via OpenSSL):
- *Cryptographic parity:* Python `signature_rsa.py` matched `pycryptodome` across 50 random vectors (`T02`); TypeScript `signing-crypto.ts` matched OpenSSL across 30 random messages byte-for-byte, plus 5 shared Python vectors (`make_signature_vectors.py`).
- *Tampering resilience:* The automated generator synthesized 7 corrupt PDF variants (`make_tampered_pdfs.py`). All were correctly classified: byte-flipping yielded `INVALID`; incremental appends yielded `MODIFIED_AFTER_SIGNING`; stripped signatures yielded `NOT_SIGNED`; and corrupted xref structures yielded `MALFORMED`.
- *Storage forensics (`T17`, `E12`):* DB audits confirmed zero plaintext `%PDF-` in `encrypted_objects`, zero raw private keys, and zero unmasked signatures in `security_log`.
- *Reader interoperability:* Microsoft Edge 158 detected the signature, reported the document as unmodified, and flagged both content edits and appended bytes; without a trusted CA it reports the signer as unverified. OpenSSL `cms -verify` independently validated the embedded CMS against `ca.pem`. Adobe, Foxit, and `pdfsig` were not tested (@tab:reader-matrix).

#figure(
  placement: auto,
  caption: [Third-party PDF reader compatibility matrix (§3.3).],
  {
    set text(size: 7.2pt, hyphenate: false)
    set par(justify: false, leading: 0.44em)
    table(
      columns: (1.3fr, 0.7fr, 0.7fr, 0.7fr, 0.7fr),
      align: (left, center, center, center, center),
      stroke: none,
      inset: (x, y) => (
        left:   if x == 0 { 0pt } else { 2.5pt },
        right:  if x == 4 { 0pt } else { 2.5pt },
        top:    if y == 0 or y == 1 { 1.8pt + 2.5pt } else { 1.8pt },
        bottom: if y == 0 { 1.8pt + 2.5pt } else if y == 4 { 1.8pt + 1.5pt } else { 1.8pt },
      ),
      table.hline(stroke: 0.8pt),
      table.header(
        [*PDF Reader*], [*Detected*], [*No CA*], [*+ `ca.pem`*], [*Tamper/ISA*],
        table.hline(stroke: 0.4pt),
      ),
      [Microsoft Edge 158], [Yes], [Unverified], [Not tested], [Detected],
      [OpenSSL 3.5 `cms` (CMS only)], [N/A], [N/A], [VALID], [N/A],
      [Adobe Acrobat Reader], [Not tested], [Not tested], [Not tested], [Not tested],
      [Foxit / Poppler `pdfsig`], [Not tested], [Not tested], [Not tested], [Not tested],
      table.hline(stroke: 0.8pt),
    )
  },
) <tab:reader-matrix>

#colbreak()

= Conclusion and Limitations
*Trust boundaries and operational trade-offs.* VELTRIX demonstrates that standards-compliant digital signatures can be achieved within web-first digital banking architectures using ISO 32000-1 incremental updates and RFC 5652 CMS envelopes. Nonetheless, operational boundaries must be acknowledged:
- *Server-operated Root CA:* In this academic prototype, the bank server operates the Root CA. In commercial banking, certificates must be issued by a licensed Certificate Authority (PSrE) accredited under Komdigi with HSM storage.
- *Absence of External RFC 3161 TSA:* Both the CMS `signingTime` and `signed_at` come from the bank server's clock. Cryptographic non-repudiation against clock manipulation requires an external RFC 3161 Time Stamping Authority.
- *Browser BigInt & Key Storage:* JavaScript `BigInt` lacks strict constant-time guarantees (mitigated by blinding), and client `.pem` files are stored unencrypted on disk.
- *Analog screen exfiltration:* Digital signatures provide mathematical non-repudiation, but cannot prevent photographing rendered screens.

// ==================================================
#heading(numbering: none)[AI Usage Disclosure]
AI tools (Antigravity IDE, ChatGPT, Claude Code) assisted with RFC 8017 / RFC 5652 cross-checks, ISO 32000 byte offsets, the signing frontend, test drafting, `E01`--`E12` evidence, and formatting; the team reviewed and tested all output (@fig:ai-screenshot). Transcript: #link("https://app.notion.com/p/tugas3-convo-428c81a95b6380a88e0ed13ac0f88f30")[Claude Code conversation].

#if has-ai-screenshot [
  #figure(
    image("ai_conversation_screenshot.png", width: 90%),
    caption: [Excerpt from the Claude Code session: interpreting the Assignment 3 task allocation.],
  ) <fig:ai-screenshot>
] else [
  #align(center)[
    #block(
      width: 95%,
      height: 2.2cm,
      stroke: 0.5pt + muted,
      radius: 2pt,
      inset: 6pt,
      align(center + horizon)[
        #text(size: 8pt, fill: muted)[
          _(Screenshot placeholder: set `has-ai-screenshot` to `true` once `ai_conversation_screenshot.jpeg` is placed in `report/`)_
        ]
      ],
    )
  ]
]

// ==================================================
// References (at the very end)
#block(
  sticky: true,
  above: 11pt,
  below: 4pt,
  text(size: 10pt, weight: "bold", fill: ink)[References],
)
#block[
  #set text(size: 7pt)
  #set par(leading: 0.43em, spacing: 0.64em)
  [1] Republic of Indonesia, #link("https://jdih.komdigi.go.id/produk_hukum/view/id/857/")[Law No. 1/2024 amending Law No. 11/2008 on Electronic Information and Transactions (UU ITE)], Art. 11.

  [2] OJK, #link("https://ojk.go.id/id/regulasi/Pages/Layanan-Digital-oleh-Bank-Umum.aspx")[POJK No. 21/2023 on Digital Services by Commercial Banks].

  [3] Republic of Indonesia, #link("https://jdih.komdigi.go.id/produk_hukum/view/id/832/")[Law No. 27/2022 on Personal Data Protection (UU PDP)], Art. 4.

  [4] ISO, #link("https://www.iso.org/standard/51502.html")[ISO 32000-1:2008 Document Management — Portable Document Format — Part 1: PDF 1.7], §12.8.

  [5] R. Housley, #link("https://www.rfc-editor.org/rfc/rfc5652")[IETF RFC 5652: Cryptographic Message Syntax (CMS)], 2009.

  [6] K. Moriarty et al., #link("https://www.rfc-editor.org/rfc/rfc8017")[IETF RFC 8017: PKCS \#1: RSA Cryptography Specifications Version 2.2], 2016.

  [7] E. Barker, #link("https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final")[NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management], 2020.
]
