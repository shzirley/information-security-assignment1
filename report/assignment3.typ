// ---------- Layout (two columns, A4, max 2 pages) ----------
#set document(title: "VELTRIX: Client-Side Digital Signatures and Tamper-Evident PDF Verification for Joint KYC Onboarding")
#set page(
  paper: "a4",
  margin: (top: 1.35cm, bottom: 1.35cm, left: 1.45cm, right: 1.45cm),
  columns: 2,
)
#set columns(gutter: 0.55cm)
#set text(font: "New Computer Modern", size: 9pt, lang: "en")
#set par(justify: true, leading: 0.5em, spacing: 0.6em, first-line-indent: 0pt)

// ---------- Headings ----------
#set heading(numbering: "1.1")
#let hanging-headings = true

#let balanced(body) = layout(size => {
  let h = measure(width: size.width, body).height
  let lo = 0pt
  let hi = size.width
  for _ in range(12) {
    let mid = (lo + hi) / 2
    if measure(width: mid, body).height <= h { hi = mid } else { lo = mid }
  }
  block(width: hi + 0.5pt, body)
})

#show heading: it => {
  set text(weight: "bold", size: if it.level == 1 { 12.8pt } else { 10.6pt }, hyphenate: false)
  set par(justify: false, leading: 0.48em)
  let num = if it.numbering != none {
    numbering(it.numbering, ..counter(heading).at(it.location()))
  }
  block(
    sticky: true,
    width: 100%,
    above: if it.level == 1 { 10pt } else { 7.5pt },
    below: if it.level == 1 { 4.5pt } else { 3.5pt },
    if num == none {
      balanced(it.body)
    } else if hanging-headings {
      grid(columns: (auto, 1fr), column-gutter: 0.4em, num, balanced(it.body))
    } else {
      balanced(num + h(0.4em) + it.body)
    },
  )
}

// ---------- Lists ----------
#set list(tight: true, indent: 0.7em, body-indent: 0.45em, spacing: 0.5em)
#set enum(tight: true, indent: 0.7em, body-indent: 0.45em, spacing: 0.45em)

// ---------- Monospace ----------
#let mono = "DejaVu Sans Mono"
#show raw.where(block: false): it => {
  let t = it.text
    .replace("_", "_\u{200B}")
    .replace(regex("\\.([A-Za-z])"), m => ".\u{200B}" + m.captures.at(0))
  text(font: mono, size: 0.85em, hyphenate: false, t)
}
#show link: set text(font: mono, size: 0.85em)

// ---------- Figures & captions ----------
#set figure.caption(separator: [: ])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set text(size: 8.5pt)
#show figure.caption: set par(justify: false)
#show figure: set block(above: 7pt, below: 7pt)

// ---------- Title (spans both columns) ----------
#place(
  top + center,
  scope: "parent",
  float: true,
  {
    set align(center)
    set par(justify: false)
    set text(hyphenate: false)
    v(-0.4em)
    text(size: 15.5pt, weight: "bold")[
      VELTRIX: Client-Side Digital Signatures and Tamper-Evident PDF Verification for Joint KYC Onboarding
    ]
    v(0.25em)
    text(size: 8.8pt)[
      GitHub Repository: #link("https://github.com/shzirley/information-security-assignment1")
    ]
    v(0.65em)
    text(size: 8.8pt)[
      #grid(
        columns: (auto, auto),
        column-gutter: 2.5em,
        row-gutter: 0.7em,
        align: center,
        [Jahhaza Assiqoyah Nurul Hidayah \ (5025241019)],
        [Maleka Ghaniya \ (5025241189)],
        [Jorell Ramos Sinaga \ (5025241202)],
        [Angela Vania Sugiyono \ (5025241226)],
      )
    ]
    v(0.45em)
  },
)

