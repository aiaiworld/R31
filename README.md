# FenceRead / R31

Code and data for **FenceRead: Freshness-Qualified Coalescing for Shared Agent
Tools**, snapshot `CCGrid_20261209_1410`.

## Five-file repository

Upload `README.md`, `requirements.txt`, `reproduce.py`, `source.zip`, `data.zip`
together to the repository root. The inner ZIPs contain ordinary Python source
and input/reference data. Leave them compressed for upload. The launcher checks
SHA-256 and extracts them into a fresh `runs/` workspace. Use
`python reproduce.py unpack` to inspect all source without running experiments.
Paper/PDF files, old reviews and duplicate documentation are excluded.

## Setup and commands

Python 3.13, NumPy 2.2.4, CPU only. In PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reproduce.py verify
.\.venv\Scripts\python.exe reproduce.py check
.\.venv\Scripts\python.exe reproduce.py replay
.\.venv\Scripts\python.exe reproduce.py tables
```

On Linux/macOS use `python3.13 -m venv .venv` and `.venv/bin/python`.
Do not use `-O`. No GPU, external API, administrator access or 5G lab is needed.
HTTP smoke tests use only ephemeral loopback ports; a local firewall may require
permission. No external service is contacted by the standard checks.

- `check`: eight packaging tests and 13 scientific tests, plus enforced receipt
  audit of 8,640 HTTP, 8,640 repeated HTTP and 288 model-intent replay decisions.
- `replay`: re-execute 1,555,200 main and 388,800 sensitivity decisions, compare
  saved stream statistics, and run four HTTP smoke tests (128 requests).
- `tables`: regenerate five tables and three plots from saved measurements and
  compare numeric fragments. This does not rerun wall-time/model experiments.

Read `run_report.json` and logs in the printed workspace; the inner workflow
uses another isolated copy under its own `runs/`. Original payloads are not
modified. Allow several minutes and disk space for working copies.

## Data and experiment map

`data.zip` retains public-derived vectors, per-stream/aggregate statistics,
sensitivity inputs, all HTTP receipt logs, model intents and recorded responses.
The large historical main `decisions.jsonl.gz` log is excluded. Replay is a
fresh deterministic execution, not a receipt-by-receipt audit of that omitted
historical log. The old audit script skips absent files; use the wrapper to
enforce the stated coverage. The unsafe comparator and negative results remain.

After `unpack`, enter the printed workspace to generate new full logs:

```text
python -B tests/run_study.py --seeds 20 --out rerun_main
python -B tests/http_runtime.py --seeds 5 --out rerun_http
python -B tests/http_runtime.py --seeds 5 --out rerun_http_repeat
python -B tests/http_runtime.py --seeds 1 --intents results/model/intents.json --out rerun_llm_http
```

Output directories are beneath `results/`. Always choose new names: original
runners may overwrite existing outputs. `tests/sensitivity.py` writes a fixed
`results/sensitivity` directory; use a separate working copy. For analysis of
fresh data, deliberately substitute the corresponding named result directories
in that copy before calling `audit_results.py` and `make_tables.py`.

Main: seeds 0..19, nine policies, 360 streams of 480 requests; nine synthetic
regimes and three public-derived regimes per OB/SS/TT system. Sensitivity: ten
seeds, service durations 5/20/80 and estimate ratios 0.25/1/4. HTTP: five seeds,
six regimes, nine policies, 32 requests. There are no reported BFCL results.

RCAEval v2: https://zenodo.org/records/14590730. Included vectors select twenty
repetition-1 CSV members per system, normalize CPU by the first-60-row median
(denominator >=0.1), clip to [0.05,10], average channels and retain rows 60:120.
`sources/public_manifest.json` records member hashes and channels. These vectors
drive constructed wave spacing, not native agent traffic or subscriber data.
To rebuild vectors, obtain originals in `data/` and run `tests/prepare_public.py`
with `--ob data/RE1-OB.zip --ss data/RE1-SS.zip --tt data/RE1-TT.zip`. Archive MD5:

```text
RE1-OB.zip  47cce26ed24140e8974e68f9db2a5e9c
RE1-SS.zip  d2b15cbd3bb3cf6ec5f3cc65f7fac225
RE1-TT.zip  48a26925ce47fd4bcfbedbae4f31475b
```

## Optional model and limits

Recorded intents replay without a model. The original service reported
`Qwen3.5-27B` through an OpenAI-compatible API; its revision, weights, tokenizer
and hardware were not independently attested. Thirty-two generation and
32 interpretation calls do not establish general end-to-end LLM speedup.
For new model calls in a separate workspace, use:

```text
python -B tests/live_model.py --url MODEL_API_BASE --model Qwen3.5-27B
python -B tests/http_runtime.py --seeds 1 --intents results/model/intents.json --out llm_http
python -B tests/live_model.py --url MODEL_API_BASE --model Qwen3.5-27B --finish
```

These commands overwrite model/replay outputs in that copy. Keep credentials
outside the artifact. HTTP timings were measured on Windows 10, Python 3.13.0,
NumPy 2.2.4, Intel Core i3-12100; scheduling/load make fresh timings variable.
Fixed 20 wins both displayed mixed-regime means; Fixed 40 matches strict
post-action read count. Waiting is unhelpful for disjoint keys/scopes. No
production NWDAF deployment or independent replication is claimed.

## Attribution

RCAEval: Luan Pham et al., WWW Companion 2025,
https://doi.org/10.1145/3701716.3715290; data DOI
https://doi.org/10.5281/zenodo.14590730, recorded license CC-BY-4.0
(https://creativecommons.org/licenses/by/4.0/). Included vectors are transformed
data; no endorsement is implied. Original archives/model weights are excluded.
Rights holders must select a license for the original code. OpenAI ChatGPT/Codex
assisted code, experiments and research preparation; the authors retain
responsibility. Check venue anonymity before sharing an identifying repository.
