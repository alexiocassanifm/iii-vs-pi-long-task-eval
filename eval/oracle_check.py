"""Controllo di fattibilità del compito lungo L1 (tutte le 8 issue T2 in una sessione).

Costruisce una soluzione combinata dalle correzioni di riferimento di T2 (i1-i5 come file, i6+i8 e i1+i7 fusi a mano)
e lancia test pubblici e nascosti insieme. Uso: python3 -I evals/iii-long/oracle_check.py
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

T2 = pathlib.Path(__file__).resolve().parents[1] / "task/source"


def build(dst: pathlib.Path) -> None:
    shutil.copytree(T2 / "repo", dst)
    pkg = dst / "brentaluce"
    for f in ["i2/clienti.py", "i3/mora.py", "i4/fiscale.py", "i5/importi.py"]:
        shutil.copy(T2 / "fix" / f, pkg)
    fasce = (T2 / "fix/i7/fasce.py").read_text().replace(
        "if ora < 7 or ora >= 23 or festivo(dt.date()):",
        "if giorno == 6 or ora < 7 or ora >= 23 or festivo(dt.date()):")
    (pkg / "fasce.py").write_text(fasce)
    b = (T2 / "fix/i8/bolletta.py").read_text()
    b = b.replace("from datetime import date, datetime", "import calendar\nfrom datetime import date, datetime")
    b = b.replace(
        "def bolletta(c: Cliente, letture: list[tuple[datetime, float]], oggi: date, mesi_ritardo: int = 0) -> dict:",
        '''def quota_fissa(c: Cliente, periodo: tuple[date, date] | None) -> float:
    q = QUOTA_FISSA[c.tipo]
    if periodo is None:
        return q
    inizio, fine = periodo
    if fine < inizio or (inizio.year, inizio.month) != (fine.year, fine.month):
        raise ValueError("periodo non valido")
    giorni_mese = calendar.monthrange(inizio.year, inizio.month)[1]
    return q * ((fine - inizio).days + 1) / giorni_mese


def bolletta(c: Cliente, letture: list[tuple[datetime, float]], oggi: date, mesi_ritardo: int = 0,
             periodo: tuple[date, date] | None = None) -> dict:''')
    b = b.replace("imponibile = costo + QUOTA_FISSA[c.tipo] + acc", "imponibile = costo + quota_fissa(c, periodo) + acc")
    (pkg / "bolletta.py").write_text(b)
    for t in (T2 / "hidden").glob("test_i*.py"):
        shutil.copy(t, dst / "tests")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        w = pathlib.Path(d) / "repo"
        build(w)
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=w, capture_output=True, text=True)
        print(r.stdout[-1500:])
        sys.exit(r.returncode)
