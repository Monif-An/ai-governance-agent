# AI Governance Agent — Policy Preprocessor

Phase 1 of the AI Governance Agent thesis project: convert four global AI
governance frameworks into a single `clauses.jsonl` ready for schema mapping
in Phase 2.

This repository corresponds to milestone **M2a — Step 3** ("Pre-process each
document: strip headers/footers, OCR if needed, segment into articles/sections,
and store each as a numbered clause with source anchor for traceability") in
the project implementation plan.

---

## Quick start (Windows / VS Code)

Open this folder in VS Code (`File → Open Folder…`) and then in the VS Code
terminal (`` Ctrl+` ``):

```powershell
# 1. Create a virtual environment (one-time)
python -m venv .venv

# 2. Activate it (every new terminal)
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies (one-time)
pip install -r requirements.txt

# 4. Run the preprocessor
python -m src.preprocess

# 5. Check the output
Get-Content corpus\clauses\clauses.jsonl | Measure-Object -Line
Get-Content corpus\clauses\clauses.jsonl -TotalCount 5
```

If PowerShell complains about activation scripts, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`.

---

## Project layout

```
governance-agent/
├── src/
│   ├── clean.py        # framework-specific header/footer cleaners
│   ├── segment.py      # framework-specific article-regex patterns
│   └── preprocess.py   # end-to-end driver: source files -> clauses.jsonl
├── notebooks/
│   └── 01_explore_corpus.ipynb   # interactive exploration of each framework
├── tests/
│   └── test_segment.py
├── corpus/
│   ├── processed/      # cleaned plain-text per framework (gitignored)
│   └── clauses/        # clauses.jsonl output
├── .vscode/            # interpreter + debug config
├── requirements.txt
├── Project.md          # project context and coding conventions
└── README.md
```

---

## Inputs

By default the preprocessor reads from `..\Policies Docuement\Core\`:

| Filename                                                     | Framework      | Type           |
|--------------------------------------------------------------|----------------|----------------|
| `EU AI Act.pdf`                                              | EU_AI_ACT      | text PDF       |
| `nist.ai.100-1.pdf`                                          | NIST_AI_RMF    | text PDF       |
| `Responsible-AI-22022021.pdf`                                | NITI_PART1     | text PDF       |
| `Part2-Responsible-AI-12082021.pdf`                          | NITI_PART2     | text PDF       |
| `cac_algorithmic_recommendations.ocr.txt`                    | CAC_ALGO       | plain text     |
| `cac_deep_synthesis.ocr.txt`                                 | CAC_DEEP       | plain text     |

Override the input directory with `--raw <path>`.

---

## Output

`corpus/clauses/clauses.jsonl` — one clause per line:

```json
{"clause_id": "EU-14(1)-0001", "framework": "EU_AI_ACT", "source_anchor": "EU-Art14(1)", "raw_text": "High-risk AI systems shall be designed and developed...", "manual_review_required": false}
```

Expected size: 240–320 clauses across the six sources.

Also written:

- `corpus/processed/<framework>.txt` — the cleaned plain text for each source
  (useful for inspection and for the exploration notebook).

---

## Run the tests

```powershell
pytest
```

The tests cover the article-segmentation regex for each framework and the
paragraph-splitter for EU AI Act multi-paragraph articles.

---

## Exploration vs. pipeline

Use `notebooks/01_explore_corpus.ipynb` to interactively inspect the cleaned
text, prototype regex changes, and visualise clause-length distributions.
Use `src/preprocess.py` for the reproducible, committed pipeline. Both go
under source control. The notebook records *why* you chose your patterns;
the script ensures the output is deterministic.
