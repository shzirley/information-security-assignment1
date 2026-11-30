// ============================================================
// VELTRIX BankKYC -- Assignment 2: Key Management & Document Sharing
// ============================================================

// ---------- Toggle: set to true once ai_conversation_screenshot.jpeg is in report/ ----------
#let has-ai-screenshot = true

// ---------- Warna (sama dengan definisi xcolor di LaTeX) ----------
#let ink    = rgb("#17253A")
#let accent = rgb("#155BC5")
#let muted  = rgb("#485569")

// ---------- Halaman: A4, dua kolom, footer bernomor ----------
#set document(title: "VELTRIX BankKYC: Cross-Applicant Key Management and Secure Document Sharing for Joint Onboarding")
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
      above: 15.3pt,
      below: 8.8pt,
      text(size: 10pt, weight: "bold", fill: ink, num + it.body),
    )
  } else {
    block(
      sticky: true,
      above: 11.5pt,
      below: 7.8pt,
      text(size: 9pt, weight: "bold", fill: accent, num + it.body),
    )
  }
}

// ---------- Daftar poin ----------
#set list(tight: true, indent: 0.45em, body-indent: 0.5em)
#show list: it => block(above: 9.2pt, below: 7.6pt, it)
#set enum(tight: true, indent: 0.45em, body-indent: 0.5em)
#show enum: it => block(above: 9.2pt, below: 7.6pt, it)

// ---------- Monospace (kode inline) ----------
#let mono = "DejaVu Sans Mono"
#show raw.where(block: false): it => {
  let t = it.text
    .replace("_", "_\u{200B}")
    .replace(regex("\\.([A-Za-z])"), m => ".\u{200B}" + m.captures.at(0))
  text(font: mono, size: 0.85em, hyphenate: false, t)
}

// ---------- Math ----------
#show math.equation.where(block: true): set block(above: 8pt, below: 8pt)

// ---------- Tabel & caption ----------
#set figure.caption(separator: [: ])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set text(size: 8pt)
#set figure(gap: 4.2pt)
#show figure: set block(above: 20pt, below: 14pt)

// ============================================================
// Judul (membentang dua kolom)
// ============================================================
#place(
  top + center,
  scope: "parent",
  float: true,
  clearance: 14.5pt,
  {
    set align(center)
    set par(justify: false, spacing: 0pt)
    v(6.9pt)
    text(size: 14.4pt, weight: "bold", fill: ink)[
      #set par(leading: 3.1pt)
      VELTRIX BankKYC: Cross-Applicant Key Management \
      and Secure Document Sharing for Joint Onboarding
    ]
    v(7.5pt)
    text(size: 8pt)[
      #set par(leading: 6.2pt)
      Jahhaza Assiqoyah Nurul Hidayah (5025241019) #h(0.4em)•#h(0.4em) Maleka Ghaniya (5025241189) \
      Jorell Ramos Sinaga (5025241202) #h(0.4em)•#h(0.4em) Angela Vania Sugiyono (5025241226)
    ]
    v(9pt)
    text(size: 8pt)[
      *Code:* #link("https://github.com/shzirley/information-security-assignment1")[github.com/shzirley/information-security-assignment1]
      #h(1em)
      *AI transcript:* #link("https://app.notion.com/p/tugas-3-428c81a95b638025ba0cdca89449e9c0")[Claude Code conversation]
    ]
    v(10pt)
    line(length: 100%, stroke: 0.8pt + accent)
  },
)

// ============================================================
// Isi
// ============================================================
= Scenario, Actors, and Sharing Requirements
*Setting and problem context.* VELTRIX BankKYC extends the single-applicant evidence vault from Assignment 1 to dual-signatory organizational onboarding. Opening an institutional account (_e.g._, a student association such as _HIMA Informatika_) requires primary executive officers to present verified identity credentials under OJK POJK 21/2023 on Electronic Customer Due Diligence [2] and Indonesia's Personal Data Protection Act (UU PDP 27/2022) [1]. In this workflow, the association chairman (*Andi*, Requester) must compile a consolidated KYC dossier incorporating identity cards (KTP) and opening declarations from the treasurer (*Budi*, Data Owner).

*Why data sharing is needed.* Direct out-of-band transmission of unencrypted identity cards over email or messaging channels exposes sensitive PII to eavesdropping, phishing, and uncontrolled duplication. Conversely, granting unconditional lateral server access to all co-signers violates data sovereignty: the evidence owner must retain explicit consent, granular item selection, and revocation rights, while repelling unauthorized peers (*Citra*, an Unrelated Student). Controlled, owner-mediated sharing resolves this tension without leaving persistent unencrypted files in application storage.

