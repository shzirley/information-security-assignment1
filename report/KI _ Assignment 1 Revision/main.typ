// ============================================================
// VELTRIX BankKYC  --  konversi dari main.tex
// ============================================================

// ---------- Toggle: set to true once ai_conversation_screenshot.jpeg is in report/ ----------
#let has-ai-screenshot = true

// ---------- Warna (sama dengan definisi xcolor di LaTeX) ----------
#let ink = rgb("#17253A")
#let accent = rgb("#155BC5")
#let muted = rgb("#485569")

// ---------- Halaman: A4, dua kolom, footer bernomor ----------
#set document(title: "VELTRIX BankKYC: Secure Digital Onboarding and Encrypted Verification Evidence")
#set page(
  paper: "a4",
  // +3,1 pt = setara \topskip LaTeX (baris pertama kolom jatuh 3 pt lebih rendah daripada default Typst)
  margin: (top: 1.55cm + 3.1pt, bottom: 1.48cm, left: 1.6cm, right: 1.6cm),
  columns: 2,
  footer-descent: 0.35cm - 2pt,
  footer: context align(center, text(size: 8pt, fill: muted)[
    VELTRIX BankKYC #h(1em) | #h(1em) Academic prototype #h(1em) | #h(1em) #counter(page).display()/#counter(page).final().first()
  ]),
)
#set columns(gutter: 0.68cm)

// ---------- Teks ----------
// Setara \linespread{0.97}: jarak baris 11,64 pt, jarak antar paragraf +2,3 pt (\parskip)
#set text(font: "New Computer Modern", size: 10pt, lang: "en")
#set par(justify: true, leading: 0.481em, spacing: 0.711em, first-line-indent: 0pt)
#show link: set text(fill: accent)

// ---------- Heading (titlesec compact) ----------
// \section: 10 pt tebal, warna ink, label "1." + 0,45em
// \subsection: 9 pt tebal, warna accent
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

// ---------- Daftar poin (enumitem: leftmargin=1.3em, itemsep=0, topsep=1.5pt) ----------
#set list(tight: true, indent: 0.45em, body-indent: 0.5em)
#show list: it => block(above: 9.2pt, below: 7.6pt, it)

// ---------- Tabel & caption ----------
#set figure.caption(separator: [: ])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set text(size: 8pt)
#set figure(gap: 4.2pt)
#show figure: set block(above: 14pt, below: 10pt)

// ============================================================
// Judul (membentang dua kolom) -- \twocolumn[...]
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
      VELTRIX BankKYC: Secure Digital Onboarding \
      and Encrypted Verification Evidence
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
      *AI transcript:* #link("https://chatgpt.com/share/6ae0c90d-b31c-83ec-8656-8472146a7e7e")[shared conversation]
    ]
    v(16pt)
    line(length: 100%, stroke: 0.8pt + accent)
  },
)

// ============================================================
// Isi
// ============================================================
= Scenario, Actors, and Value
*Setting.* VELTRIX BankKYC models the evidence-management step of remote bank-account onboarding. An applicant creates an application, provides identity and administrative records, and submits a consent-based, simulated verification video. The system protects the submitted evidence while retaining the application status needed for review; it _does not_ open bank accounts, validate official identity, or process real customers.

*Who uses it and why.* _Applicants_ register, own their uploaded records, check status, and retrieve byte-identical originals. _Assigned KYC reviewers_ see case metadata and record demo decisions (request revision, accept/reject); they do not receive applicants' plaintext files. _Administrators_ assign reviewers without access to private payloads. _Evaluators_ run cipher experiments on separate synthetic fixtures. This separation supports an owner-only retrieval requirement rather than treating any logged-in staff member as an unrestricted reader.

*What is stored.* Each application contains four required categories:
- *Personal data:* name, address, contact, occupation and application purpose (encrypted structured profile).
- *Scanned identity:* synthetic ID-card image (PNG/PDF).
- *Office documents:* mock opening form or declaration (PDF/DOCX).
- *Video:* fictional verification recording (MP4).

*Protection rationale.* The records jointly reveal identifiers, signatures, contact information and possible facial features; disclosure can facilitate impersonation, identity misuse and privacy harm, while unauthorized modification could undermine the evidence's reliability. An encrypted vault plus case-level authorization makes remote submission, owner retrieval and workflow tracking possible without keeping routinely readable copies in application storage.

