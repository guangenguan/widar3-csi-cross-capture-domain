# Widar3.0 raw CSI cross-capture-domain audit (ETRI Journal double-anonymous package)

Reproducibility package for a raw Intel 5300 CSI gesture-recognition **protocol audit**. The manuscript frames the finding as a **cross-capture-domain generalization gap**. It does **not** claim that room effects are causally isolated from date and participant effects.

Target venue: **ETRI Journal** (Wiley). The manuscript source in `paper/` is prepared for **double-anonymous** peer review: author identity is omitted from the main text. A separate title page is **not** included in this public package.

## What is included

- `widar3_baseline.py`, `expanded_experiments.py`: baseline and expanded experiment entry points
- `src/`: Intel 5300 CSI parsing / support code
- `date_environment_map.csv`: date-to-room mapping transcribed from the official dataset README
- `data/`: official dataset README excerpt and a sanitized data manifest (raw CSI archives are **not** bundled)
- `results/` and `results/expanded/`: aggregate and seed-wise result CSVs, balanced-sampling manifests, confusion matrices, per-class tables, counts
- `logs/`: training logs supporting the reported measurements
- `paper/main.tex`: anonymized ETRI / Wiley NJD LaTeX source (`\documentclass[AMS,STIX2COL]{WileyNJD-v2}`)
- `paper/WileyNJD-v2.cls`: Wiley NJD class file used for two-column layout
- `paper/figs/`: protocol-comparison and within-room leave-one-user figures
- `paper/main.pdf`: compiled anonymized manuscript PDF (regenerate after edits)

## Claim scope

- **In scope:** instance-grouped random vs leave-one-environment evaluation gap on a fixed raw-CSI amplitude CNN; class-balanced control; environment probe; within-room leave-one-user descriptives.
- **Out of scope / not claimed:** pure room-only causal shortcut proof. Room, date, and participant composition are nested in the compatible-label Widar3.0 subset used here.

## Main measured result (do not alter)

Across three seeds, grouped-random accuracy is **0.7206** (macro-F1 **0.7118**). Leave-one-environment accuracy is **0.5991** (classroom), **0.6693** (hall), and **0.6534** (office). Class-balanced controls preserve a random-vs-held-out-environment gap (**7.88--11.84** percentage points). Environment probe mean accuracy is **0.9999**.

Dataset subset: **67,496** nonempty receiver files / **11,250** instances (classroom 6750, hall 1500, office 3000).

## Compile the anonymized manuscript

From `paper/` (Tectonic or a TeX Live install that provides the STIX fonts / `stix` package):

```bash
cd paper
tectonic main.tex
```

## Reproduce experiments

Python dependencies: `numpy`, `scipy`, `scikit-learn`, `torch`, and `csiread`.

Download the official Widar3.0 CSI archives using the project / IEEE DataPort download page (see `data/data_manifest.md` and DOI below). Unpack them to a local `data/CSI/` tree. Archives are large and are intentionally not bundled here. Access credentials are **not** stored in this repository; use the official download page.

```bash
pip install numpy scipy scikit-learn torch csiread
export CSI_PARSER_MODULE=intel5300_csiread_parser
export PYTHONPATH="$PWD/src:$PYTHONPATH"
python expanded_experiments.py --help
```

Use the exact flags recorded at the top of `logs/expanded_all.log` and in `results/expanded/RESULTS_REPORT.md` for reproduction. Runtime depends on CPU/GPU and parser/cache setup. The original full CSI collection is about 70 GB; check the official terms before redistribution.

## Data citation

Dataset: Widar3.0, IEEE DataPort DOI [`10.21227/7znf-qp86`](https://doi.org/10.21227/7znf-qp86). See the included official README and sanitized manifest for archive sources, date/environment mapping, and gesture labels. Cite the Widar3.0 dataset and original work as listed in `paper/main.tex`.

## Anonymity note

This public tree is scrubbed for double-anonymous review. Do not add author names, affiliations, researcher identifiers, correspondence email, or account identifiers to files that will remain public during review.
