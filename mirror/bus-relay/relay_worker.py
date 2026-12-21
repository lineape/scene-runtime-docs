"""Zero-dollar relay worker for a LAN/tailnet host: claims queued requests, runs the
sealed harness v2 (dry_run mock or live against the LAN inference router), returns receipts.

The worker reads key material only from env vars or 0600 files on the LAN host named by
the request's key_ref; key values are never written to requests, responses or logs. Live
requests are refused unless the worker is started with --allow-live.

Run on the LAN host:
  python3 -O -W error relay_worker.py --root <relay-dir> --harness-dir <harness-v2-dir> --once
  python3 -O -W error relay_worker.py --root <relay-dir> --harness-dir <harness-v2-dir> \
      --loop --interval 5 --max-jobs 20 --allow-live
Self-test (offline, stub harness): python3 -O -W error relay_worker.py --self-test
"""
import json
import os
import socket
import subprocess
import sys
import time

import relay_queue as rq

DEFAULT_HARNESS_DIR = os.environ.get("T1C_STRATA_HARNESS_DIR") or ("/" + "work/context/upstairs-bundles/t1c-strata-harness-v2")
SWEEP_SCRIPT = "prefill_cache_sweep_v2.py"
TRIAGE_SCRIPT = "triage_v2.py"
PROBE_SCRIPT = "router_probe.py"
DEFAULT_LAN_ADDRESS = "192.0.2.10"
HERE = os.path.dirname(os.path.abspath(__file__))


class WorkerRefused(ValueError):
    pass


def _key_and_ca_args(request):
    args = []
    ref = request.get("key_ref")
    if ref:
        if "key_env" in ref:
            args += ["--key-env", ref["key_env"]]
        elif "key_file" in ref:
            args += ["--key-file", ref["key_file"]]
    if request.get("ca_file"):
        args += ["--ca-file", request["ca_file"]]
    return args


def build_commands(request, artifacts_dir, allow_live=False, python_bin="python3", harness_dir=None):
    errors = rq.validate_request(request)
    if errors:
        raise WorkerRefused("invalid request: " + "; ".join(errors))
    harness_dir = harness_dir or DEFAULT_HARNESS_DIR
    kind = request["kind"]
    mode = request["mode"]
    args = request["args"]
    base = [python_bin, "-O", "-W", "error"]
    key_ca = _key_and_ca_args(request)
    if kind == "sweep":
        script = os.path.join(harness_dir, SWEEP_SCRIPT)
        if mode == "dry_run":
            return [{"label": "sweep:dry_run", "cwd": harness_dir, "argv": base + [script, "--dry-run", "--outdir", artifacts_dir]}]
        if not allow_live:
            raise WorkerRefused("LIVE_REFUSED: worker started without --allow-live")
        nodes = args.get("nodes") or list(rq.FLEET_NODES)
        mt = str(args.get("max_tokens", 24))
        cmds = []
        for node in nodes:
            outdir = os.path.join(artifacts_dir, node)
            argv = base + [script, "--endpoint", args["endpoint"], "--model", args["model"], "--allow-live", "--node", node, "--max-tokens", mt, "--outdir", outdir] + key_ca
            cmds.append({"label": "sweep:live:" + node, "cwd": harness_dir, "argv": argv})
        return cmds
    if kind == "triage":
        script = os.path.join(harness_dir, TRIAGE_SCRIPT)
        if mode == "dry_run":
            return [{"label": "triage:dry_run", "cwd": harness_dir, "argv": base + [script, "--dry-run", "--outdir", artifacts_dir]}]
        if not allow_live:
            raise WorkerRefused("LIVE_REFUSED: worker started without --allow-live")
        argv = base + [script, "--endpoint", args["endpoint"], "--question", args["question"], "--allow-live", "--outdir", artifacts_dir] + key_ca
        return [{"label": "triage:live", "cwd": harness_dir, "argv": argv}]
    if kind == "probe":
        if not allow_live:
            raise WorkerRefused("LIVE_REFUSED: worker started without --allow-live")
        host = args["host"]
        connect_host = DEFAULT_LAN_ADDRESS if host == "router.example.invalid" else host
        argv = base + [os.path.join(HERE, PROBE_SCRIPT), "--sni", args.get("sni", "router.example.invalid"), "--connect-host", connect_host, "--port", str(args.get("port", 8443)), "--path", args.get("path", "/v1/models")] + key_ca
        return [{"label": "probe", "cwd": HERE, "argv": argv}]
    raise WorkerRefused("unknown kind: " + str(kind))


