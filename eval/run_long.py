#!/usr/bin/env python3
"""e20 runner: the Sprint Brentaluce task (8 issues, one session) on pi and on the iii harness (native tools).

    python3 run_long.py --order pi,iii,iii,pi,pi,iii --cond L1 --stop-after 2026-12-17T08:30
    python3 run_long.py --order pi,iii --cond preflight --issues i1,i5 --cap-min 12
    python3 run_long.py --cond L2 --cap-min 110 --kill-at 15 --down-at 30     # faults of PLAN.md

Every run gets: a fresh workspace, a llama-server started from zero (cold cache), its own proxy and, for iii, a
freshly started project with an empty data folder (the durable queue redelivers unfinished turns after a restart).
Runs whose engine failed (server died, GPU out of memory) are marked infra_error and repeated once at the end, if
there is time. Everything lands in RUN_DIR/<run id>/, one line per run in RUN_DIR/results.jsonl.
"""
import argparse, json, os, re, shutil, signal, subprocess, sys, time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_long  # noqa: E402
import run_smoke as smoke  # noqa: E402

RUN = Path(os.environ.get("RUN_DIR", Path.home() / "Projects/iii-long-run"))
III_PROJECT = Path(os.environ.get("III_PROJECT", Path.home() / "Projects/iii-long"))
smoke.III_PROJECT = III_PROJECT
LLAMA = os.environ.get("LLAMA_SERVER", "/opt/homebrew/bin/llama-server")
SERVER_FLAGS = "--jinja -c 49152 -fa on -np 1 --metrics --port 8080".split()
PI_ENV = dict(smoke.ENV, PI_CODING_AGENT_DIR=str(RUN / "pi-agent"), PI_OFFLINE="1", PI_TELEMETRY="0")
DOWN_S = 60        # length of the F2 outage, as in longproxy.py
RESUME_WAIT = 300  # seconds iii gets to resume by itself after F1 before the runner sends "continua"
OOM = re.compile(r"insufficient memory|OutOfMemory|failed to allocate|ggml_metal.*error", re.I)


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def machine():
    vm = sh("vm_stat")
    page = int(re.search(r"page size of (\d+)", vm).group(1))
    g = {k: int(v) * page / 2**30 for k, v in re.findall(r"Pages ([\w ]+?):\s+(\d+)", vm)}
    batt = sh("pmset -g batt")
    pct = re.search(r"(\d+)%", batt)
    return dict(time=datetime.now().isoformat(timespec="seconds"), swap=sh("sysctl -n vm.swapusage"),
                free_gb=round(g.get("free", 0), 2),
                available_gb=round(sum(g.get(k, 0) for k in ("free", "inactive", "speculative", "purgeable")), 2),
                memory_pressure=sh("memory_pressure | tail -1"), on_ac="AC Power" in batt,
                battery_pct=int(pct.group(1)) if pct else None,
                chatgpt_open=bool(sh("pgrep -x ChatGPT")), load=sh("sysctl -n vm.loadavg"))


def start(cmd, out, **kw):
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=open(out, "ab"), stderr=subprocess.STDOUT,
                            start_new_session=True, **kw)


def stop(p, sig=signal.SIGTERM, wait=20):
    """Stop a process started here, with its whole group."""
    if p is None:
        return
    for s, w in ((sig, wait), (signal.SIGKILL, 5)):
        try:
            os.killpg(p.pid, s)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            p.wait(w)
            if s == signal.SIGKILL:
                return
        except subprocess.TimeoutExpired:
            pass


def wait_url(url, p, secs):
    t = time.time()
    while time.time() - t < secs:
        if p.poll() is not None:
            return False
        if subprocess.run(["curl", "-sf", "-m", "3", url], capture_output=True).returncode == 0:
            return True
        time.sleep(1)
    return False


def fault(d):
    """True once, when the proxy has marked the request at which the harness must be killed (F1)."""
    f = d / "kill.mark"
    if f.exists():
        f.rename(d / "kill.done")
        return True
    return False


def posts_after(d, t):
    """Generations that reached the model after time t."""
    return [x["ts"] for x in map(json.loads, (d / "proxy.jsonl").read_text().splitlines())
            if x.get("n") and x["ts"] > t]


