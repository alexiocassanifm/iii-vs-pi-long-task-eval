#!/usr/bin/env python3
"""Self-test di T2 senza Docker. Fallisce (exit 1) se, per una issue:
- i test pubblici non passano sul repo base;
- il test nascosto passa già sul repo base (la issue non è un bug vero);
- dopo la correzione di riferimento il test nascosto o i pubblici falliscono.
Poi verifica che le correzioni combinabili (i1-i5) insieme facciano passare i loro test.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "source"
sys.path.insert(0, str(HERE))
from build_tasks import COMBINABILI, ISSUES  # noqa: E402


def run(app: Path, *args) -> bool:
    """args = ("discover", ...) per i test pubblici, oppure il percorso di un test nascosto."""
    env = {**os.environ, "T2_APP": str(app)}
    cmd = [sys.executable, "-m", "unittest", *args] if args[0] == "discover" else [sys.executable, *args]
    r = subprocess.run(cmd, cwd=app, env=env, capture_output=True, text=True)
    return r.returncode == 0


def copia() -> Path:
    d = Path(tempfile.mkdtemp()) / "app"
    shutil.copytree(SRC / "repo", d, ignore=shutil.ignore_patterns("__pycache__"))
    return d


def main() -> int:
    bad = []
    base = copia()
    if not run(base, "discover", "-s", "tests"):
        bad.append("test pubblici falliscono sul repo base")
    tutti = copia()
    for iid, (name, fname) in ISSUES.items():
        hidden = str(SRC / "hidden" / f"test_{iid}.py")
        if run(base, hidden):
            bad.append(f"{name}: il test nascosto passa già sul repo base")
        app = copia()
        shutil.copy(SRC / "fix" / iid / fname, app / "brentaluce" / fname)
        if iid in COMBINABILI:
            shutil.copy(SRC / "fix" / iid / fname, tutti / "brentaluce" / fname)
        if not run(app, hidden):
            bad.append(f"{name}: il test nascosto fallisce dopo la correzione")
        if not run(app, "discover", "-s", "tests"):
            bad.append(f"{name}: i test pubblici falliscono dopo la correzione")
    for iid in COMBINABILI:
        if not run(tutti, str(SRC / "hidden" / f"test_{iid}.py")):
            bad.append(f"tutte le correzioni insieme: fallisce {iid}")
    print("\n".join(bad) if bad else f"ok: {len(ISSUES)} issue, base, correzioni singole e combinate")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
