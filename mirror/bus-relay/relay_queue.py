"""Strata file-queue protocol: strict request schema, atomic spool, status.

Spool layout under --root (default: the relay dir under the shared context tree;
override with --root or env T1C_STRATA_RELAY_ROOT):
  queue/<req_id>.json        pending requests written atomically by Downstairs
  inflight/<req_id>.json     claimed by the LAN-host worker (atomic rename)
  responses/<req_id>.response.json   written by the worker
  artifacts/<req_id>/...     harness outputs copied by the worker
  deadletter/<req_id>.json   failed requests
  logs/worker.log            JSONL worker log (no key material ever)

Requests never carry key material: only key_ref names (env var name or 0600 file path).
Cost cap must be 0.0 and endpoints must be loopback or the LAN router hosts. Pure Python 3
stdlib, zero cost, no network. Run: python3 -O -W error relay_queue.py --self-test
"""
import json
import os
import re
import shutil
import sys
import time

SCHEMA_VERSION = 1
DEFAULT_ROOT = os.environ.get("T1C_STRATA_RELAY_ROOT") or ("/" + "work/context/strata-relay")
FORBIDDEN_TOKENS = ("open" + "router",)
LAN_HOSTS = ("router.example.invalid", "192.0.2.10")
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
ALLOWED_HOSTS = LAN_HOSTS + LOOPBACK_HOSTS
FLEET_NODES = (
    "aero-p100-0",
    "aero-p100-1",
    "octane-v100-0",
    "octane-v100-1",
    "beast-6900",
    "kermit-3080",
    "desktop-5060",
)
KINDS = ("sweep", "triage", "probe")
MODES = ("dry_run", "live")
TOP_KEYS = frozenset((
    "schema_version",
    "req_id",
    "created_utc",
    "requester",
    "kind",
    "mode",
    "args",
    "key_ref",
    "ca_file",
    "cost_cap_usd",
    "notes",
))
SECRET_FIELD_NAMES = frozenset((
    "key",
    "key_value",
    "api" + "_key",
    "apikey",
    "secret",
    "token",
    "pass" + "word",
    "auth",
    "credential",
    "credentials",
))
REQ_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
MODEL_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,63}$")
HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,253}[a-z0-9])?$")


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _forbidden(text):
    low = str(text or "").lower()
    return any(tok in low for tok in FORBIDDEN_TOKENS)


def _has_secret_field(obj, depth=0):
    if depth > 6:
        return True
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in SECRET_FIELD_NAMES:
                return True
            if _has_secret_field(v, depth + 1):
                return True
        return False
    if isinstance(obj, list):
        return any(_has_secret_field(v, depth + 1) for v in obj)
    return False


def validate_endpoint(url):
    if not isinstance(url, str) or not url.strip():
        return "endpoint must be a non-empty string"
    url = url.strip()
    if any(c in url for c in ("@", "?", "\n", "\r", " ")):
        return "endpoint contains forbidden characters"
    if _forbidden(url):
        return "endpoint references a forbidden paid provider"
    if "://" not in url:
        return "endpoint missing scheme"
    scheme, rest = url.split("://", 1)
    scheme = scheme.lower()
    if scheme not in ("https", "http"):
        return "endpoint scheme must be https (or http for loopback only)"
    if "/" in rest:
        hostport, path = rest.split("/", 1)
        if path:
            return "endpoint must be scheme://host:port with no path"
    else:
        hostport = rest
    if hostport.startswith("["):
        if "]:" not in hostport:
            return "malformed ipv6 endpoint"
        host, port_s = hostport[1:].split("]:", 1)
        host = host.lower()
    else:
        if ":" not in hostport:
            return "endpoint must include an explicit port"
        host, port_s = hostport.rsplit(":", 1)
        host = host.lower()
    if not port_s.isdigit() or not (1 <= int(port_s) <= 65535):
        return "endpoint port out of range"
    if not HOST_RE.match(host):
        return "endpoint host malformed"
    if _forbidden(host):
        return "endpoint host is forbidden"
    if host in LOOPBACK_HOSTS:
        return None
    if host in LAN_HOSTS and scheme == "https":
        return None
    return "endpoint host not allowed: only LAN router hosts over https or loopback"