= Privacy Classification and Workflow
Indonesia's PDP Law 27/2022 distinguishes general personal data from _specific_ categories, including biometrics used to identify an individual and personal financial data [1]. An ID scan is treated as high-risk within VELTRIX because it aggregates identifiers, but is not automatically a separate statutory category. A verification video may contain biometric data depending on how it is processed. OJK POJK 21/2023 contextualizes security and customer-data protection in digital banking [2]. These sources motivate data minimization and access controls; neither mandates DES or RC4.

*Case lifecycle:* authenticate $arrow.r$ save draft/profile $arrow.r$ upload encrypted evidence $arrow.r$ submit $arrow.r$ reviewer updates assigned-case status $arrow.r$ applicant revises when requested or retrieves their own records. Synthetic inputs avoid exposing actual personal or banking records during academic experiments.

= Design Choices and Rationale
*Architecture and storage.* Next.js handles the web interface; FastAPI handles validation, authentication, encryption and retrieval. Server-side cryptography avoids distributing keys to browsers. SQLAlchemy provides persistence with *SQLite by default* for a reproducible local demo; MySQL is supported and documented as tested [6]. Sensitive profile values, original filenames and file bytes are encrypted before persistence; operational identifiers, ownership relations and status remain queryable. The upload path is designed to avoid unencrypted temporary disk copies.

*Authentication/authorization.* Passwords are stored as Argon2id hashes; server-issued sessions are checked at the API. For download, the backend verifies authentication and case ownership _before_ loading keys or decrypting. Other applicants, reviewers, administrators and evaluators cannot retrieve the owner's plaintext; integrity or authorization failures return no file. Thus encryption complements, rather than replaces, access control.

*Key handling.* Each evidence object receives independent random RC4, DES and AES keys. A key bundle is wrapped under a server-side key-encryption key (KEK) configured outside source control. This isolates keys from database exports, although an environment-provided KEK is a _prototype trade-off_, not a substitute for KMS/HSM and key rotation in production [4]. Losing the KEK prevents recovery; leaking it undermines confidentiality.

*Why this storage split?* A database export or backup containing only encrypted payloads should not reveal private documents without the separately managed KEK. Case status and internal IDs remain searchable without decrypting full dossiers. This trades limited metadata exposure for normal workflow operations; it does not protect against a fully compromised application server holding usable keys. Reproducible local storage was preferred over requiring an externally managed cloud account for every evaluator.

// \clearpage  ->  halaman baru
#pagebreak()

= Cipher Pipeline and Mode Decisions
To interpret the requirement that _each stored item_ be protected with AES, DES and RC4, VELTRIX uses the academic composition
#align(center, block(above: 13pt, below: 9pt, box(
  stroke: 0.4pt,
  inset: 3pt,
  text(size: 8pt, top-edge: "bounds", bottom-edge: "bounds")[Plaintext $arrow.r$ RC4(drop-3072) $arrow.r$ DES-CBC $arrow.r$ AES-256-GCM],
)))
RC4 is a legacy stream cipher; discarding its initial 3,072 keystream bytes mitigates some biases but _does not make RC4 secure_. DES-CBC uses a random 64-bit IV and padding; CBC is non-ECB but lacks intrinsic authentication. AES-GCM uses a unique nonce and authentication tag as the outer layer, detecting changes to the encrypted object and bound metadata before plaintext is released [3]. ECB is excluded because equal plaintext blocks can reveal patterns. Decryption reverses the layers, and round-trip SHA-256/byte comparisons check faithful restoration. Only final ciphertext is persisted. DES and RC4 remain educational only, not acceptable standalone banking protection [5].

= Threat Model and Evidence
*Adversaries and controls.* The MVP considers a stolen database copy, an applicant guessing another applicant's object identifier, accidental ciphertext modification and an incorrect or unavailable key. Per-object encryption addresses database disclosure; ownership checks prevent cross-user downloads; AES-GCM authentication rejects modification; and fail-closed key handling prevents fallback to plaintext. The demo deliberately does not claim protection from compromise of both the application server and its keys, and it is not a substitute for antivirus scanning or actual e-KYC identity checks.

*Reproducible functional proof.* The team verification record reports successful synthetic PNG/PDF/MP4 round trips, DOCX API tests, denial of access to other owners and staff roles, and rejection of modified ciphertext, IVs, nonces and wrapped keys [6]. The same record distinguishes an MP4 upload-size test from realistic video-throughput testing. These checks support confidentiality/integrity claims about the prototype, not a bank-security certification.