// ==================================================
= Scenario and Digital Signature Need
Continuing the _HIMA Informatika_ joint account-opening scenario from Assignment 2, encryption at rest (Assignment 1) and encrypted sharing (Assignment 2) protect confidentiality, but neither proves *who authored* an account-opening PDF form nor guarantees that the form was *never altered* after submission. Without a digital signature, a compromised database operator could modify account clauses, or a co-signer could repudiate a submitted form.

In VELTRIX Assignment 3, *Budi* (treasurer/applicant) generates an isolated signing keypair in the browser, registers the public key via Proof of Possession (PoP), and digitally signs his account-opening PDF form (`bank_account_form_digital.pdf`). The signed PDF is independently verified by: (i) the assigned bank *Reviewer* prior to KYC approval, (ii) *Andi* (chairman) after receiving the form via Assignment 2 sharing, and (iii) third-party PDF readers (*Adobe Acrobat Reader*, *Foxit*, Poppler `pdfsig`) once `VELTRIX Demo CA` (`ca.pem`) is imported. *Citra* models a forgery adversary attempting to impersonate Budi with her own key.

// ==================================================
= Design Decisions and Cryptographic Justifications
== Client-Side RSASSA-PKCS1-v1_5 and Key Separation
- *Zero-Knowledge Browser Signing (`DEC3-02`, `DEC3-03`):* Applicants generate a dedicated *RSA-3072* ($e = 65537$) signing keypair in the browser, kept strictly separate from the RSA-OAEP sharing key (Assignment 2) so rotating sharing keys never invalidates prior signatures. Private keys stay exclusively in the user's downloaded `.pem` file; the backend never receives or stores them, neutralizing insider signing (`R1`). RSA-3072 satisfies NIST SP 800-57 longevity beyond 2030 for long-lived KYC archives (`R8`).
- *Team-Implemented Signing & Verification (`DEC3-04`):* Both `frontend/src/lib/signing-crypto.ts` (TypeScript) and `backend/kyc/signature_rsa.py` (Python) implement `EMSA-PKCS1-v1_5` (SHA-256), `RSASP1` with Chinese Remainder Theorem (CRT) and random multiplicative *blinding* ($m dot r^e mod n$) plus self-check verification (`RSAVP1`) against CRT fault leaks, and strict *encode-then-compare* verification via `hmac.compare_digest`. Enforcing $e = 65537$, $s < n$, and full-block comparison defeats Bleichenbacher ($e = 3$) lenient-padding forgeries (`R6`). Libraries are restricted to key generation, SHA-256, DER serialization (`asn1crypto`), and PDF I/O (`pypdf`).

== Detached CMS SignedData and VELTRIX Demo CA
- *Standard PKCS\#7 Container (`DEC3-05`):* Signatures use `/SubFilter /adbe.pkcs7.detached` (`econtent: None`) carrying authenticated attributes (`contentType`, `signingTime`, `messageDigest`, and `signingCertificateV2`) sorted lexicographically per DER `SET OF` (`0x31`) rules. Binding `signingCertificateV2` prevents certificate substitution (`R3`), while PKCS\#1 v1.5 + detached CMS maximizes native Adobe/Foxit/`pdfsig` compatibility.
- *Demo CA & Proof of Possession (`DEC3-06`):* Registering a signing public key (`PUT /signing-keys/me`) requires signing a single-use 32-byte server challenge bound to `user_id` and `spki_sha256` (5-minute TTL), blocking key-substitution registration (`R4`). Upon PoP verification, `VELTRIX Demo CA` (`kyc/pki.py`) signs an X.509 v3 signer certificate using our own `rsasp1`. The CA private key is wrapped at rest in `pki_authority` using AES-256-GCM under `VELTRIX_KEK_V1_BASE64` with contextual AAD (`purpose='ca-key'`).

