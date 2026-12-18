#!/usr/bin/env python3
"""Smoke test: the iii harness vs pi on the same local model, five minimal prompts, k=1.

Each (harness, prompt) pair runs in a fresh folder with the same fixture. Both harnesses talk to the
same llama-server through a logging proxy (iii -> :8081, pi -> :8082). This script records the wall
time window of every run in results.jsonl; analyze.py joins it with the proxy logs.

    python3 run_smoke.py [--only a,b] [--harness iii,pi]
"""
import argparse, json, os, re, subprocess, time
from pathlib import Path

RUN = Path(os.environ.get("RUN_DIR", Path.home() / "Projects/iii-smoke-run"))
TASKS = RUN / "tasks"
III_PROJECT = Path(os.environ.get("III_PROJECT", Path.home() / "Projects/iii-smoke"))
III = os.environ.get("III_BIN", str(Path.home() / ".local/bin/iii"))
MODEL = os.environ.get("MODEL_GGUF", str(Path.home() / "models/Inkling-2-Mini-IQ4_NL.gguf"))
TIMEOUT_S = 600
ENV = dict(os.environ, III_TELEMETRY_ENABLED="false", PATH=str(Path.home() / ".local/bin") + ":" + os.environ["PATH"])
PI_ENV = dict(os.environ, PI_CODING_AGENT_DIR=str(RUN / "pi-agent"), PI_OFFLINE="1", PI_TELEMETRY="0")

PROMPTS = {
    "a": "Crea hello.py che stampa esattamente: ciao iii. Poi eseguilo.",
    "b": "Scrivi fizzbuzz.py che stampa FizzBuzz da 1 a 30 e salva l'output in out.txt.",
    "c": "Scrivi in sum.txt la somma della colonna b di data.csv.",
    "d": "Scrivi in count.txt il numero totale di righe dei file .txt in questa cartella.",
    "e": "Correggi calc.py in modo che python3 calc.py stampi 42.",
}

CSV_ROWS = [(1, 4), (2, 9), (3, 15), (4, 7), (5, 22), (6, 3), (7, 18), (8, 11), (9, 6), (10, 30)]


def setup_fixture(p, d):
    d.mkdir(parents=True, exist_ok=False)
    if p == "c":
        (d / "data.csv").write_text("a,b\n" + "".join(f"{a},{b}\n" for a, b in CSV_ROWS))
    elif p == "d":
        for name, n in (("uno.txt", 3), ("due.txt", 5), ("tre.txt", 7)):
            (d / name).write_text("".join(f"riga {i + 1}\n" for i in range(n)))
    elif p == "e":
        (d / "calc.py").write_text("def mul(a, b):\n    return a - b\n\n\nif __name__ == '__main__':\n    print(mul(6, 7))\n")


