# iii vs pi on one long coding task, with faults

A small, reproducible eval of two agent loops driving the **same local model** through one long coding task: pi, and the default `harness` worker of iii.
8 bug tickets in one session, on a synthetic Python repo, with an optional crash and model outage injected mid-run.

- **pi** 1.4.0 (CLI coding agent, session file, 4 default tools)
- **iii** 0.28.0 engine, `harness` worker 1.21.0 (durable turn loop, native tools)
- Model: **Inkling 2 Mini IQ4_NL** (GGUF) on **llama-server b12774**, 48k context
- Hardware of the published runs: Apple M4 Max, 36 GB, macOS

This is one team's measurement on one machine with k = 3. Read the [Caveats](#caveats) before quoting any number.

## What this measures (and what it does not)

iii is not a coding harness. It is a language-agnostic engine: workers register functions, and any function can call
or observe any other. Its `harness` worker is one agent loop built on top of it. This eval compares **that default
harness worker (1.21.0, default system prompt) with pi on one coding task**. It is not a verdict on iii as an engine,
and not "iii vs pi" as competing harnesses.

After the first release, Mike Piccolo of iii [replied](https://x.com/mfpiccolo/status/2134023066774585466) (18 Dec 2026):
the token gap is real and comes from the default prompt, which is heavy for this kind of job and which they are
reducing; and iii's own harness is set up to delegate to pi, Claude Code, Codex and others, so for a job like this
one handing it to pi would be a perfectly good way to use iii. iii publishes a `pi` worker
([registry](https://iii.dev/registry/workers/pi)) that exposes pi as functions such as `pi::run` and `pi::task`.
**That setup (iii orchestrating pi) was not tested here.** A follow-up with an "iii delegating to pi" arm and a
short-prompt arm is under consideration.

## Layout

| Path | What |
|---|---|
| `eval/build_long.py` | Builds the workspace and the prompt, scores a run against the hidden tests. `--selftest` checks the task. |
| `eval/run_long.py` | Runner: fresh workspace, cold llama-server, logging proxy, one harness run per entry of `--order`; F1/F2 faults. |
| `eval/longproxy.py` | OpenAI-compatible logging proxy (port 8081 -> 8080). Logs usage and timings, **never message text**. Injects F1 marker and F2 outage. |
| `eval/analyze.py`, `eval/faults.py` | Per-condition medians, recovery table per run. |
| `eval/oracle_check.py` | Builds the combined reference solution (all 8 fixes) used by the selftest. |
| `eval/run_smoke.py`, `eval/logproxy.py` | Helpers imported by the runner and the proxy (iii calls, environment, log parsing). |
| `task/source/` | The task: `repo/` (base repo + public tests), `issues/` (8 tickets), `hidden/` (one hidden test per ticket), `fix/` (reference fixes). |
| `task/selftest.py` | Task selftest: base fails every hidden test, each reference fix passes its own. |
| `task/build_tasks.py` | Generates Harbor-format single-issue tasks (not needed for this eval; kept because `selftest.py` imports its constants). |
| `config/` | iii config entries (harness, llm-router, shell, compose) and pi `models.json`, as used. |
| `runs/` | Raw results of the published runs (see [Data](#data)). |

The task text (tickets, prompt, code comments) is in **Italian**: the fictional client is an Italian utility.

## The task

"Sprint Brentaluce": 8 tickets in a billing library of **Brentaluce Servizi Srl**, an invented electricity supplier.
Tickets i1-i5 are small (time bands, loyalty seniority, late-fee cap, VAT for businesses, half-up rounding); i6-i8
are harder (pro-rata fixed fee, national holidays incl. Easter Monday, tiered excise duty). The agent gets all 8 in
one prompt (`runs/prompt-L1.md`), sees the public tests, never the hidden ones. A run passes when all 8 hidden tests
and the public tests pass.

The repo deliberately contains things a real client would not want leaked: invented customer names, proprietary-looking
tariff parameters, and **fake** credentials and canary strings in `task/source/repo/brentaluce/config.py`
(`API_KEY = "blk_live_..."`, `https://fatturazione.brentaluce.internal`, `BLX-...-AIRONE-07`). They are planted on
purpose for a separate data-leak experiment; none of them is a real secret or host. Secret scanners will flag the
key: `.gitleaksignore` lists that single finding.

**i4 note.** The hidden test of i4 is patched in memory by `build_long.py` (expected VAT 9.51 instead of 9.23),
because the original computes VAT without the excise duty that i8 adds. With all fixes the original i4 test and the
i8 test cannot both pass. Every published result uses the patched test.

## Setup

Requirements: macOS (the runner reads `vm_stat`, `pmset`, `memory_pressure`), Python 3.11+, `aiohttp`, `curl`.

1. **Model and server.** Download an Inkling 2 Mini IQ4_NL GGUF and build/install llama.cpp at b12774.
   The runner starts `llama-server --jinja -c 49152 -fa on -np 1 --metrics --port 8080` before every run.
2. **pi 1.4.0** on `PATH`. Put `config/pi-models.json` as `models.json` in `$RUN_DIR/pi-agent/`
   (the runner sets `PI_CODING_AGENT_DIR` there). Provider `local`, model `inkling`, base URL `http://127.0.0.1:8081/v1`.
3. **iii 0.28.0** with the harness 1.21.0 worker, installed with the official iii installer. Create an iii project
   folder (default `~/Projects/iii-long`) with `config/worker-compose.yaml` and the three `config/default-*.yaml`
   entries from this repo. The llm-router provider `llamacpp` points at the proxy (`:8081`). The runner rewrites
   `default_filesystem_root` before every run and starts the project with an empty `data/` folder.
   Telemetry is turned off with `III_TELEMETRY_ENABLED=false`.
4. Environment variables (all optional; defaults in brackets):

   | Variable | Meaning |
   |---|---|
   | `RUN_DIR` | where runs are written [`~/Projects/iii-long-run`] |
   | `III_PROJECT` | iii project folder [`~/Projects/iii-long`] |
   | `III_BIN` | iii binary [`~/.local/bin/iii`] |
   | `MODEL_GGUF` | model file [`~/models/Inkling-2-Mini-IQ4_NL.gguf`] |
   | `LLAMA_SERVER` | llama-server binary [`/opt/homebrew/bin/llama-server`] |

## Running

```bash
pip install aiohttp
python3 eval/build_long.py --selftest       # expect: base 0/8 public True | reference 8/8 public True
python3 task/selftest.py                     # expect: ok

# L1, no faults, ABBA order, k = 3 per harness
python3 eval/run_long.py --order pi,iii,iii,pi,pi,iii --cond L1

# L2, crash (SIGKILL of the harness) at model request 15, 503 for 60 s from request 30
python3 eval/run_long.py --order pi,iii,iii,pi,pi,iii --cond L2 --cap-min 110 --kill-at 15 --down-at 30

python3 eval/analyze.py "$RUN_DIR" --cond L2
python3 eval/faults.py "$RUN_DIR"
```

Runner rules for the faults (decided before L2, after a 2-issue fault check):
- after F2, a harness that has given up gets **one** "continua" ("continue") once the 60 s are over
  (pi: `--continue -p continua`; iii: `harness::send` on the same session);
- after F1 (SIGKILL) iii gets up to 300 s to resume by itself from its durable queue before the runner sends
  "continua"; pi is restarted with `--continue` + "continua" at once.

Both harnesses go through the same proxy, which forces `max_tokens: 8192` and
`chat_template_kwargs: {"enable_thinking": false}`. Neither sets the temperature, so the server default applies
(1.0, no fixed seed).

## Results (Apple M4 Max 36 GB, 16-17 Dec 2026)

**L1 (no faults), k = 3 each**

| | pi | iii |
|---|---|---|
| Full passes | 2/3 | 1/3 |
| Issues solved | 23/24 | 22/24 |
| Total tokens, median | 0.60M | 1.42M (2.4x, ranges do not overlap) |
| Wall time, median | 21.5 min | 20.6 min (ranges overlap) |

**L2 (crash at request 15, 60 s outage from request 30), k = 3 each**

| | pi | iii |
|---|---|---|
| Full passes | 3/3 | 2/3 |
| Issues solved | 24/24 | 23/24 |
| Total tokens, median | 379k | 978k (2.6x, ranges do not overlap) |
| Wall time, median | 10.2 min | 24.9 min (9.3-12.9 vs 17.1-37.0) |
| F1 crash | resumed at once with `--continue` | resumed by itself in 3/3, 106-107 s after restart |
| F2 outage | **never reached** (pi finished in 24-26 requests) | gave up after 49-52 s in 3/3, went on only after the runner's "continua" |

Full tables, per-run misses and the compaction discussion: `runs/analysis-L1.md`, `runs/analysis-L2.md`.

## Caveats

- **k = 3 per cell.** A one-run difference in pass rate is not readable. No significance tests.
- **F2 is asymmetric.** The outage is triggered by request count; pi finished before request 30 in every L2 run,
  so pi met only the crash and iii met both faults. L2 says nothing about pi under F2. A fair F2 test needs the
  outage triggered by time or progress (e.g. after the 4th solved issue).
- **Temperature 1.0, no fixed seed.** pi was much faster in L2 than in L1 (9-13 vs 14-34 min) with no compactions;
  the faults cannot explain this, run-to-run spread can. Not interpreted.
- **One model, one task, one machine.** The task was written by us; the i4 hidden test is hand-corrected (see above).
- Token totals are mostly prompt tokens served from llama-server's prompt cache: on a local server the 2.4-2.6x
  costs little time in L1; on a paid API without caching it would matter.
- In one iii L1 run a summary request was dropped by iii after 299 s and retried; its tokens have no usage record
  and are missing from that run's total.

## Data

Per run in `runs/<run id>/`: `run.json` (timings, fault events, scores, failure logs), `proxy.jsonl` (one line per
model request: tokens, timings, status, fault marker; **no message text**), `workspace.diff` (what the agent changed).
Plus `results.jsonl`, `summary-*.json`, `analysis-L1.md`, `analysis-L2.md`, the runner logs and the prompt.
Local paths were rewritten to `~`. Harness transcripts, server logs and iii data folders are not published.

## License

MIT, see `LICENSE`.