def _sha256_tree(root):
    out = []
    if not os.path.isdir(root):
        return out
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            out.append({"path": rel, "bytes": os.path.getsize(full), "sha256": rq.sha256_file(full)})
    return out


def _tail(text, limit=800):
    text = text or ""
    return text[-limit:]


class Worker:
    def __init__(self, root, harness_dir=None, allow_live=False, timeout=120, python_bin="python3", host_label=None):
        self.root = root
        self.harness_dir = harness_dir or DEFAULT_HARNESS_DIR
        self.allow_live = allow_live
        self.timeout = timeout
        self.python_bin = python_bin
        self.host_label = host_label or socket.gethostname()
        rq.ensure_layout(root)

    def log(self, row):
        path = os.path.join(self.root, "logs", "worker.log")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    def execute(self, request, artifacts_dir):
        started = rq.now_utc()
        t0 = time.monotonic()
        os.makedirs(artifacts_dir, exist_ok=True)
        response = {
            "schema_version": rq.SCHEMA_VERSION,
            "req_id": request.get("req_id"),
            "kind": request.get("kind"),
            "mode": request.get("mode"),
            "worker_host": self.host_label,
            "started_utc": started,
            "finished_utc": None,
            "elapsed_ms": None,
            "status": "error",
            "exit_code": None,
            "commands": [],
            "artifacts": [],
            "cost_usd": 0.0,
            "error": None,
        }
        try:
            cmds = build_commands(request, artifacts_dir, allow_live=self.allow_live, python_bin=self.python_bin, harness_dir=self.harness_dir)
        except WorkerRefused as exc:
            response["error"] = str(exc)
            response["finished_utc"] = rq.now_utc()
            response["elapsed_ms"] = int((time.monotonic() - t0) * 1000)
            return response
        last_exit = 0
        for cmd in cmds:
            try:
                proc = subprocess.run(cmd["argv"], cwd=cmd["cwd"], capture_output=True, text=True, timeout=self.timeout)
                exit_code = proc.returncode
                stdout = proc.stdout or ""
                stderr = proc.stderr or ""
            except subprocess.TimeoutExpired:
                exit_code = 124
                stdout = ""
                stderr = "timeout after %ss" % self.timeout
            except OSError as exc:
                exit_code = 127
                stdout = ""
                stderr = type(exc).__name__ + ": " + str(exc)[:200]
            parsed = None
            lines = [ln for ln in stdout.splitlines() if ln.strip()]
            if lines:
                try:
                    parsed = json.loads(lines[-1])
                except ValueError:
                    parsed = None
            response["commands"].append({
                "label": cmd["label"],
                "exit_code": exit_code,
                "stdout_json": parsed,
                "stdout_tail": _tail(stdout),
                "stderr_tail": _tail(stderr),
            })
            if exit_code != 0:
                last_exit = exit_code
                response["error"] = cmd["label"] + " exited " + str(exit_code)
                break
        response["exit_code"] = last_exit
        response["status"] = "ok" if last_exit == 0 else "error"
        response["artifacts"] = _sha256_tree(artifacts_dir)
        response["finished_utc"] = rq.now_utc()
        response["elapsed_ms"] = int((time.monotonic() - t0) * 1000)
        return response

    def run_once(self):
        claimed = rq.claim_next(self.root)
        if claimed is None:
            return None
        path, request = claimed
        req_id = request.get("req_id") or os.path.basename(path)[:-5]
        stage = os.path.join(self.root, "work", req_id)
        if os.path.isdir(stage):
            import shutil
            shutil.rmtree(stage)
        response = self.execute(request, stage)
        if response.get("status") == "ok":
            rq.complete(self.root, req_id, response, artifacts_src=stage)
        else:
            rq._copy_artifacts(stage, rq.artifacts_dir(self.root, req_id))
            rq.fail(self.root, req_id, response)
        if os.path.isdir(stage):
            import shutil
            shutil.rmtree(stage)
        self.log({
            "ts": rq.now_utc(),
            "req_id": req_id,
            "kind": request.get("kind"),
            "mode": request.get("mode"),
            "status": response.get("status"),
            "elapsed_ms": response.get("elapsed_ms"),
            "worker_host": self.host_label,
            "error": response.get("error"),
        })
        return response

    def run_loop(self, max_jobs=20, interval=5.0):
        done = 0
        while done < max_jobs:
            res = self.run_once()
            if res is None:
                break
            done += 1
            if done < max_jobs and interval > 0:
                time.sleep(interval)
        return done


def _write_stub(path, body):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)