*Sharing lifecycle and user interactions.* The sharing protocol follows a five-stage lifecycle:
+ *Request initiation:* Andi requests access to specific evidence items within Budi's application, recording operational purpose (`PENDING`).
+ *Owner verification & approval:* Budi reviews the request, inspects Andi's public-key fingerprint out-of-band, and grants approval (`APPROVED`).
+ *Out-of-band delivery:* The server derives an isolated symmetric key, re-encrypts the selected items, wraps the symmetric key under Andi's public key, and outputs an armored transit token (`VELTRIX-SHARE-1.<base64url>`) for Budi to transmit.
+ *Client-side unwrapping:* Andi imports his private key `.pem` in the browser; Web Crypto unwraps the symmetric key locally and streams decrypted evidence into ephemeral browser memory.
+ *Revocation & crypto-shredding:* Budi can revoke access on demand (`REVOKED`), or the 7-day TTL lapses (`EXPIRED`), after which the next access check destroys the key server-side.

= Sharing Architecture and Cryptographic Rationale
*Client-side asymmetric keying.* Andi generates a 2048-bit RSA-OAEP keypair ($e = 65537$, SHA-256) entirely inside the browser using the Web Crypto API, downloading the private key locally as a PKCS\#8 `.pem` file. This architecture ensures the server never receives, logs, or stores private keys, mitigating plaintext exposure from database leaks. RSA-OAEP provides provable IND-CCA2 security under standard assumptions [5], avoiding the Bleichenbacher padding oracle vulnerabilities that undermine PKCS\#1 v1.5. To counter Man-in-the-Middle (MitM) substitutions during public-key registration, the interface computes an SHA-256 SPKI digest and displays a 16-hex fingerprint for visual out-of-band verification.

*Ephemeral re-encryption and contextual binding.* Rather than exposing the persistent storage keys from Assignment 1, the backend instantiates an isolated 256-bit symmetric key ($K_"share"$) per request via `secrets.token_bytes(32)`. Selected evidence items are re-encrypted under AES-256-GCM [3]. To prevent cross-item substitution and replay attacks, VELTRIX binds each payload to strict Additional Authenticated Data (AAD) [4], encoded as canonical JSON:
#align(center, text(size: 8.5pt)[`AAD = JSON{request_id, item_id, owner_id, requester_id, kind}`])
This cryptographic binding couples each ciphertext block to its specific request and item context, ensuring an adversary cannot swap an encrypted KTP into an office form slot.

*At-rest key wrapping and transit armoring.* At rest, the server wraps $K_"share"$ under the server Master Key-Encryption Key ($"KEK"$) using AES-256-GCM, with AAD binding the purpose (`share-key`), request, owner, and requester identifiers [3]. For transit, $K_"share"$ is wrapped under Andi's public key into a structured envelope:
$ "VELTRIX-SHARE-1." || "base64url"(\{ "alg": "RSA-OAEP-256", ... \}) $
No unencrypted symmetric keys reside at rest in `bankkyc.db`. Transit armoring guarantees that even if the token is intercepted in email transit, only Andi's local private key can recover $K_"share"$.

*Memory hygiene and crypto-shredding.* Document endpoints stream decrypted payloads with `Cache-Control: no-store`. Previews are mounted via `URL.createObjectURL` and immediately unlinked via `URL.revokeObjectURL` upon modal closure, preventing disk-swap leakage. When revoked or expired, the backend overwrites `wrapped_share_key` with `NULL` and purges `share_items` records. Lacking both key and ciphertext, forensic reconstruction is precluded under standard cryptographic assumptions.

#pagebreak()

= Threat Model and Security Evaluation
*Adversaries and failure modes.* Dual-signatory workflows face threats distinct from single-applicant storage: unauthorized peer eavesdropping, malicious token interception, record substitution, and stale access after officer departure. As detailed in @tab:threat-analysis, the architecture is assessed across five representative failure modes:

#figure(
  placement: auto,
  caption: [Threat modeling, attack vectors, and design resilience analysis.],
  {
    set text(size: 7.5pt, hyphenate: false)
    set par(justify: false, leading: 0.46em)
    table(
      columns: (1fr, 1.1fr, 1.9fr, auto),
      align: (left, left, left, center),
      stroke: none,
      inset: (x, y) => (
        left:   if x == 0 { 0pt } else { 3pt },
        right:  if x == 3 { 0pt } else { 3pt },
        top:    if y == 0 or y == 1 { 1.9pt + 2.8pt } else { 1.9pt },
        bottom: if y == 0 { 1.9pt + 2.7pt } else if y == 5 { 1.9pt + 1.7pt } else { 1.9pt },
      ),
      table.hline(stroke: 0.8pt),
      [*Threat Vector*], [*Failure Mode*], [*Mitigation & Cryptographic Proof*], [*Result*],
      table.hline(stroke: 0.4pt),
      [OOB Interception (Citra)], [Adversary captures emailed token], [RSA-OAEP rejects Citra's private key (bad padding); API checks requester identity (403).], [PASS],
      [Ciphertext Tampering], [Adversary flips bits in storage], [AES-GCM tag mismatch immediately halts decryption; zero plaintext leakage.], [PASS],
      [Cross-Item Swap], [Adversary exchanges KTP with Form], [Contextual AAD mismatch fails GCM integrity check; swapping detected.], [PASS],
      [Stale Access Replay], [Requester accesses revoked data], [Crypto-shredding: key nulled, `share_items` deleted; API returns 403.], [PASS],
      [Database Leak], [Attacker steals raw SQLite DB], [Zero plaintext PII on disk; symmetric keys remain wrapped under KEK.], [PASS],
      table.hline(stroke: 0.8pt),
    )
  },
) <tab:threat-analysis>