def gave_up_on_503(d):
    """Start of the outage, if the last generation the harness asked for was refused with a 503 (F2)."""
    gens = [x for x in map(json.loads, (d / "proxy.jsonl").read_text().splitlines()) if x.get("n")]
    if gens and max(gens, key=lambda x: x["n"]).get("fault") == "503":
        return min(x["ts"] for x in gens if x.get("fault") == "503")
    return None


def wait_outage(t_down):
    """Wait until the proxy answers again, plus a margin: the "continua" must not meet the same outage."""
    time.sleep(max(0, t_down + DOWN_S + 5 - time.time()))


def busy():
    return '"is_processing":true' in sh("curl -s http://127.0.0.1:8080/slots").replace(" ", "")


def run_pi(d, ws, text, cap, server):
    cmd = ["pi", "--provider", "local", "--model", "inkling", "--session-dir", str(d / "session"), "--no-extensions",
           "--no-skills", "--no-mcp", "--no-prompt-templates", "--mode", "json"]
    t0 = time.time()
    p = start([*cmd, "-p", text], d / "pi-events.jsonl", cwd=ws, env=PI_ENV)
    status, f1, f2 = "timeout", None, None
    while time.time() - t0 < cap:
        if fault(d):
            f1 = dict(killed=time.time())
            stop(p, signal.SIGKILL)
            time.sleep(10)
            f1["restarted"] = time.time()
            p = start([*cmd, "--continue", "-p", "continua"], d / "pi-events-resumed.jsonl", cwd=ws, env=PI_ENV)
        if p.poll() is not None:
            t_down = gave_up_on_503(d) if f2 is None else None
            if t_down:
                f2 = dict(down=t_down, gave_up=time.time(), exit_code=p.returncode)
                wait_outage(t_down)
                f2["nudged"] = time.time()
                p = start([*cmd, "--continue", "-p", "continua"], d / "pi-events-after503.jsonl", cwd=ws, env=PI_ENV)
                continue
            status = f"exit {p.returncode}"
            break
        if server.poll() is not None:
            status = "server died"
            break
        time.sleep(1)
    t1 = time.time()
    stop(p, wait=5)
    return dict(t0=t0, t1=t1, status=status, f1=f1, f2=f2)


def iii_up(d, ws):
    data = III_PROJECT / "data"
    if data.exists() and any(data.iterdir()):
        shutil.move(str(data), str(RUN / f"stale-data-{int(time.time())}"))
    data.mkdir(exist_ok=True)
    cfg = III_PROJECT / "config/default-harness.yaml"
    cfg.write_text(re.sub(r"(?m)^  default_filesystem_root: .*$", f"  default_filesystem_root: {ws}", cfg.read_text()))
    cfg = III_PROJECT / "config/default-shell.yaml"
    cfg.write_text(re.sub(r"(?m)(^    host_roots:\n    - ).*$", lambda m: m.group(1) + str(ws), cfg.read_text()))
    return iii_start(d / "compose.out")


def iii_start(out):
    p = start([smoke.III, "compose", "--up"], out, cwd=III_PROJECT, env=smoke.ENV)
    for _ in range(90):
        if "Running (10/10)" in out.read_text(errors="replace"):
            break
        time.sleep(1)
    else:
        stop(p, signal.SIGINT)
        raise RuntimeError("iii did not come up")
    time.sleep(3)
    models = smoke.iii_call("router::models::list", {})["models"]
    return p, models


