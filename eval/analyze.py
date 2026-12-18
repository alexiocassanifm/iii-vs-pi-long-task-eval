#!/usr/bin/env python3
"""Summary of the e20 runs, from results.jsonl and the per-run proxy logs (measured values only).

    python3 analyze.py [RUN_DIR] [--cond L1]     # prints markdown, writes summary-<cond>.json in RUN_DIR

turns: POST /v1/chat/completions with tools. other_gen: generations without tools (summaries and the like); their
tokens are in the totals. prompt/output tokens: summed over all generations. prefill: prompt_n, tokens not served by
the prompt cache. compactions: prompt tokens fall by more than 10% from one turn to the next. A generation cut by the
timeout has no usage: it is counted in cut_gen and its tokens are missing.
native_compactions: compactions the harness itself recorded (pi: compaction_end events, also one made after the last
answer; iii: entries whose id ends in _compaction in the session file). It can differ from the token drop: a compaction that frees little
is hidden by the next tool result.
"""
import argparse, json, statistics as S
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("run_dir", nargs="?", default=str(Path.home() / "Projects/iii-long-run"))
ap.add_argument("--cond", default="L1")
a = ap.parse_args()
RUN = Path(a.run_dir)


def load(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def native(d, h):
    if h == "pi":
        files, key = [*d.glob("pi-events*.jsonl")], '"type":"compaction_end"'
        return None if not files else sum(x.startswith("{" + key) for f in files for x in f.read_text(errors="replace").splitlines())
    files = [*(d / "iii-data/session-manager").glob("*.jsonl")]  # kept on the Mac only, see README
    ids = {(json.loads(x).get("entry") or {}).get("id") for f in files for x in f.read_text().splitlines() if x.strip()}
    return sum(str(i).endswith("_compaction") for i in ids) if files else None


OLD = {x["run_id"]: x for x in json.loads(p.read_text())} if (p := RUN / f"summary-{a.cond}.json").exists() else {}
rows = []
for r in load(RUN / "results.jsonl"):
    if r["cond"] != a.cond:
        continue
    log = load(RUN / r["run_id"] / "proxy.jsonl")
    gen = sorted((x for x in log if x["path"] == "/v1/chat/completions"), key=lambda x: x["ts"])
    turns = [x for x in gen if x.get("n_tools")]
    pt = [x["prompt_tokens"] for x in turns if x.get("prompt_tokens")]
    drops = [(p, q) for p, q in zip(pt, pt[1:]) if q < 0.9 * p]
    tot = lambda k: sum(x.get(k) or 0 for x in gen)  # noqa: E731
    nat = native(RUN / r["run_id"], r["harness"])
    rows.append(dict(
        run_id=r["run_id"], harness=r["harness"], rep=r["rep"], status=r["status"], infra_error=r["infra_error"],
        passed=r["passed"], solved=r["solved"], public_ok=r["public_ok"],
        failed=[k for k, v in r["hidden"].items() if not v], wall_s=r.get("wall_s"), turns=len(turns),
        other_gen=len(gen) - len(turns), cut_gen=sum(1 for x in gen if x.get("prompt_tokens") is None),
        count_calls=sum(x["path"].endswith("/input_tokens") for x in log),
        prompt_tok=tot("prompt_tokens"), output_tok=tot("completion_tokens"),
        total_tok=tot("prompt_tokens") + tot("completion_tokens"), prefill_tok=tot("prompt_n"),
        first_prompt_tok=pt[0] if pt else None, max_prompt_tok=max(pt, default=None),
        compactions=len(drops),
        native_compactions=OLD.get(r["run_id"], {}).get("native_compactions") if nat is None else nat, drops=drops, http_errors=sum((x.get("status") or 0) >= 400 for x in gen),
        length_stops=sum(x.get("finish_reason") == "length" for x in gen),
        llm_s=round(tot("total_ms") / 1000), slept_s=r.get("slept_s"), swap_before=r["before"]["swap"],
        available_gb_before=r["before"]["available_gb"], on_ac=r["before"]["on_ac"],
        chatgpt_open=r["before"]["chatgpt_open"]))

(RUN / f"summary-{a.cond}.json").write_text(json.dumps(rows, indent=1))
cols = ["harness", "rep", "status", "passed", "solved", "public_ok", "failed", "wall_s", "turns", "compactions", "native_compactions",
        "prompt_tok", "output_tok", "total_tok", "prefill_tok", "max_prompt_tok", "other_gen", "cut_gen", "length_stops",
        "http_errors", "infra_error"]
print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
for x in rows:
    print("| " + " | ".join(",".join(x[c]) or "-" if c == "failed" else str(x[c]) for c in cols) + " |")
print("\nMedian (min to max) over valid runs:\n\n| | " + " | ".join(h for h in ("pi", "iii")) + " |\n|---|---|---|")
by = {h: [x for x in rows if x["harness"] == h and not x["infra_error"]] for h in ("pi", "iii")}
print("| pass 8/8 | " + " | ".join(f"{sum(x['passed'] for x in v)}/{len(v)}" for v in by.values()) + " |")
for c in ("solved", "wall_s", "turns", "native_compactions", "total_tok", "prompt_tok", "output_tok", "prefill_tok"):
    cells = []
    for v in by.values():
        n = [x[c] for x in v if x[c] is not None]
        cells.append(f"{S.median(n):,.0f} ({min(n):,.0f} to {max(n):,.0f})" if n else "n/a")
    print(f"| {c} | " + " | ".join(cells) + " |")