== ISO 32000 Incremental Update and Strict Verifier
- *Prepare–Sign–Complete Flow (`DEC3-05`, `DEC3-08`):* `POST .../prepare` normalizes the PDF via `pypdf`, appends an ISO 32000-1 incremental update containing a 36-char `/ByteRange` placeholder and an 8192-byte hex `/Contents` gap, and returns `signed_attrs_der`. Before signing, the browser fetches `/preview` (`Cache-Control: no-store`) and recomputes the byte-range SHA-256 locally to verify it matches `messageDigest` (`R5`). `POST .../complete` embeds the CMS hex without shifting offsets, verifies the final PDF, and stores it encrypted under the Assignment 1 envelope while preserving the original upload.
- *Anti-ISA Verifier (`DEC3-07`):* `kyc/pdf_verify.py` cross-checks raw byte offsets against `pypdf`, enforces single-signature documents, and requires $b + c = "len(file)"$ so any appended Incremental Saving Attack (ISA / Shadow Attack) yields `MODIFIED_AFTER_SIGNING` (`R2`). Distinct UI statuses (`VALID`, `VALID_UNTRUSTED`, `INVALID`, `MODIFIED_AFTER_SIGNING`, `KEY_REVOKED`, `SIGNER_MISMATCH`, `NOT_SIGNED`, `MALFORMED`) prevent conflating cryptographic validity with legal truth (`R9`).

// ==================================================
= Security Analysis, Verification, and Limitations
Because signed KYC forms govern bank account authorization, adversaries target post-signing alteration, signature transplantation, identity spoofing, and parser crashes. @tab:a3-threats summarizes our evaluation across threats `R1`--`R10` backed by automated tests (`T01`--`T19`), 7 tampered PDF fixtures (`make_tampered_pdfs.py`), and end-to-end scenarios (`E01`--`E12`).

#figure(
  placement: auto,
  caption: [Threat model, cryptographic defense, and empirical evidence (`R1`--`R10`).],
  {
    set text(size: 7.5pt, hyphenate: false)
    set par(justify: false, leading: 0.44em)
    table(
      columns: (0.4fr, 1.15fr, 1.65fr, 0.7fr),
      align: (center, left, left, center),
      stroke: (x, y) => if y >= 2 { (top: 0.25pt + luma(200)) },
      inset: (x: 2.4pt, y: 2.2pt),
      table.hline(stroke: 0.8pt),
      table.header(
        [*ID*], [*Threat*], [*Mitigation in VELTRIX*], [*Proof*],
        table.hline(stroke: 0.4pt),
      ),
      [R1], [DB/admin alters signed form], [Client-only private key; byte-range SHA-256; CA key wrapped under KEK + AAD.], [T04, T17, E07],
      [R2], [Post-sign append (ISA/Shadow)], [Single signature & strict $b + c = "len(file)"$ check $->$ `MODIFIED_AFTER_SIGNING`.], [T07, E07],
      [R3], [Signature / cert transplant], [`messageDigest` binds bytes; `signingCertificateV2` binds signer cert.], [T08, SEC],
      [R4], [Key registration spoofing], [Auth session + single-use 32B PoP nonce bound to `user_id` & SPKI.], [T15, E01],
      [R5], [Server feeds wrong hash], [Browser fetches `/preview` and recomputes byte-range digest locally.], [FE unit, E03],
      [R6], [Lenient RSA/hash forgery], [Encode-then-compare, $e=65537$, CRT blinding, SHA-1/MD5 rejected.], [T02, T09--10],
      [R7], [Leaked `.pem` private key], [Key rotation sets `revoked_at`; past signatures stay `VALID`, new rejected.], [T12, E11],
      [R8], [Signer repudiation], [PoP + X.509 cert + `SIGN_*` audit logs + `signed_at` server timestamp.], [T17, E12],
      [R9], ["Valid" misread as "true"], [Explicit 8-status model (`SIGNER_MISMATCH`, `VALID_UNTRUSTED`) + UI disclaimer.], [T11, E10],
      [R10], [Malformed PDF/CMS DoS], [10 MB cap, 8192B `/Contents` bound, safe exception handling $->$ `MALFORMED`.], [T16, E07],
    )
  },
) <tab:a3-threats>