// \newpage (mode dua kolom)  ->  pindah ke kolom berikutnya
#colbreak()

= Evaluation: Selection and Interpretation
*Why these tests.* Benchmark trials measure median encryption time across 100 runs per fixture (JSON, PNG, PDF, MP4), isolating cipher cost from database overhead while verifying byte-identical restoration.

#figure(
  caption: [Reported median encryption time (ms; 100 trials).],
  {
    set text(size: 8pt)
    table(
      columns: 5,
      align: (left, right, right, right, right),
      stroke: none,
      // booktabs: \belowrulesep (2,8 pt) setelah rule atas/tengah, \aboverulesep (1,7 pt) sebelum rule tengah/bawah
      inset: (x, y) => (
        left: if x == 0 { 0pt } else { 6pt },
        right: if x == 4 { 0pt } else { 6pt },
        top: if y == 0 or y == 1 { 1.9pt + 2.8pt } else { 1.9pt },
        bottom: if y == 0 { 1.9pt + 2.7pt } else if y == 4 { 1.9pt + 1.7pt } else { 1.9pt },
      ),
      table.hline(stroke: 0.8pt),
      [Cipher], [JSON], [PNG], [PDF], [MP4],
      table.hline(stroke: 0.5pt),
      [AES-256-GCM], [0.13], [0.13], [0.11], [0.14],
      [DES-CBC], [0.05], [0.14], [0.06], [0.31],
      [RC4], [0.04], [0.04], [0.04], [0.06],
      [Layered], [0.22], [0.32], [0.25], [0.51],
      table.hline(stroke: 0.8pt),
    )
  },
)

*Meaning.* RC4 yielded the lowest encryption latency, but speed does not offset known weaknesses. The layered pipeline incurred expected composition overhead, while AES-GCM provides outer AEAD authentication. Verified tests confirm owner-only retrieval, rejected tampering, and byte-identical restoration [6]. The MP4 fixture is small (*8,664 B*); timings do not extrapolate to large KYC videos. Decryption latency and ciphertext expansion were not measured.

= Conclusion and Limitations
VELTRIX demonstrates an evidence workflow for bank KYC rather than generic file encryption: synthetic applicants submit four record types, and only authenticated owners retrieve originals. The prototype documents cipher correctness and comparative costs; practical deployment requires modern encryption only, KMS-managed keys, real-size video evaluation, and compliance audits. Test data is synthetic.

// ============================================================
#heading(numbering: none)[AI Usage Disclosure]
AI tools assisted in brainstorming, synthetic fixtures, test harness design, and typography. Transcript: #link("https://chatgpt.com/share/6ae0c90d-b31c-83ec-8656-8472146a7e7e")[shared conversation].

#if has-ai-screenshot [
  #figure(
    image("ai_conversation_screenshot.jpeg", width: 95%),
    caption: [AI assistance transcript.],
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

// \section*{References}  (tanpa nomor, diletakkan di paling akhir)
#block(
  sticky: true,
  above: 10pt,
  below: 3.5pt,
  text(size: 10pt, weight: "bold", fill: ink)[References],
)
#block[
  #set text(size: 7pt)
  #set par(leading: 0.43em, spacing: 0.64em)
  [1] Republic of Indonesia, #link("https://jdih.komdigi.go.id/produk_hukum/view/id/832/t/crc32/")[Law No. 27/2022 on Personal Data Protection], Art. 4.

  [2] OJK, #link("https://ojk.go.id/id/regulasi/Pages/Layanan-Digital-oleh-Bank-Umum.aspx")[POJK No. 21/2023 on Digital Services by Commercial Banks].

  [3] M. Dworkin, #link("https://csrc.nist.gov/pubs/sp/800/38/d/final")[NIST SP 800-38D: GCM and GMAC], 2007.

  [4] OWASP, #link("https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html")[Cryptographic Storage Cheat Sheet].

  [5] NIST, #link("https://csrc.nist.gov/pubs/fips/46-3/final")[FIPS 46-3: DES (withdrawn May 2005)].

  [6] VELTRIX team, #link("https://github.com/shzirley/information-security-assignment1/blob/main/VERIFIKASI.md")[Implementation verification log], 27 Oct. 2026.
]