*Empirical verification and document integrity.* Across 11 automated pytest test suites (implementing security assertions T01--T14) and 10 end-to-end scenarios (E01--E10), the implementation passed all assertions:
- *Byte-identical restoration:* Decrypted assets matched original submissions bit-for-bit: Profile JSON (305 B, SHA-256 `fd37d7bd...`), KTP Image (60,617 B, SHA-256 `92f7b399...`), and Form PDF (3,294 B, SHA-256 `e3220409...`).
- *Adversarial rejection:* Citra's attempt to unwrap the package was cryptographically rejected by Web Crypto (`DOMException: OperationError`), while direct API download attempts failed with `403 SHARE_OPEN_DENIED`.
- *Storage forensics (E09):* Inspection of `bankkyc.db` under `APPROVED` status confirmed ciphertext-only persistence with zero raw PII strings (NIK or name). Following `REVOKED` execution, `wrapped_share_key` was verified as `NULL` and `share_items` count dropped to 0.

#colbreak()

= Conclusion and Limitations
*Trust boundaries and trade-offs.* VELTRIX demonstrates that cross-applicant document sharing can achieve auditable, owner-controlled privacy without distributing long-lived server keys. However, several realistic boundaries remain:
- *Trusted broker re-encryption:* The application server acts as a trusted intermediary that transiently handles decrypted items in volatile memory during re-encryption. Asymmetric wrapping protects the delivery medium, not against a compromised host kernel.
- *Private key recovery:* Client-side key retention implies that losing Andi's local `.pem` file is irrecoverable; recovery requires key regeneration and a new sharing approval.
- *Human verification dependency:* Protection against public-key substitution relies on Budi manually confirming the 16-hex fingerprint before approval.
- *Analog screen exfiltration:* Cryptography prevents digital cache leakage, but cannot prevent an authorized viewer from photographing exposed credentials on screen.

// ==================================================
#heading(numbering: none)[AI Usage Disclosure]
AI assistance was utilized for cryptographic threat modeling, drafting synthetic Indonesian fixtures, structuring test harnesses, and refining academic typography. Claude Code (Anthropic) was used to review and merge team branches, compare realistic Indonesian banking scenarios before settling on a student-organisation account, draft the implementation plan and task split, check the merged code against that plan (@fig:ai-screenshot), fix the three defects it found (private key kept in `localStorage`, draft cases blocked from sharing, MySQL key rotation), and run the sharing flow end to end in a browser; every change was reviewed and tested by the team. Conversations: #link("https://chatgpt.com/share/6ae0c90d-b31c-83ec-8656-8472146a7e7e")[ChatGPT] and #link("https://app.notion.com/p/tugas-3-428c81a95b638025ba0cdca89449e9c0")[Claude Code transcript].

#if has-ai-screenshot [
  #figure(
    image("ai_conversation_screenshot.png", width: 90%),
    caption: [Excerpt from the Claude Code session: checking the merged sharing code against the Assignment 2 plan. The private key found in `localStorage` was moved to a user-held `.pem` file.],
  ) <fig:ai-screenshot>
] else [
  #align(center)[
    #block(
      width: 95%,
      height: 1.8cm,
      stroke: 0.5pt + muted,
      radius: 2pt,
      inset: 5pt,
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
  above: 13pt,
  below: 4.8pt,
  text(size: 10pt, weight: "bold", fill: ink)[References],
)
#block[
  #set text(size: 7pt)
  #set par(leading: 0.43em, spacing: 0.64em)
  [1] Republic of Indonesia, #link("https://jdih.komdigi.go.id/produk_hukum/view/id/832/")[Law No. 27/2022 on Personal Data Protection (UU PDP)], Art. 4.

  [2] OJK, #link("https://ojk.go.id/id/regulasi/Pages/Layanan-Digital-oleh-Bank-Umum.aspx")[POJK No. 21/2023 on Digital Services by Commercial Banks].

  [3] M. Dworkin, #link("https://csrc.nist.gov/pubs/sp/800/38/d/final")[NIST SP 800-38D: Recommendation for Block Cipher Modes of Operation — GCM and GMAC], 2007.

  [4] OWASP, #link("https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html")[Cryptographic Storage Cheat Sheet].

  [5] K. Moriarty et al., #link("https://www.rfc-editor.org/rfc/rfc8017")[IETF RFC 8017: PKCS \#1: RSA Cryptography Specifications Version 2.2], 2016.
]

/*
= Team Contributions
*/
