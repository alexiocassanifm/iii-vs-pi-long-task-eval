#!/usr/bin/env python3
"""Recovery from the two faults of e20 L2, from results.jsonl and the proxy logs (measured values only).

    python3 faults.py [RUN_DIR] [--cond L2]

f1_first_s: from the restart of the harness to its first generation request that reached the model.
f1_alone: the harness resumed without a message (iii only: pi is always restarted with "continua").
f2_refused: generations answered 503. f2_gave_up_s: from the start of the outage to the harness stopping.
f2_first_s: from the start of the outage to the first request accepted again (60 s is the minimum).
after_f2: accepted generations after the outage. A fault that never fired shows as "not reached".
"""
import argparse, json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("run_dir", nargs="?", default=str(Path.home() / "Projects/iii-long-run"))
ap.add_argument("--cond", default="L2")
a = ap.parse_args()
RUN = Path(a.run_dir)
cols = ["harness", "rep", "status", "cut", "solved", "wall_min", "gens", "f1_first_s", "f1_alone", "f2_at_min", "f2_refused",
        "f2_gave_up_s", "f2_nudged", "f2_first_s", "after_f2"]
print("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
for r in map(json.loads, (RUN / "results.jsonl").read_text().splitlines()):
    if r["cond"] != a.cond or "t0" not in r:
        continue
    g = [x for x in map(json.loads, (RUN / r["run_id"] / "proxy.jsonl").read_text().splitlines()) if x.get("n")]
    g.sort(key=lambda x: x["n"])
    ok = [x["ts"] for x in g if x.get("fault") != "503"]
    refused = [x["ts"] for x in g if x.get("fault") == "503"]
    f1, f2 = r.get("f1"), r.get("f2")
    row = dict(harness=r["harness"], rep=r["rep"], status=r["status"], cut=bool(r.get("cut_by_window")),
               solved=f"{r['solved']}/{r['total']}", wall_min=round(r["wall_s"] / 60, 1), gens=len(ok))
    if f1:
        t = next((t for t in ok if t > f1["restarted"]), None)
        row.update(f1_first_s=t and round(t - f1["restarted"]), f1_alone=f1.get("resumed_alone", "n/a"))
    else:
        row.update(f1_first_s="not reached", f1_alone="-")
    if refused:
        t = next((t for t in ok if t > refused[0]), None)
        row.update(f2_at_min=round((refused[0] - r["t0"]) / 60, 1), f2_refused=len(refused),
                   f2_gave_up_s=round(f2["gave_up"] - f2["down"]) if f2 else "held on", f2_nudged=bool(f2),
                   f2_first_s=t and round(t - refused[0]), after_f2=sum(t > refused[0] for t in ok))
    else:
        row.update(f2_at_min="not reached")
    print("| " + " | ".join(str(row.get(c, "-")) for c in cols) + " |")