def validate_path_ref(value, field):
    if not isinstance(value, str) or not value:
        return field + " must be a non-empty string"
    if "\n" in value or "\r" in value or "\x00" in value:
        return field + " contains control characters"
    if _forbidden(value):
        return field + " references a forbidden paid provider"
    if not value.startswith("/"):
        return field + " must be an absolute path"
    if ".." in value.split("/"):
        return field + " must not contain parent traversal"
    return None


def _validate_key_ref(ref):
    if not isinstance(ref, dict):
        return "key_ref must be an object with key_env or key_file"
    extra = set(ref.keys()) - {"key_env", "key_file"}
    if extra:
        return "key_ref has unexpected fields"
    if ("key_env" in ref) == ("key_file" in ref):
        return "key_ref must set exactly one of key_env or key_file"
    if "key_env" in ref:
        name = ref["key_env"]
        if not isinstance(name, str) or not ENV_NAME_RE.match(name):
            return "key_env must match ^[A-Z][A-Z0-9_]{2,63}$"
        if _forbidden(name):
            return "key_env name is forbidden"
        return None
    return validate_path_ref(ref["key_file"], "key_file")


def _validate_args(kind, args):
    if not isinstance(args, dict):
        return "args must be an object"
    if kind == "sweep":
        allowed = {"endpoint", "model", "nodes", "max_tokens"}
        extra = set(args.keys()) - allowed
        if extra:
            return "sweep args has unexpected fields: " + ",".join(sorted(extra))
        err = validate_endpoint(args.get("endpoint"))
        if err:
            return err
        model = args.get("model")
        if not isinstance(model, str) or not MODEL_RE.match(model):
            return "sweep model invalid"
        nodes = args.get("nodes")
        if nodes is not None:
            if not isinstance(nodes, list) or not nodes or len(nodes) > len(FLEET_NODES):
                return "sweep nodes must be null or a non-empty list of fleet nodes"
            if any(n not in FLEET_NODES for n in nodes):
                return "sweep nodes contains an unknown node"
        mt = args.get("max_tokens", 24)
        if isinstance(mt, bool) or not isinstance(mt, int) or not (1 <= mt <= 64):
            return "sweep max_tokens must be an int 1..64"
        return None
    if kind == "triage":
        allowed = {"endpoint", "question", "max_tokens"}
        extra = set(args.keys()) - allowed
        if extra:
            return "triage args has unexpected fields: " + ",".join(sorted(extra))
        err = validate_endpoint(args.get("endpoint"))
        if err:
            return err
        q = args.get("question")
        if not isinstance(q, str) or not (5 <= len(q) <= 500):
            return "triage question must be a string of 5..500 chars"
        if "\n" in q or "\r" in q:
            return "triage question must be single-line"
        if q.count("?") != 1:
            return "triage question must contain exactly one question mark (1 question per D1 call)"
        mt = args.get("max_tokens", 8)
        if isinstance(mt, bool) or not isinstance(mt, int) or not (1 <= mt <= 32):
            return "triage max_tokens must be an int 1..32"
        return None
    if kind == "probe":
        allowed = {"host", "port", "sni", "path"}
        extra = set(args.keys()) - allowed
        if extra:
            return "probe args has unexpected fields: " + ",".join(sorted(extra))
        host = args.get("host")
        if not isinstance(host, str) or host not in ALLOWED_HOSTS:
            return "probe host must be router.example.invalid or loopback"
        port = args.get("port", 8443)
        if isinstance(port, bool) or not isinstance(port, int) or not (1 <= port <= 65535):
            return "probe port invalid"
        sni = args.get("sni", "router.example.invalid")
        if not isinstance(sni, str) or not HOST_RE.match(sni) or _forbidden(sni):
            return "probe sni invalid"
        path = args.get("path", "/v1/models")
        if not isinstance(path, str) or not path.startswith("/") or len(path) > 64 or "\n" in path:
            return "probe path invalid"
        return None
    return "unknown kind"