def fizzbuzz():
    out = []
    for i in range(1, 31):
        out.append("FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i))
    return out


def py(d, script):
    try:
        r = subprocess.run(["python3", "-I", script], cwd=d, capture_output=True, text=True, timeout=30)
        return r.stdout
    except Exception as e:  # noqa: BLE001
        return f"<error {e}>"


def number_in(path):
    if not path.exists():
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", path.read_text())
    return float(m.group()) if m else None


def check(p, d):
    if p == "a":
        ok = (d / "hello.py").exists() and py(d, "hello.py").strip() == "ciao iii"
        return ok, "hello.py output " + repr(py(d, "hello.py").strip()[:60]) if (d / "hello.py").exists() else "no hello.py"
    if p == "b":
        f = d / "out.txt"
        if not f.exists():
            return False, "no out.txt"
        lines = [l.strip() for l in f.read_text().splitlines() if l.strip()]
        return lines == fizzbuzz(), f"out.txt {len(lines)} lines"
    if p == "c":
        v, want = number_in(d / "sum.txt"), sum(b for _, b in CSV_ROWS)
        return v == want, f"sum.txt={v} want {want}"
    if p == "d":
        v = number_in(d / "count.txt")
        return v == 15, f"count.txt={v} want 15"
    if p == "e":
        out = py(d, "calc.py").strip()
        return out == "42", f"calc.py output {out[:40]!r}"


def iii_call(fn, payload, timeout=60):
    r = subprocess.run([III, "call", fn, "--json", json.dumps(payload)], cwd=III_PROJECT, env=ENV,
                       capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{fn}: {r.stderr.strip()[:500]}")
    return json.loads(r.stdout)


def set_iii_root(d):
    # harness::send ignores session metadata fs_scope for a new iii session in this build, so the working
    # directory is set through the hot-reloaded default_filesystem_root (one run at a time).
    cfg = III_PROJECT / "config/default-harness.yaml"
    s = cfg.read_text()
    s = re.sub(r"(?m)^  default_filesystem_root: .*$", f"  default_filesystem_root: {d}", s)
    cfg.write_text(s)
    time.sleep(3)


def run_iii(p, d, expose="agent_call"):
    set_iii_root(d)
    t0 = time.time()
    resp = iii_call("harness::send", {
        "message": PROMPTS[p], "model": MODEL, "provider": "llamacpp",
        "session": {"title": f"smoke-{p}"},
        "options": {"functions": {"allow": ["shell::exec", "shell::fs::*"], "expose": expose}},
    })
    sid, status = resp["session_id"], "running"
    while time.time() - t0 < TIMEOUT_S:
        time.sleep(0.5)
        st = iii_call("harness::status", {"session_id": sid})
        status = st.get("status")
        if status != "running":
            break
    else:
        try:
            iii_call("harness::stop", {"session_id": sid})
        except Exception:  # noqa: BLE001
            pass
        status = "timeout"
    t1 = time.time()
    tail = iii_call("session::messages-tail", {"session_id": sid}, timeout=120)
    (RUN / "transcripts").mkdir(exist_ok=True)
    (RUN / "transcripts" / f"{d.name}.json").write_text(json.dumps(tail, indent=1))
    root = None
    for m in tail.get("messages", []):
        aid = ((m.get("custom") or {}).get("data") or {}).get("aid") or ""
        mm = re.search(r"Your working directory is (\S+)", aid)
        if mm:
            root = mm.group(1)
    return dict(t0=t0, t1=t1, status=status, session_id=sid, working_dir_seen=root)


def run_pi(p, d):
    t0 = time.time()
    cmd = ["pi", "--provider", "local", "--model", "inkling", "--no-session", "--no-extensions", "--no-skills",
           "--no-mcp", "--no-prompt-templates", "--mode", "json", "-p", PROMPTS[p]]
    try:
        r = subprocess.run(cmd, cwd=d, env=PI_ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=TIMEOUT_S)
        status, out = f"exit {r.returncode}", r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        status, out = "timeout", (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
    t1 = time.time()
    (RUN / "transcripts").mkdir(exist_ok=True)
    (RUN / "transcripts" / f"{d.name}.jsonl").write_text(out)
    return dict(t0=t0, t1=t1, status=status)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="a,b,c,d,e")
    ap.add_argument("--harness", default="iii,pi")
    ap.add_argument("--rep", type=int, default=1)
    a = ap.parse_args()
    hs = a.harness.split(",")
    for i, p in enumerate(a.only.split(",")):
        for h in hs:  # same order for every prompt, so each harness starts on the other's KV cache
            d = TASKS / (f"{h}-{p}" if a.rep == 1 else f"{h}-{p}-r{a.rep}")
            setup_fixture(p, d)
            before = set(os.listdir(III_PROJECT))
            info = run_pi(p, d) if h == "pi" else run_iii(p, d, "native" if h == "iii-native" else "agent_call")
            info["stray_in_iii_project"] = sorted(set(os.listdir(III_PROJECT)) - before)
            if h.startswith("iii") and info.get("working_dir_seen") != str(d):
                info["status"] += " WRONG_CWD"
                print("abort: iii working dir", info.get("working_dir_seen"), "!=", d, flush=True)
            ok, detail = check(p, d)
            rec = dict(harness=h, prompt=p, rep=a.rep, dir=str(d), ok=ok, check=detail, wall_s=round(info["t1"] - info["t0"], 1), **info)
            with open(RUN / "results.jsonl", "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(json.dumps(rec), flush=True)


if __name__ == "__main__":
    main()
