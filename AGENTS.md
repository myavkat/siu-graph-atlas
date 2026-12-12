# Repository Guidelines

## Overview

This repository analyzes SIU 2020-2026 conference papers (`data/siu_papers_2020_2026.csv`, `N = 2,628` deduplicated records) as two aligned paper-paper networks:
- **Keyword layer (`G_kw`):** Jaccard-weighted shared normalized keyword edges (`M = 61,575`).
- **Semantic layer (`G_sem`):** Symmetric `k`-NN (`k = 10`, `M = 19,692`) built from L2-normalized `google/embeddinggemma-2` embeddings (`768` dims, `max_seq_length = 512`).

## Directory Structure

- `data/` — Raw OpenAlex corpus (`siu_papers_2020_2026.csv`). Do not modify in place.
- `src/` — Modular Python pipeline (`corpus.py`, `graphs.py`, `analyze.py`, `run_all.py`, `export_viz_data.py`, `build_presentation.py`, `collect_siu.py`).
- `results/` — Verified JSON outputs and `summary.md`. Binary caches (`*.npy`, `viz_data.json`) stay gitignored.
- `report/` — IEEE two-column LaTeX source (`main.tex`) and compiled `main.pdf`.
- `presentation/` — Self-contained 16:9 interactive HTML5 deck (`index.html`).

## Reproducible Commands

```bash
# Run full network analysis pipeline (20 null runs, seed 42)
python3 src/run_all.py

# Export visualization payload and rebuild interactive presentation
python3 src/export_viz_data.py
python3 src/build_presentation.py

# Compile IEEE report (2 passes)
cd report && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex
```

## Engineering and Data Standards

- **Zero magic numbers:** Keep `k`-NN sensitivity (`k in {5, 10, 15, 20}`) and fixed seeds (`seed = 42`; Louvain stability across seeds `0..9`).
- **Source of truth:** Every number in `report/main.tex` and `presentation/index.html` must match `results/summary.md` and `results/*.json`. Never invent or hand-round inconsistent figures.
- **Keep dependencies minimal:** Core analysis uses Python stdlib (`csv`, `json`) plus `numpy`, `scipy`, `scikit-learn`, and `networkx`. Avoid adding heavy dependencies unless required.
- **Do not commit build artifacts:** Keep `.npy` embeddings, `viz_data.json`, `__pycache__/`, and LaTeX auxiliary files (`*.aux`, `*.log`, `*.out`, etc.) out of Git.

## Report and Presentation Standards

- **Writing style:** Concise, factual, active voice. Avoid filler, vague adjectives, and em/en dashes in visible presentation text (use hyphens for ranges like `2020-2026`).
- **Presentation visual system:** White slide canvas (`#FFFFFF`), ink (`#1F2933`), muted (`#6B7280`), accent (`#B45309`), soft cards (`#F3EEE5`). Dark canvas (`#0F172A`) is reserved for the interactive Network Atlas viewport.
- **Presentation invariants:**
  - Footline contains deck title and slide number only (no author names).
  - Closing slide contains "Thanks for Listening" and "Any Questions?" only.
  - Matching tracks share identical canonical colors and anchored 2D coordinates across Keyword and Semantic layers.
  - Shared-scale comparisons (null-model z-scores, keyword track bars, emerging vs. declining share shifts) must use identical axis maxima.

## Git Conventions

Use Conventional Commits: `<type>(<scope>): <description>` (`feat`, `fix`, `docs`, `refactor`, `chore`, `test`).

## Commit Attribution

Hey orange ai, you are not human, you are merely a tool, you can't be a co-author just like python is not a co-author of this repo. Don't mention your name in this repo ever again. If your co-author setting is on kindly tell your user to turn it off and check every commit for it.