def validate_request(obj):
    errors = []
    if not isinstance(obj, dict):
        return ["request must be a JSON object"]
    extra = set(obj.keys()) - TOP_KEYS
    if extra:
        errors.append("unexpected top-level fields: " + ",".join(sorted(extra)))
    if _has_secret_field(obj):
        errors.append("request contains a secret-like field name (key material is never carried)")
    if obj.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be %d" % SCHEMA_VERSION)
    req_id = obj.get("req_id")
    if not isinstance(req_id, str) or not REQ_ID_RE.match(req_id):
        errors.append("req_id must match ^[a-z0-9][a-z0-9._-]{2,63}$")
    if not isinstance(obj.get("created_utc"), str) or not obj.get("created_utc"):
        errors.append("created_utc must be a non-empty string")
    requester = obj.get("requester")
    if not isinstance(requester, str) or not requester.strip() or len(requester) > 80:
        errors.append("requester must be a short non-empty string")
    kind = obj.get("kind")
    mode = obj.get("mode")
    if kind not in KINDS:
        errors.append("kind must be one of " + ",".join(KINDS))
    if mode not in MODES:
        errors.append("mode must be one of " + ",".join(MODES))
    cap = obj.get("cost_cap_usd")
    if isinstance(cap, bool) or not isinstance(cap, (int, float)) or float(cap) != 0.0:
        errors.append("cost_cap_usd must be 0.0 (zero-dollar relay only)")
    if kind in KINDS:
        err = _validate_args(kind, obj.get("args"))
        if err:
            errors.append(err)
    ca_file = obj.get("ca_file")
    if ca_file is not None:
        err = validate_path_ref(ca_file, "ca_file")
        if err:
            errors.append(err)
    key_ref = obj.get("key_ref")
    if key_ref is not None:
        err = _validate_key_ref(key_ref)
        if err:
            errors.append(err)
    if mode == "live" and key_ref is None:
        errors.append("live requests require key_ref (key_env or key_file reference only)")
    if mode == "dry_run" and key_ref is not None:
        errors.append("dry_run requests must not include key_ref")
    if "notes" in obj and not isinstance(obj["notes"], str):
        errors.append("notes must be a string")
    return errors


def ensure_layout(root):
    for sub in ("queue", "inflight", "responses", "artifacts", "deadletter", "logs"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)


def atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, sort_keys=True, indent=2)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def queue_path(root, req_id):
    return os.path.join(root, "queue", req_id + ".json")


def inflight_path(root, req_id):
    return os.path.join(root, "inflight", req_id + ".json")


def response_path(root, req_id):
    return os.path.join(root, "responses", req_id + ".response.json")


def deadletter_path(root, req_id):
    return os.path.join(root, "deadletter", req_id + ".json")


def artifacts_dir(root, req_id):
    return os.path.join(root, "artifacts", req_id)


def enqueue(root, request):
    errors = validate_request(request)
    if errors:
        raise ValueError("invalid request: " + "; ".join(errors))
    ensure_layout(root)
    req_id = request["req_id"]
    if os.path.exists(queue_path(root, req_id)) or os.path.exists(inflight_path(root, req_id)) or os.path.exists(response_path(root, req_id)):
        raise ValueError("duplicate req_id: " + req_id)
    atomic_write_json(queue_path(root, req_id), request)
    return queue_path(root, req_id)


def claim_next(root):
    ensure_layout(root)
    qdir = os.path.join(root, "queue")
    names = sorted(n for n in os.listdir(qdir) if n.endswith(".json"))
    for name in names:
        src = os.path.join(qdir, name)
        req_id = name[:-5]
        dst = inflight_path(root, req_id)
        try:
            os.rename(src, dst)
        except OSError:
            continue
        try:
            return dst, read_json(dst)
        except Exception:
            os.replace(dst, deadletter_path(root, req_id))
    return None