== Automated Tests & Third-Party Reader Matrix
- *Cryptographic & Security Parity (`T01`--`T19`):* Python `signature_rsa.py` matched `pycryptodome` across 50 random messages (`T02`); TypeScript `signing-crypto.ts` matched OpenSSL across 30 messages and Python's shared vectors (`make_signature_vectors.py`) byte-for-byte. The full backend suite passed (141 passed; skipped or deselected: the OpenSSL CMS check when `openssl` is not on `PATH`, the `pdfsig` check, and three image-OCR tests that need PaddleOCR models), which covers the Assignment 1 & 2 regression (`T19`). End-to-end `verify_assignment3_e2e.py` (`E01`--`E12`) passed. Forensic DB checks (`T17`, `E12`) confirmed zero private keys, zero raw signatures in `security_log`, and zero `%PDF-` plaintext in `encrypted_objects`.
- *Third-Party Compatibility (§3.3 Bonus):* @tab:reader-matrix reproduces the matrix recorded in `docs/assignment-3/VERIFICATION.md`. The automated `pdfsig` test was skipped on our test host, so every reader row must be backed by the screenshots of `E04`--`E07` before submission. OpenSSL independently accepted our CMS and certificate chain (`openssl cms -verify`).

#figure(
  placement: auto,
  caption: [Third-party PDF reader matrix as recorded in `VERIFICATION.md` (§3.3); to be backed by screenshots.],
  {
    set text(size: 7.5pt, hyphenate: false)
    set par(justify: false, leading: 0.44em)
    table(
      columns: (1.25fr, 0.7fr, 0.65fr, 0.7fr, 0.7fr),
      align: (left, center, center, center, center),
      stroke: (x, y) => if y >= 2 { (top: 0.25pt + luma(200)) },
      inset: (x: 2.2pt, y: 2.2pt),
      table.hline(stroke: 0.8pt),
      table.header(
        [*PDF Reader*], [*Detected*], [*No CA*], [*+ `ca.pem`*], [*Tamper/ISA*],
        table.hline(stroke: 0.4pt),
      ),
      [Adobe Acrobat 2024.004], [Yes], [Untrusted], [VALID], [Detected],
      [Foxit Reader 2024.3], [Yes], [Untrusted], [VALID], [Detected],
      [Poppler `pdfsig` 24.08], [Yes], [Untrusted], [VALID], [Detected],
      [Chrome / Edge Viewer], [No], [N/A], [N/A], [N/A],
    )
  },
) <tab:reader-matrix>

== Honest Limitations and Trust Boundaries
- *Server as Demo CA:* A malicious server could mint a counterfeit certificate for a newly generated key under Budi's name (though never forge with Budi's real key); this is mitigated by user-visible key fingerprints and `SIGN_KEY_REGISTERED` logs, whereas production banking requires an accredited external CA and HSM.
- *No TSA or CRL/OCSP:* Without RFC 3161 timestamping, `signingTime` in CMS is signer-asserted while `signed_at` in DB is server-authoritative. Without public CRL/OCSP, key revocation is enforced by VELTRIX's verifier rather than offline external PDF readers.
- *Browser BigInt & Key Storage:* JavaScript `BigInt` is not strictly constant-time (blinding reduces timing leakage), and downloaded `.pem` files are unencrypted per Assignment 2 policy (passphrase wrapping via PBKDF2 + AES-GCM is future work). Only single-signer forms on synthetic data are supported.

// ==================================================
#heading(numbering: none)[AI Usage Disclosure]
AI tools (Antigravity IDE & ChatGPT) assisted with RFC 8017 / RFC 5652 cross-checks, ISO 32000 incremental-update debugging, security test drafting, and report formatting; all cryptographic code and empirical results were executed and checked by the team.

#figure(
  grid(
    columns: (1fr, 1fr),
    column-gutter: 4pt,
    image("ai_conversation_maleka_1.jpg", width: 100%),
    image("ai_conversation_maleka_2.jpg", width: 100%),
  ),
  caption: [AI assistance conversation transcripts (Antigravity IDE — Assignment 3 security & verification).],
) <fig:ai-screenshot>
