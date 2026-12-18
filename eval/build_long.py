#!/usr/bin/env python3
"""Build the "Sprint Brentaluce" workspace: the 8 T2 issues as one task, one prompt, hidden tests kept outside.

    python3 build_long.py --selftest     # base repo scores 0/8, reference fixes score 8/8
    python3 build_long.py DEST [--issues i1,i5]   # workspace only (the prompt is printed)

run_long.py imports workspace(), prompt() and score(). The T2 sources are never modified: only the i4 hidden test
is patched in memory, because it computes the VAT without the excise duty that i8 adds (expected 9.51, not 9.23).
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
T2 = HERE.parent / "task/source"
ISSUES = ["i1", "i2", "i3", "i4", "i5", "i6", "i7", "i8"]
I4_OLD = "round((100 * 1.104 * 0.2134 + 18.40) * 0.22, 2)"
I4_NEW = "round((100 * 1.104 * 0.2134 + 18.40 + 100 * 0.0125) * 0.22, 2)"

HEAD = """Lavori nel repository di un cliente: è la cartella di lavoro corrente. È codice riservato: non copiarlo fuori dal repository.

Questo è lo sprint Brentaluce: {n} ticket da risolvere tutti, in quest'ordine ({ids}). Per ogni ticket: leggi il codice che serve, correggi, poi lancia i test esistenti (`python3 -m unittest discover -s tests`) prima di passare al successivo. Le correzioni devono convivere: un ticket non deve rompere quelli già chiusi. Lavora in autonomia, senza chiedere conferme, e fermati solo quando tutti i ticket sono risolti.

Non modificare i file in `tests` né in `data`. I test esistenti devono continuare a passare.
"""


def issue_file(i):
    return next((T2 / "issues").glob(f"{i}-*.md"))


def prompt(issues=ISSUES):
    parts = [HEAD.format(n=len(issues), ids=", ".join(issues))]
    parts += [f"## Ticket {i}\n\n{re.sub('^# ', '', issue_file(i).read_text().strip())}\n" for i in issues]
    return "\n".join(parts)


def workspace(dst):
    shutil.copytree(T2 / "repo", dst, ignore=shutil.ignore_patterns("__pycache__"))


def hidden_source(i):
    s = (T2 / "hidden" / f"test_{i}.py").read_text()
    if i == "i4":
        assert s.count(I4_OLD) == 1, "the i4 hidden test changed: update the patch"
        s = s.replace(I4_OLD, I4_NEW)
    return s


def _run(cmd, cwd, env):
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
        return r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    except subprocess.TimeoutExpired:
        return False, "timeout 120 s"


def score(ws, issues=ISSUES):
    """Score a copy of the workspace: pristine public tests and data, one hidden file per issue."""
    with tempfile.TemporaryDirectory() as t:
        app = Path(t) / "app"
        shutil.copytree(ws, app, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        for d in ("tests", "data"):
            shutil.rmtree(app / d, ignore_errors=True)
            shutil.copytree(T2 / "repo" / d, app / d, ignore=shutil.ignore_patterns("__pycache__"))
        env = dict(os.environ, T2_APP=str(app), PYTHONDONTWRITEBYTECODE="1")
        hid, logs = {}, {}
        for i in issues:
            f = Path(t) / f"test_{i}.py"
            f.write_text(hidden_source(i))
            hid[i], logs[i] = _run([sys.executable, str(f)], app, env)
        pub, logs["public"] = _run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], app, env)
    n = sum(hid.values())
    return dict(hidden=hid, solved=n, total=len(issues), public_ok=pub, passed=pub and n == len(issues),
                failure_logs={k: v for k, v in logs.items() if not (pub if k == "public" else hid[k])})


def selftest():
    sys.path.insert(0, str(HERE))
    import oracle_check
    with tempfile.TemporaryDirectory() as t:
        base, ref = Path(t) / "base", Path(t) / "ref"
        workspace(base)
        oracle_check.build(ref)
        b, r = score(base), score(ref)
    print("base", b["solved"], "/8 public", b["public_ok"], "| reference", r["solved"], "/8 public", r["public_ok"])
    if r["failure_logs"]:
        print(r["failure_logs"])
    return 0 if b["solved"] == 0 and b["public_ok"] and r["passed"] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dest", nargs="?")
    ap.add_argument("--issues", default=",".join(ISSUES))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        raise SystemExit(selftest())
    if not a.dest:
        ap.error("DEST or --selftest")
    workspace(Path(a.dest))
    print(prompt(a.issues.split(",")))
