# Policies — Source-of-Record Manifest

This folder contains the manifest for the source policy documents used as
input to the governance-agent pipeline. The large source PDFs are **not
committed** to this repository — they are publicly available from their
respective issuing authorities and must be downloaded separately before the
preprocessor can be run end-to-end.

The two China-source plain-text files (`cac_*.ocr.txt`) **are** committed,
because they are released by China Law Translate under their own attribution
terms and they are small (~20 KB each).

---

## Expected layout

After downloading the source PDFs into the locations listed below, the folder
should look like this:

```
policies/
├── README.md                                       (this file)
├── core/
│   ├── EU AI Act.pdf                               (download)
│   ├── nist.ai.100-1.pdf                           (download)
│   ├── Responsible-AI-22022021.pdf                 (download)
│   ├── Part2-Responsible-AI-12082021.pdf           (download)
│   ├── cac_algorithmic_recommendations.ocr.txt     (committed)
│   └── cac_deep_synthesis.ocr.txt                  (committed)
├── domain_healthcare/
│   ├── WHO_Global-Patient-Safety-Action-Plan-2021-2030.pdf
│   ├── WHO_IER_PSP_2008.03_eng.pdf
│   ├── Patient Safety Assessment.pdf
│   ├── Patient safety Toolkit.pdf
│   ├── Regional strategy for Patient.pdf
│   ├── Session-1-Global Patient Safety Action Plan 2021-2030.pdf
│   ├── GUIDE FOR DEVELOPING NATIONAL Patient Safety policy and Strategic plan.pdf
│   └── Safer hospitals for safer patient care.pdf
└── domain_education/
    ├── NEP 2020.pdf
    └── Progress_of_NEP.pdf
```

---

## Core frameworks (parsed into the unified schema)

### 1. European Union AI Act

| Field | Value |
|---|---|
| **Title** | Regulation (EU) 2024/1689 of the European Parliament and of the Council laying down harmonised rules on artificial intelligence (Artificial Intelligence Act) |
| **Publisher** | European Parliament and Council of the European Union |
| **Date** | Adopted 13 June 2024; published in the Official Journal L series 12 July 2024 |
| **File** | `core/EU AI Act.pdf` |
| **Pages** | 144 |
| **Source URL** | https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689 |
| **Citation** | European Commission. *Regulation (EU) 2024/1689 of the European Parliament and of the Council laying down harmonised rules on artificial intelligence (Artificial Intelligence Act)*. Brussels: European Union, 2024. |

### 2. NIST AI Risk Management Framework 1.0

| Field | Value |
|---|---|
| **Title** | Artificial Intelligence Risk Management Framework (AI RMF 1.0) |
| **Publisher** | National Institute of Standards and Technology, United States Department of Commerce |
| **Date** | January 2023 |
| **Publication code** | NIST AI 100-1 |
| **File** | `core/nist.ai.100-1.pdf` |
| **Pages** | 48 |
| **Source URL** | https://doi.org/10.6028/NIST.AI.100-1 |
| **Citation** | National Institute of Standards and Technology. *AI Risk Management Framework (AI RMF 1.0)*. Gaithersburg, MD: U.S. Department of Commerce, 2023. |

### 3. India — NITI Aayog Responsible AI (Parts 1 and 2)

#### Part 1 — Principles for Responsible AI

| Field | Value |
|---|---|
| **Title** | Responsible AI #AIFORALL — Approach Document for India, Part 1: Principles for Responsible AI |
| **Publisher** | NITI Aayog, Government of India |
| **Date** | February 2021 |
| **File** | `core/Responsible-AI-22022021.pdf` |
| **Pages** | 64 |
| **Source URL** | https://www.niti.gov.in/sites/default/files/2021-02/Responsible-AI-22022021.pdf |
| **Citation** | NITI Aayog. *Responsible AI for All: Approach Document for India, Part 1 — Principles for Responsible AI*. New Delhi: Government of India, 2021. |

#### Part 2 — Operationalizing Principles for Responsible AI

| Field | Value |
|---|---|
| **Title** | Responsible AI #AIForAll — Approach Document for India, Part 2: Operationalizing Principles for Responsible AI |
| **Publisher** | NITI Aayog, Government of India |
| **Date** | August 2021 |
| **File** | `core/Part2-Responsible-AI-12082021.pdf` |
| **Pages** | 53 |
| **Source URL** | https://www.niti.gov.in/sites/default/files/2021-08/Part2-Responsible-AI-12082021.pdf |
| **Citation** | NITI Aayog. *Responsible AI for All: Approach Document for India, Part 2 — Operationalizing Principles for Responsible AI*. New Delhi: Government of India, 2021. |

