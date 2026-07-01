# Local Instructions

## Purpose

This folder owns the Assignment 2 cross-grower EDA subskill: field boundary analysis, CDL cropland analysis, and weather analysis for Nebraska, Iowa, and Illinois growers.

## Safe edit scope

Edits should stay in this folder and its children. Do not change parent `SKILL.md`, sibling EDA workflows, or root policy from a subskill task unless explicitly requested.

## Read nearby docs first

Read `GUIDE.md` first. For routing context read `../INDEX.md` and `../../SKILL.md`.

## Local conventions

- All data loading goes through `src/loader.py` which paths through `lib.paths` (runtime venv).
- Outputs land under `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/assignment-2/`.
- Each category module (`boundaries.py`, `cdl.py`, `weather.py`) has its own `plot_*` and `compare_*` functions that write files and return nothing.
- `run.py` is the single entrypoint — it calls loader, then each category module.

## Local validation

Run from the runtime directory:
```bash
export DATA_PIPELINE_DATA_ROOT=~/my-farm-advisor-runtime
cd ~/my-farm-advisor-runtime/data-pipeline
python /path/to/skill/src/run.py
```

Check `eda/assignment-2/` for PNG and CSV outputs.

## Local-delta-only reminder

This nested AGENTS.md only records instructions that differ from the parent or root files. Do not duplicate root-wide asset, vendor, or validation policy here except this pointer to `../../../AGENTS.md`.