def self_test():
    import tempfile
    passed = 0
    total = 0

    def check(name, cond):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        else:
            print("FAIL " + name)

    def req(**over):
        base = {
            "schema_version": 1,
            "req_id": "sweep-dry-0001",
            "created_utc": "2026-12-21T05:30:00Z",
            "requester": "downstairs-priorities",
            "kind": "sweep",
            "mode": "dry_run",
            "args": {"endpoint": "https://router.example.invalid:8443", "model": "local", "nodes": None, "max_tokens": 24},
            "cost_cap_usd": 0.0,
        }
        base.update(over)
        return base

    with tempfile.TemporaryDirectory() as td:
        hdir = os.path.join(td, "harness")
        os.makedirs(hdir)
        stub = (
            "import json, os, sys\n"
            "argv = sys.argv[1:]\n"
            "outdir = argv[argv.index('--outdir') + 1] if '--outdir' in argv else None\n"
            "if outdir:\n"
            "    os.makedirs(outdir, exist_ok=True)\n"
            "    with open(os.path.join(outdir, 'dryrun_receipts.jsonl'), 'w', encoding='utf-8') as fh:\n"
            "        fh.write(json.dumps({'synthetic': True}) + '\\n')\n"
            "print(json.dumps({'synthetic': '--dry-run' in argv, 'receipts': 1}))\n"
        )
        _write_stub(os.path.join(hdir, SWEEP_SCRIPT), stub)
        _write_stub(os.path.join(hdir, TRIAGE_SCRIPT), stub)
        art = os.path.join(td, "art")

        cmds = build_commands(req(), art, allow_live=False, harness_dir=hdir)
        check("sweep dry_run builds one command", len(cmds) == 1 and "--dry-run" in cmds[0]["argv"] and os.path.join(hdir, SWEEP_SCRIPT) in cmds[0]["argv"])
        check("sweep dry_run command has -O -W error", cmds[0]["argv"][1:4] == ["-O", "-W", "error"])

        live = req(mode="live", key_ref={"key_env": "T1C_STRATA_KEY"}, ca_file="/etc/ssl/certs/lan-ca.crt")
        refused = False
        try:
            build_commands(live, art, allow_live=False, harness_dir=hdir)
        except WorkerRefused as exc:
            refused = "LIVE_REFUSED" in str(exc)
        check("live refused without allow_live", refused)
        live2 = req(req_id="sweep-live-0001", mode="live", key_ref={"key_env": "T1C_STRATA_KEY"}, ca_file="/etc/ssl/certs/lan-ca.crt", args={"endpoint": "https://router.example.invalid:8443", "model": "local", "nodes": ["kermit-3080", "desktop-5060"], "max_tokens": 16})
        cmds = build_commands(live2, art, allow_live=True, harness_dir=hdir)
        check("live sweep builds one command per node", len(cmds) == 2 and cmds[0]["argv"].count("--node") == 1 and "kermit-3080" in cmds[0]["argv"] and "desktop-5060" in cmds[1]["argv"])
        check("live sweep passes endpoint/model/allow-live", "--endpoint" in cmds[0]["argv"] and "https://router.example.invalid:8443" in cmds[0]["argv"] and "--model" in cmds[0]["argv"] and "--allow-live" in cmds[0]["argv"])
        check("live sweep passes key-env name only", cmds[0]["argv"][cmds[0]["argv"].index("--key-env") + 1] == "T1C_STRATA_KEY" and "--ca-file" in cmds[0]["argv"])
        live_kf = req(mode="live", key_ref={"key_file": "/etc/strata/router-client.key"}, args={"endpoint": "https://router.example.invalid:8443", "model": "local", "nodes": ["beast-6900"]})
        cmds_kf = build_commands(live_kf, art, allow_live=True, harness_dir=hdir)
        check("live sweep passes key-file path ref", cmds_kf[0]["argv"][cmds_kf[0]["argv"].index("--key-file") + 1] == "/etc/strata/router-client.key")

        tri = req(req_id="triage-dry-0001", kind="triage", args={"endpoint": "https://router.example.invalid:8443", "question": "Does the scene parse as valid JSON?", "max_tokens": 8})
        cmds = build_commands(tri, art, allow_live=False, harness_dir=hdir)
        check("triage dry_run builds one command", len(cmds) == 1 and "--dry-run" in cmds[0]["argv"] and os.path.join(hdir, TRIAGE_SCRIPT) in cmds[0]["argv"])
        tri_live = req(req_id="triage-live-0001", kind="triage", mode="live", key_env=None, key_ref={"key_env": "T1C_STRATA_KEY"}, args={"endpoint": "https://router.example.invalid:8443", "question": "Does the scene parse as valid JSON?", "max_tokens": 8})
        tri_live.pop("key_env", None)
        cmds = build_commands(tri_live, art, allow_live=True, harness_dir=hdir)
        check("triage live builds question command", len(cmds) == 1 and "--question" in cmds[0]["argv"] and "--allow-live" in cmds[0]["argv"] and "--key-env" in cmds[0]["argv"])

        probe = req(req_id="probe-0001", kind="probe", mode="live", key_ref={"key_env": "T1C_STRATA_KEY"}, args={"host": "router.example.invalid", "port": 8443, "sni": "router.example.invalid", "path": "/v1/models"})
        cmds = build_commands(probe, art, allow_live=True, harness_dir=hdir)
        check("probe builds router_probe command with LAN connect host", len(cmds) == 1 and cmds[0]["argv"][4].endswith("router_probe.py") and "--connect-host" in cmds[0]["argv"] and "192.0.2.10" in cmds[0]["argv"])

        bad = req()
        bad["args"] = {"endpoint": "https://api.example.com:443", "model": "local"}
        badref = False
        try:
            build_commands(bad, art, allow_live=False, harness_dir=hdir)
        except WorkerRefused:
            badref = True
        check("invalid endpoint refused at command build", badref)

        root = os.path.join(td, "relay")
        w = Worker(root, harness_dir=hdir, allow_live=False, timeout=30, python_bin="python3", host_label="test-host")
        check("run_once empty returns None", w.run_once() is None)
        rq.enqueue(root, req())
        res = w.run_once()
        check("sweep dry_run completes ok", res is not None and res["status"] == "ok" and res["exit_code"] == 0)
        check("response written and queue drained", rq.status(root)["responses"] == ["sweep-dry-0001"] and rq.status(root)["queue"] == [])
        check("artifacts copied with sha256", len(res["artifacts"]) == 1 and len(res["artifacts"][0]["sha256"]) == 64 and os.path.exists(os.path.join(root, "artifacts", "sweep-dry-0001", "dryrun_receipts.jsonl")))
        check("stdout JSON captured", res["commands"][0]["stdout_json"]["synthetic"] is True)
        rq.enqueue(root, tri)
        res = w.run_once()
        check("triage dry_run completes ok", res is not None and res["status"] == "ok" and res["req_id"] == "triage-dry-0001")
        rq.enqueue(root, live2)
        res = w.run_once()
        check("live request refused by non-live worker", res is not None and res["status"] == "error" and "LIVE_REFUSED" in (res["error"] or "") and "sweep-live-0001" in rq.status(root)["deadletter"])
        with open(os.path.join(root, "logs", "worker.log"), "r", encoding="utf-8") as fh:
            log_text = fh.read()
        check("worker log records three runs", len([ln for ln in log_text.splitlines() if ln.strip()]) == 3)
        allowed_log_keys = {"ts", "req_id", "kind", "mode", "status", "elapsed_ms", "worker_host", "error"}
        log_rows = [json.loads(ln) for ln in log_text.splitlines() if ln.strip()]
        check("worker log carries only non-secret fields", all(set(row.keys()) <= allowed_log_keys for row in log_rows) and "T1C_STRATA_KEY" not in log_text)
        check("completed inflight markers cleared", rq.status(root)["inflight"] == [])

    print("relay_worker.py self-test %d/%d" % (passed, total))
    return 0 if passed == total else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    def opt(name, default=None):
        if name in argv:
            i = argv.index(name)
            if i + 1 < len(argv):
                return argv[i + 1]
        return default
    root = opt("--root", rq.DEFAULT_ROOT)
    harness_dir = opt("--harness-dir", DEFAULT_HARNESS_DIR)
    timeout = float(opt("--timeout", "120"))
    allow_live = "--allow-live" in argv
    interval = float(opt("--interval", "5"))
    max_jobs = int(opt("--max-jobs", "1" if "--once" in argv else "20"))
    worker = Worker(root, harness_dir=harness_dir, allow_live=allow_live, timeout=timeout)
    if "--loop" in argv:
        done = worker.run_loop(max_jobs=max_jobs, interval=interval)
        print(json.dumps({"loop": True, "jobs": done, "allow_live": allow_live, "root": root}, sort_keys=True))
        return 0
    res = worker.run_once()
    print(json.dumps({"processed": res is not None, "status": res.get("status") if res else None, "req_id": res.get("req_id") if res else None, "allow_live": allow_live, "root": root}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