### 4. China — Cyberspace Administration Provisions

#### Algorithmic Recommendation Provisions (Order No. 9)

| Field | Value |
|---|---|
| **Title** | Provisions on the Management of Algorithmic Recommendations in Internet Information Services |
| **Publisher** | Cyberspace Administration of China, in conjunction with the Ministry of Industry and Information Technology, Ministry of Public Security, and State Administration for Market Regulation |
| **Promulgated** | 31 December 2021 |
| **Effective** | 1 March 2022 |
| **Order number** | No. 9 |
| **File** | `core/cac_algorithmic_recommendations.ocr.txt` (English translation, committed) |
| **English translation source** | China Law Translate, 4 January 2022 |
| **Translation URL** | https://www.chinalawtranslate.com/en/algorithms/ |
| **Articles** | 35 across six chapters |
| **Citation** | Cyberspace Administration of China. *Provisions on the Management of Algorithmic Recommendations of Internet Information Services*. Beijing: CAC, 2022. English translation by China Law Translate, 4 January 2022. |

#### Deep Synthesis Provisions (Order No. 12)

| Field | Value |
|---|---|
| **Title** | Provisions on the Administration of Deep Synthesis Internet Information Services |
| **Publisher** | Cyberspace Administration of China, in conjunction with the Ministry of Industry and Information Technology and Ministry of Public Security |
| **Promulgated** | 25 November 2022 |
| **Effective** | 10 January 2023 |
| **Order number** | No. 12 |
| **File** | `core/cac_deep_synthesis.ocr.txt` (English translation, committed) |
| **English translation source** | China Law Translate, 11 December 2022 |
| **Translation URL** | https://www.chinalawtranslate.com/en/deep-synthesis/ |
| **Articles** | 25 across five chapters |
| **Citation** | Cyberspace Administration of China. *Provisions on the Administration of Deep Synthesis of Internet Information Services*. Beijing: CAC, 2023. English translation by China Law Translate, 11 December 2022. |

---

## Domain-context documents (not parsed by the agent)

The two `domain_*` folders contain supporting documents that inform the
synthesis-case generators for the MVP simulations (Chapter 7 of the thesis).
They are domain-context references, not framework text, and are not fed to
the schema parser.

### `domain_healthcare/`

| File | Source |
|---|---|
| `WHO_Global-Patient-Safety-Action-Plan-2021-2030.pdf` | World Health Organization, 2021 |
| `WHO_IER_PSP_2008.03_eng.pdf` | World Health Organization, 2008 |
| `Patient Safety Assessment.pdf` | World Health Organization |
| `Patient safety Toolkit.pdf` | World Health Organization |
| `Regional strategy for Patient.pdf` | World Health Organization, SEARO |
| `Session-1-Global Patient Safety Action Plan 2021-2030.pdf` | World Health Organization |
| `GUIDE FOR DEVELOPING NATIONAL Patient Safety policy and Strategic plan.pdf` | World Health Organization |
| `Safer hospitals for safer patient care.pdf` | World Health Organization |

### `domain_education/`

| File | Source |
|---|---|
| `NEP 2020.pdf` | Ministry of Education, Government of India — National Education Policy 2020 |
| `Progress_of_NEP.pdf` | Ministry of Education, Government of India |

---

## Verifying downloads

After downloading the core PDFs, you may compute SHA-256 checksums to confirm
file integrity:

```powershell
Get-FileHash -Algorithm SHA256 core\*.pdf
```

A reference checksum file can be generated and committed for reproducibility:

```powershell
Get-FileHash -Algorithm SHA256 core\*.pdf | Format-List > core\checksums.sha256
```

---

## A note on redistribution

The four core governance frameworks are published as public-record documents
by their respective issuing authorities. This repository does not redistribute
the PDFs themselves; it only documents where to obtain them, lists their
version metadata, and (in the case of the China Law Translate text) ships
material that is explicitly released for academic and non-commercial use under
that publisher's attribution terms.

The domain-context documents in `domain_healthcare/` and `domain_education/`
are similarly publicly available from the World Health Organization and the
Government of India and should be downloaded directly from those sources.