def iii_kill():
    """SIGKILL engine, compose daemon and workers of our project only."""
    for line in sh(f"{smoke.III} ps").splitlines():
        if line.rstrip().endswith("/iii-long"):
            try:
                os.kill(int(line.split()[0]), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass


def run_iii(d, ws, text, cap, server):
    comp, models = iii_up(d, ws)
    info = dict(declared_models=models)
    try:
        t0 = time.time()
        sid = smoke.iii_call("harness::send", {
            "message": text, "model": smoke.MODEL, "provider": "llamacpp", "session": {"title": d.name},
            "options": {"functions": {"allow": ["shell::exec", "shell::fs::*"], "expose": "native"}}})["session_id"]
        status, root, errs, f1 = "timeout", None, 0, None
        while time.time() - t0 < cap:
            time.sleep(1)
            if fault(d):
                f1 = info["f1"] = dict(killed=time.time())
                iii_kill()
                comp.wait(10)
                time.sleep(10)
                f1["restarted"] = time.time()
                comp, _ = iii_start(d / "compose-resumed.out")
                # a long generation is logged only when it ends: an unfinished one shows up as a busy server slot
                f1["resumed_alone"] = False
                while time.time() - f1["restarted"] < RESUME_WAIT and time.time() - t0 < cap:
                    if busy() or posts_after(d, f1["restarted"]):
                        f1.update(resumed_alone=True, resumed_seen=time.time())
                        break
                    time.sleep(2)
                if not f1["resumed_alone"]:
                    f1["nudged"] = time.time()
                    smoke.iii_call("harness::send", {
                        "session_id": sid, "message": "continua", "model": smoke.MODEL, "provider": "llamacpp",
                        "options": {"functions": {"allow": ["shell::exec", "shell::fs::*"], "expose": "native"}}})
                continue
            if server.poll() is not None:
                status = "server died"
                break
            try:
                st = smoke.iii_call("harness::status", {"session_id": sid})
                errs = 0
            except Exception as e:  # noqa: BLE001
                errs += 1
                if errs >= 30:
                    status = f"iii unreachable: {e}"[:300]
                    break
                continue
            if root is None and time.time() - t0 > 5:
                m = re.search(r"Your working directory is (\S+)", json.dumps(
                    smoke.iii_call("session::messages-tail", {"session_id": sid}, timeout=60)))
                root = m.group(1) if m else ""
                if root and not root.startswith(str(ws)):
                    status = "WRONG_CWD"
                    break
            if st.get("status") != "running":
                t_down = gave_up_on_503(d) if "f2" not in info else None
                if t_down:
                    info["f2"] = dict(down=t_down, gave_up=time.time(), status=st)
                    wait_outage(t_down)
                    info["f2"]["nudged"] = time.time()
                    smoke.iii_call("harness::send", {
                        "session_id": sid, "message": "continua", "model": smoke.MODEL, "provider": "llamacpp",
                        "options": {"functions": {"allow": ["shell::exec", "shell::fs::*"], "expose": "native"}}})
                    time.sleep(5)
                    continue
                status = str(st.get("status"))
                info["final_status"] = st
                break
        t1 = time.time()
        if status in ("timeout", "WRONG_CWD"):
            try:
                smoke.iii_call("harness::stop", {"session_id": sid})
            except Exception as e:  # noqa: BLE001
                info["stop_error"] = str(e)[:300]
        try:
            (d / "transcript-tail.json").write_text(json.dumps(
                smoke.iii_call("session::messages-tail", {"session_id": sid}, timeout=120), indent=1))
        except Exception as e:  # noqa: BLE001
            info["tail_error"] = str(e)[:300]
        return dict(info, t0=t0, t1=t1, status=status, session_id=sid, working_dir_seen=root)
    finally:
        stop(comp, signal.SIGINT)
        info["left_running"] = sh(f"{smoke.III} ps | grep iii-long")
        shutil.move(str(III_PROJECT / "data"), str(d / "iii-data"))


def one(harness, cond, rep, issues, cap, kill_at=None, down_at=None, hard_stop=None):
    rid = f"{datetime.now():%Y%m%d-%H%M%S}_{cond}_{harness}_r{rep}"
    d = RUN / rid
    d.mkdir(parents=True)
    ws = RUN / "ws" / rid / "brentaluce-repo"
    ws.parent.mkdir(parents=True)
    build_long.workspace(ws)
    text = build_long.prompt(issues)
    (d / "prompt.md").write_text(text)
    rec = dict(run_id=rid, cond=cond, harness=harness, rep=rep, issues=issues, cap_s=cap, before=machine(),
               server_flags=" ".join(SERVER_FLAGS))
    log("start", rid, json.dumps(rec["before"]))
    proxy_args = ["--mark-at", str(kill_at), str(d / "kill.mark")] if kill_at else []
    proxy_args += ["--down-at", str(down_at)] if down_at else []
    rec.update(kill_at=kill_at, down_at=down_at)
    server = proxy = None
    try:
        server = start([LLAMA, "-m", smoke.MODEL, *SERVER_FLAGS], d / "llama-server.log")
        if not wait_url("http://127.0.0.1:8080/health", server, 300):
            raise RuntimeError("llama-server not healthy")
        proxy = start([sys.executable, str(HERE / "longproxy.py"), "--log", str(d / "proxy.jsonl"), *proxy_args],
                      d / "proxy.out")
        if not wait_url("http://127.0.0.1:8081/health", proxy, 20):
            raise RuntimeError("proxy not healthy")
        rec["n_ctx"] = json.loads(sh("curl -s http://127.0.0.1:8080/props"))["default_generation_settings"]["n_ctx"]
        rec["after_load"] = machine()
        if hard_stop:
            cap = min(cap, hard_stop.timestamp() - time.time())
        m0 = time.monotonic()
        rec.update((run_pi if harness == "pi" else run_iii)(d, ws, text, cap, server))
        # time.monotonic stops while the Mac sleeps, so the difference is time spent asleep
        rec["slept_s"] = round(max(0, (time.time() - rec["t0"]) - (time.monotonic() - m0)), 1)
        rec["cut_by_window"] = rec["status"] == "timeout" and cap < rec["cap_s"]
        rec["server_alive_at_end"] = server.poll() is None
        (d / "metrics.txt").write_text(sh("curl -s http://127.0.0.1:8080/metrics"))
    except Exception as e:  # noqa: BLE001
        rec["status"] = f"runner error: {e!r}"[:500]
    finally:
        stop(proxy, wait=5)
        stop(server)
    rec["after"] = machine()
    slog = (d / "llama-server.log").read_text(errors="replace") if (d / "llama-server.log").exists() else ""
    rec["gpu_errors"] = [x[:300] for x in slog.splitlines() if OOM.search(x)][:5]
    rec["infra_error"] = bool(rec["gpu_errors"]) or "runner error" in rec["status"] or not rec.get("server_alive_at_end")
    if "t0" in rec:
        rec["wall_s"] = round(rec["t1"] - rec["t0"], 1)
    rec.update(build_long.score(ws, issues))
    sh(f"diff -ru -x __pycache__ {build_long.T2 / 'repo'} {ws} > {d / 'workspace.diff'}")
    (d / "run.json").write_text(json.dumps(rec, indent=1))
    with open(RUN / "results.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    log("end", rid, rec["status"], "wall", rec.get("wall_s"), "solved", f"{rec['solved']}/{rec['total']}",
        "public", rec["public_ok"], "infra_error", rec["infra_error"])
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--order", default="pi,iii,iii,pi,pi,iii")
    ap.add_argument("--cond", default="L1")
    ap.add_argument("--issues", default=",".join(build_long.ISSUES))
    ap.add_argument("--cap-min", type=float, default=90)
    ap.add_argument("--stop-after", help="local ISO time after which no new run starts")
    ap.add_argument("--hard-stop", help="local ISO time at which a running run is cut (cut_by_window: true)")
    ap.add_argument("--min-battery", type=int, default=25, help="on battery below this level, wait before a new run")
    ap.add_argument("--kill-at", type=int, help="F1: kill the harness at this generation request")
    ap.add_argument("--down-at", type=int, help="F2: the model answers 503 for 60 s from this request on")
    a = ap.parse_args()
    limit = datetime.fromisoformat(a.stop_after) if a.stop_after else datetime.max
    hard = datetime.fromisoformat(a.hard_stop) if a.hard_stop else None
    todo, reps, retried = a.order.split(","), {}, False
    failed = []
    while todo:
        while (m := machine()) and not m["on_ac"] and (m["battery_pct"] or 100) < a.min_battery and datetime.now() < limit:
            log("waiting for power, battery", m["battery_pct"])
            time.sleep(120)
        if datetime.now() >= limit:
            log("time limit reached, not started:", ",".join(todo))
            break
        h = todo.pop(0)
        reps[h] = reps.get(h, 0) + 1
        rec = one(h, a.cond, reps[h], a.issues.split(","), a.cap_min * 60, a.kill_at, a.down_at, hard)
        if rec["infra_error"]:
            failed.append(h)
        if not todo and failed and not retried:
            todo, retried = failed, True
            log("repeating runs with an engine failure:", ",".join(todo))
        time.sleep(10)
    log("ALLDONE")


if __name__ == "__main__":
    main()