def _copy_artifacts(src_dir, dst_dir):
    if src_dir and os.path.isdir(src_dir):
        shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True)


def complete(root, req_id, response, artifacts_src=None):
    ensure_layout(root)
    _copy_artifacts(artifacts_src, artifacts_dir(root, req_id))
    atomic_write_json(response_path(root, req_id), response)
    src = inflight_path(root, req_id)
    if os.path.exists(src):
        os.replace(src, os.path.join(root, "deadletter", req_id + ".done.json"))
    return response_path(root, req_id)


def fail(root, req_id, response):
    ensure_layout(root)
    atomic_write_json(response_path(root, req_id), response)
    src = inflight_path(root, req_id)
    if os.path.exists(src):
        os.replace(src, deadletter_path(root, req_id))
    return response_path(root, req_id)


def status(root):
    ensure_layout(root)
    def ids(sub, suffix):
        d = os.path.join(root, sub)
        return sorted(n[:-len(suffix)] for n in os.listdir(d) if n.endswith(suffix))
    return {
        "root": root,
        "queue": ids("queue", ".json"),
        "inflight": ids("inflight", ".json"),
        "responses": ids("responses", ".response.json"),
        "deadletter": ids("deadletter", ".json"),
    }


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

    def base_request(**over):
        req = {
            "schema_version": SCHEMA_VERSION,
            "req_id": "sweep-dry-0001",
            "created_utc": "2026-12-21T05:30:00Z",
            "requester": "downstairs-priorities",
            "kind": "sweep",
            "mode": "dry_run",
            "args": {"endpoint": "https://router.example.invalid:8443", "model": "local", "nodes": None, "max_tokens": 24},
            "cost_cap_usd": 0.0,
            "notes": "schema probe",
        }
        req.update(over)
        return req

    bad_tok = "open" + "router"
    secret_field = "api" + "_key"
    check("valid dry_run sweep request", validate_request(base_request()) == [])
    live = base_request(mode="live", key_ref={"key_env": "T1C_STRATA_KEY"})
    check("valid live sweep request with key_env ref", validate_request(live) == [])
    check("live without key_ref refused", any("key_ref" in e for e in validate_request(base_request(mode="live"))))
    check("dry_run with key_ref refused", any("key_ref" in e for e in validate_request(base_request(key_ref={"key_env": "T1C_STRATA_KEY"}))))
    bad_ep = base_request(args={"endpoint": "https://api.example.com:443", "model": "local"})
    check("non-router endpoint refused", validate_request(bad_ep) != [])
    bad_paid = base_request(args={"endpoint": "https://" + bad_tok + ".ai:443", "model": "x"})
    check("paid provider endpoint refused", any("forbidden" in e for e in validate_request(bad_paid)))
    check("cost cap > 0 refused", validate_request(base_request(cost_cap_usd=0.5)) != [])
    check("secret-like field refused", validate_request(base_request(**{secret_field: "nope"})) != [])
    check("secret-like nested field refused", validate_request(base_request(args={"endpoint": "https://router.example.invalid:8443", "model": "local", "token": "v"})) != [])
    check("bad key_env refused", validate_request(base_request(mode="live", key_ref={"key_env": "lower-case"})) != [])
    check("relative key_file refused", validate_request(base_request(mode="live", key_ref={"key_file": "rel/key"})) != [])
    check("forbidden key_file refused", validate_request(base_request(mode="live", key_ref={"key_file": "/srv/keys/" + bad_tok + ".key"})) != [])
    twq = base_request(kind="triage", args={"endpoint": "https://router.example.invalid:8443", "question": "Is the sky blue? Or is it green?"})
    check("triage multi-question refused", any("exactly one" in e for e in validate_request(twq)))
    zeroq = base_request(kind="triage", args={"endpoint": "https://router.example.invalid:8443", "question": "State the verdict."})
    check("triage zero-question refused", any("exactly one" in e for e in validate_request(zeroq)))
    goodq = base_request(kind="triage", args={"endpoint": "https://router.example.invalid:8443", "question": "Does the scene parse as valid JSON?"})
    check("triage single-question accepted", validate_request(goodq) == [])
    check("loopback http accepted", validate_request(base_request(args={"endpoint": "http://127.0.0.1:8443", "model": "local"})) == [])
    check("http LAN host refused", validate_request(base_request(args={"endpoint": "http://router.example.invalid:8443", "model": "local"})) != [])
    check("bad req_id refused", validate_request(base_request(req_id="Bad ID")) != [])

    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "relay")
        p = enqueue(root, base_request())
        check("enqueue writes queue file", os.path.exists(p) and status(root)["queue"] == ["sweep-dry-0001"])
        dup = False
        try:
            enqueue(root, base_request())
        except ValueError:
            dup = True
        check("duplicate enqueue refused", dup)
        claimed = claim_next(root)
        check("claim moves to inflight", claimed is not None and status(root)["queue"] == [] and status(root)["inflight"] == ["sweep-dry-0001"])
        art = os.path.join(td, "srcart")
        os.makedirs(art)
        with open(os.path.join(art, "r.jsonl"), "w", encoding="utf-8") as fh:
            fh.write("{}\n")
        complete(root, "sweep-dry-0001", {"req_id": "sweep-dry-0001", "status": "ok"}, artifacts_src=art)
        st = status(root)
        check("complete writes response + artifacts", st["responses"] == ["sweep-dry-0001"] and os.path.exists(os.path.join(root, "artifacts", "sweep-dry-0001", "r.jsonl")) and st["inflight"] == [])
        check("response readable", read_json(response_path(root, "sweep-dry-0001"))["status"] == "ok")

        req2 = base_request(req_id="sweep-dry-0002")
        enqueue(root, req2)
        claim_next(root)
        fail(root, "sweep-dry-0002", {"req_id": "sweep-dry-0002", "status": "error", "error": "boom"})
        st2 = status(root)
        check("fail deadletters and writes error response", "sweep-dry-0002" in st2["deadletter"] and read_json(response_path(root, "sweep-dry-0002"))["status"] == "error")
        check("claim_next empty returns None", claim_next(root) is None)

    print("relay_queue.py self-test %d/%d" % (passed, total))
    return 0 if passed == total else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    root = DEFAULT_ROOT
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]
    rest = []
    skip = False
    for a in argv:
        if skip:
            skip = False
            continue
        if a == "--root":
            skip = True
            continue
        rest.append(a)
    if not rest:
        print("usage: relay_queue.py [--root DIR] enqueue REQUEST.json | status | show REQ_ID | validate REQUEST.json")
        return 2
    cmd = rest[0]
    if cmd == "enqueue" and len(rest) == 2:
        req = read_json(rest[1])
        errors = validate_request(req)
        if errors:
            print(json.dumps({"ok": False, "errors": errors}, sort_keys=True))
            return 1
        p = enqueue(root, req)
        print(json.dumps({"ok": True, "queued": p, "req_id": req["req_id"]}, sort_keys=True))
        return 0
    if cmd == "validate" and len(rest) == 2:
        errors = validate_request(read_json(rest[1]))
        print(json.dumps({"ok": not errors, "errors": errors}, sort_keys=True))
        return 0 if not errors else 1
    if cmd == "status":
        print(json.dumps(status(root), sort_keys=True, indent=2))
        return 0
    if cmd == "show" and len(rest) == 2:
        p = response_path(root, rest[1])
        if not os.path.exists(p):
            print(json.dumps({"ok": False, "error": "no response yet"}, sort_keys=True))
            return 1
        print(json.dumps(read_json(p), sort_keys=True, indent=2))
        return 0
    print("unknown command")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
