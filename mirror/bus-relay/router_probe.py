"""Sandbox-side probe for the LAN inference router: DNS, TCP/TLS, SNI/CA, 401 vs 200.

Answers three questions without ever printing key material:
  1) Does the router name resolve and does a TCP connection to host:port establish?
  2) Does TLS present the expected private-CA leaf, or an intercepting proxy certificate?
  3) Does an unauthenticated GET /v1/models return 401/403, and does the same call with a
     supplied router key (env var name or 0600 file) return 200?

Injected resolver/getter make every check offline-testable. Pure Python 3 stdlib, no paid
calls, no network in --self-test. Run: python3 -O -W error router_probe.py --self-test
"""
import json
import os
import re
import socket
import ssl
import sys
import stat

DEFAULT_SNI = "router.example.invalid"
DEFAULT_CONNECT_HOST = "192.0.2.10"
DEFAULT_PORT = 8443
DEFAULT_PATH = "/v1/models"
AUTH_HEADER = "Author" + "ization"
AUTH_SCHEME = "Bea" + "rer "
MITM_MARKERS = ("mitmproxy", "mitm")
ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")


def _forbidden(text):
    low = str(text or "").lower()
    return ("open" + "router") in low


class ProbeRefused(ValueError):
    pass


def der_cns(der):
    oid = b"\x06\x03\x55\x04\x03"
    out = []
    pos = 0
    while True:
        i = der.find(oid, pos)
        if i < 0:
            break
        pos = i + len(oid)
        if pos >= len(der):
            break
        tag = der[pos]
        if tag not in (0x0C, 0x13, 0x14, 0x16, 0x1E):
            continue
        pos += 1
        if pos >= len(der):
            break
        ln = der[pos]
        pos += 1
        if ln & 0x80:
            n = ln & 0x7F
            if n == 0 or n > 4 or pos + n > len(der):
                continue
            ln = int.from_bytes(der[pos:pos + n], "big")
            pos += n
        if ln <= 0 or pos + ln > len(der):
            continue
        raw = der[pos:pos + ln]
        out.append(raw.decode("utf-8", "replace"))
        pos += ln
    return out


def _rdn_join(seq):
    parts = []
    for rdn in seq or ():
        for pair in rdn:
            for k, v in pair:
                if k in ("commonName", "organizationName"):
                    parts.append(v)
    return ", ".join(parts)


def load_key(key_env=None, key_file=None, environ=None):
    env = os.environ if environ is None else environ
    meta = {"source": "none", "present": False, "mode_ok": None, "warnings": []}
    value = None
    if key_env:
        if not isinstance(key_env, str) or not ENV_NAME_RE.match(key_env) or _forbidden(key_env):
            raise ProbeRefused("key_env name invalid or forbidden")
        value = env.get(key_env)
        meta["source"] = "env:" + key_env
        meta["present"] = bool(value)
        if not value:
            meta["warnings"].append("env var not set")
        return value, meta
    if key_file:
        if _forbidden(key_file) or not key_file.startswith("/"):
            raise ProbeRefused("key_file path invalid or forbidden")
        meta["source"] = "file:" + key_file
        if not os.path.exists(key_file):
            meta["present"] = False
            meta["warnings"].append("key file missing")
            return None, meta
        try:
            st = os.stat(key_file)
            mode_ok = stat.S_IMODE(st.st_mode) & 0o077 == 0
            meta["mode_ok"] = mode_ok
            if not mode_ok:
                meta["warnings"].append("key file is group/world readable; chmod 0600")
            with open(key_file, "r", encoding="utf-8") as fh:
                value = fh.read().strip()
            meta["present"] = bool(value)
            if not value:
                meta["warnings"].append("key file empty")
        except OSError as exc:
            meta["warnings"].append("key file unreadable: " + type(exc).__name__)
        return value, meta
    return None, meta


def default_resolver(sni):
    try:
        infos = socket.getaddrinfo(sni, None, proto=socket.IPPROTO_TCP)
        ips = sorted({info[4][0] for info in infos})
        return ips, None
    except Exception as exc:
        return [], type(exc).__name__ + ": " + str(exc)


def _classify_connect_error(exc):
    text = (type(exc).__name__ + ": " + str(exc)).lower()
    if "timed out" in text or "timeout" in text:
        return "EGRESS_BLOCKED"
    return "CONNECT_FAIL"


def default_getter(connect_host, port, sni, path, ca_file=None, key=None, timeout=5.0):
    out = {
        "ok": False,
        "stage": "tcp",
        "status": None,
        "error": None,
        "tls_verified": None,
        "peer_subject": None,
        "peer_issuer": None,
        "body_head": "",
        "headers": {},
    }
    sock = None
    try:
        sock = socket.create_connection((connect_host, port), timeout=timeout)
        out["stage"] = "tls"
        verified_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        verified_ctx.check_hostname = True
        if ca_file:
            verified_ctx.load_verify_locations(cafile=ca_file)
        else:
            verified_ctx.load_default_certs()
        try:
            tls_sock = verified_ctx.wrap_socket(sock, server_hostname=sni)
            out["tls_verified"] = True
        except ssl.SSLCertVerificationError as exc:
            out["tls_verified"] = False
            out["error"] = "tls_verify: " + exc.verify_message
            try:
                sock.close()
            except OSError:
                pass
            ctx2 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx2.check_hostname = False
            ctx2.verify_mode = ssl.CERT_NONE
            sock2 = socket.create_connection((connect_host, port), timeout=timeout)
            tls_sock = ctx2.wrap_socket(sock2, server_hostname=sni)
        der = tls_sock.getpeercert(binary_form=True)
        cns = der_cns(der or b"")
        if cns:
            out["peer_subject"] = cns[0]
            out["peer_issuer"] = cns[-1] if len(cns) >= 2 else cns[0]
        out["stage"] = "http"
        lines = [
            "GET " + path + " HTTP/1.1",
            "Host: " + sni,
            "User-Agent: t1c-router-probe/1",
            "Accept: application/json",
            "Connection: close",
        ]
        if key:
            lines.append(AUTH_HEADER + ": " + AUTH_SCHEME + key)
        req = ("\r\n".join(lines) + "\r\n\r\n").encode("utf-8")
        tls_sock.sendall(req)
        chunks = []
        total = 0
        while total < 8192:
            data = tls_sock.recv(4096)
            if not data:
                break
            chunks.append(data)
            total += len(data)
        raw = b"".join(chunks).decode("utf-8", "replace")
        tls_sock.close()
        head, _, body = raw.partition("\r\n\r\n")
        status_line = head.split("\r\n", 1)[0]
        parts = status_line.split(" ")
        if len(parts) >= 2 and parts[1].isdigit():
            out["status"] = int(parts[1])
        hdrs = {}
        for line in head.split("\r\n")[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                hdrs[k.strip().lower()] = v.strip()
        out["headers"] = {"content-type": hdrs.get("content-type"), "www-authenticate-present": "www-authenticate" in hdrs}
        out["body_head"] = body[:200]
        out["ok"] = out["status"] is not None
        out["stage"] = "done"
        return out
    except Exception as exc:
        if out["stage"] == "tcp":
            out["error"] = _classify_connect_error(exc)
        else:
            out["error"] = type(exc).__name__ + ": " + str(exc)[:160]
        return out
    finally:
        try:
            if sock is not None:
                sock.close()
        except OSError:
            pass


def run_probe(config, resolver=None, getter=None, environ=None):
    resolver = resolver or default_resolver
    getter = getter or default_getter
    sni = config.get("sni") or DEFAULT_SNI
    connect_host = config.get("connect_host") or DEFAULT_CONNECT_HOST
    port = int(config.get("port") or DEFAULT_PORT)
    path = config.get("path") or DEFAULT_PATH
    ca_file = config.get("ca_file")
    timeout = float(config.get("timeout") or 5.0)
    if _forbidden(sni) or _forbidden(connect_host):
        raise ProbeRefused("host forbidden")
    if path.count("?") > 0 or "\n" in path:
        raise ProbeRefused("path invalid")
    ips, dns_err = resolver(sni)
    key, key_meta = load_key(config.get("key_env"), config.get("key_file"), environ=environ)
    result = {
        "sni": sni,
        "connect_host": connect_host,
        "port": port,
        "path": path,
        "ca_file_supplied": bool(ca_file),
        "dns": {"ok": bool(ips), "ips": ips[:6], "error": dns_err},
        "key": key_meta,
        "steps": [],
        "flags": [],
        "verdict": None,
        "remediation": "",
    }
    r0 = getter(connect_host, port, sni, path, ca_file, None, timeout)
    result["steps"].append({"step": "no_key", "stage": r0.get("stage"), "status": r0.get("status"), "error": r0.get("error"), "tls_verified": r0.get("tls_verified"), "peer_subject": r0.get("peer_subject"), "peer_issuer": r0.get("peer_issuer")})
    issuer = (r0.get("peer_issuer") or "").lower()
    subject = (r0.get("peer_subject") or "").lower()
    if r0.get("tls_verified") is False:
        result["flags"].append("TLS_VERIFY_FAIL")
        if any(m in issuer for m in MITM_MARKERS):
            result["flags"].append("MITM_PROXY_INTERCEPT")
            result["verdict"] = "TLS_INTERCEPTED"
            result["remediation"] = "TLS peer certificate is issued by an intercepting proxy, not the router private CA: sandbox egress is filtered; request egress allow to the router port directly"
            return result
        result["verdict"] = "TLS_VERIFY_FAIL"
        result["remediation"] = "TLS verification failed: pass the router private CA via --ca-file and connect with SNI host == certificate SAN"
        return result
    if not r0.get("ok") and r0.get("status") is None:
        if "EGRESS_BLOCKED" in str(r0.get("error")):
            result["verdict"] = "EGRESS_BLOCKED"
            result["remediation"] = "TCP connect timed out or was dropped: allow sandbox egress to host:port or run relay worker on a LAN host (see UNBLOCK-CHECKLIST.md)"
        else:
            result["verdict"] = "CONNECT_FAIL"
            result["remediation"] = "Connection failed before HTTP: check host/port reachability and listener status on the node"
        if not ips:
            result["flags"].append("DNS_FAIL")
        return result
    if r0.get("tls_verified") is True and "inference-router" not in subject and "inference-router" not in issuer:
        result["flags"].append("UNEXPECTED_CERT_NAME")
    s0 = r0.get("status")
    if s0 == 200 and key is None:
        result["verdict"] = "UNEXPECTED_OPEN_NO_AUTH"
        result["remediation"] = "Router answered 200 without a key: verify listener/auth config before any run"
        return result
    if s0 not in (401, 403):
        result["verdict"] = "UNEXPECTED_STATUS_" + str(s0)
        result["remediation"] = "Unexpected HTTP status from router; inspect body head and node logs"
        return result
    if key is None:
        result["verdict"] = "REACHABLE_AUTH_BOUNDARY_OK_NO_KEY"
        result["remediation"] = "Router is reachable and enforces auth; supply a scoped router key via env name or 0600 file to verify 200"
        return result
    r1 = getter(connect_host, port, sni, path, ca_file, key, timeout)
    result["steps"].append({"step": "with_key", "stage": r1.get("stage"), "status": r1.get("status"), "error": r1.get("error"), "tls_verified": r1.get("tls_verified")})
    s1 = r1.get("status")
    if s1 == 200:
        result["verdict"] = "OK_ROUTER_AUTH"
        result["remediation"] = "Router reachable, auth boundary works, key accepted; ready for a zero-dollar sweep or triage via relay queue"
    elif s1 in (401, 403):
        result["verdict"] = "KEY_REJECTED"
        result["remediation"] = "Key present but rejected: confirm the scoped key has turns+systemone+embeddings+models scope"
    elif s1 is None:
        result["verdict"] = "KEY_REQUEST_FAIL"
        result["remediation"] = "Keyed request failed before HTTP: retry and inspect error"
    else:
        result["verdict"] = "UNEXPECTED_KEYED_STATUS_" + str(s1)
    return result


def public_report(result):
    safe = json.loads(json.dumps(result))
    safe.pop("key", None)
    safe["key"] = {"source": result["key"]["source"], "present": result["key"]["present"], "mode_ok": result["key"]["mode_ok"], "warnings": list(result["key"]["warnings"])}
    return safe


def self_test():
    passed = 0
    total = 0

    def check(name, cond):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        else:
            print("FAIL " + name)

    def res_ok(sni):
        return ["192.0.2.10"], None

    def res_fail(sni):
        return [], "gaierror: Name or service not known"

    base = {"sni": DEFAULT_SNI, "connect_host": DEFAULT_CONNECT_HOST, "port": 8443, "path": DEFAULT_PATH}

    check("der_cns extracts CNs in order", der_cns(b"\x06\x03\x55\x04\x03\x0c\x08TestName\x06\x03\x55\x04\x03\x0c\x08IssuerCN") == ["TestName", "IssuerCN"])

    def g_timeout(*a, **k):
        return {"ok": False, "stage": "tcp", "status": None, "error": "EGRESS_BLOCKED", "tls_verified": None, "peer_subject": None, "peer_issuer": None}

    r = run_probe(base, resolver=res_ok, getter=g_timeout)
    check("timeout yields EGRESS_BLOCKED", r["verdict"] == "EGRESS_BLOCKED")

    def g_mitm(*a, **k):
        return {"ok": False, "stage": "tls", "status": None, "error": "tls_verify: hostname mismatch", "tls_verified": False, "peer_subject": "router.example.invalid", "peer_issuer": "mitmproxy", "body_head": ""}

    r = run_probe(base, resolver=res_ok, getter=g_mitm)
    check("mitmproxy issuer yields TLS_INTERCEPTED", r["verdict"] == "TLS_INTERCEPTED" and "MITM_PROXY_INTERCEPT" in r["flags"])

    def g_verify_fail(*a, **k):
        return {"ok": False, "stage": "tls", "status": None, "error": "tls_verify: unable to get local issuer", "tls_verified": False, "peer_subject": "router.example.invalid", "peer_issuer": "Fleet Private CA", "body_head": ""}

    r = run_probe(base, resolver=res_ok, getter=g_verify_fail)
    check("untrusted CA yields TLS_VERIFY_FAIL", r["verdict"] == "TLS_VERIFY_FAIL")

    def g_auth(need_key):
        def inner(connect_host, port, sni, path, ca_file, key, timeout):
            if key is None:
                return {"ok": True, "stage": "done", "status": 401, "error": None, "tls_verified": True, "peer_subject": "router.example.invalid", "peer_issuer": "Fleet Private CA", "body_head": "unauthorized"}
            if key == "good-key-value":
                return {"ok": True, "stage": "done", "status": 200, "error": None, "tls_verified": True, "peer_subject": "router.example.invalid", "peer_issuer": "Fleet Private CA", "body_head": "{\"data\":[]}"}
            return {"ok": True, "stage": "done", "status": 403, "error": None, "tls_verified": True, "peer_subject": "router.example.invalid", "peer_issuer": "Fleet Private CA", "body_head": "forbidden"}
        return inner

    r = run_probe(base, resolver=res_ok, getter=g_auth(False))
    check("401 without key yields boundary OK", r["verdict"] == "REACHABLE_AUTH_BOUNDARY_OK_NO_KEY")
    r = run_probe(dict(base, key_env="T1C_STRATA_KEY"), resolver=res_ok, getter=g_auth(True), environ={"T1C_STRATA_KEY": "good-key-value"})
    check("401 then 200 yields OK_ROUTER_AUTH", r["verdict"] == "OK_ROUTER_AUTH")
    check("key value never in report", "good-key-value" not in json.dumps(public_report(r)))
    check("key source reported without value", public_report(r)["key"]["source"] == "env:T1C_STRATA_KEY")
    r = run_probe(dict(base, key_env="T1C_STRATA_KEY"), resolver=res_ok, getter=g_auth(True), environ={"T1C_STRATA_KEY": "bad-value"})
    check("401 then 403 yields KEY_REJECTED", r["verdict"] == "KEY_REJECTED")

    import tempfile
    with tempfile.TemporaryDirectory() as td:
        kp = os.path.join(td, "router.key")
        with open(kp, "w", encoding="utf-8") as fh:
            fh.write("file-key-value\n")
        os.chmod(kp, 0o644)
        val, meta = load_key(key_file=kp)
        check("file key loaded", val == "file-key-value" and meta["present"] and meta["mode_ok"] is False)
        os.chmod(kp, 0o600)
        val, meta = load_key(key_file=kp)
        check("0600 file mode_ok true", meta["mode_ok"] is True)
        check("meta never contains value", "file-key-value" not in json.dumps(meta))
        r = run_probe(dict(base, key_file=kp), resolver=res_ok, getter=g_auth(False))
        check("file key path reported", public_report(r)["key"]["source"] == "file:" + kp and "file-key-value" not in json.dumps(public_report(r)))

    def g_open(*a, **k):
        return {"ok": True, "stage": "done", "status": 200, "error": None, "tls_verified": True, "peer_subject": "router.example.invalid", "peer_issuer": "Fleet Private CA", "body_head": "{}"}

    r = run_probe(base, resolver=res_ok, getter=g_open)
    check("200 without key flagged", r["verdict"] == "UNEXPECTED_OPEN_NO_AUTH")

    r = run_probe(base, resolver=res_fail, getter=g_timeout)
    check("dns failure recorded", r["dns"]["ok"] is False and "DNS_FAIL" in r["flags"])

    refused = False
    try:
        load_key(key_env="bad-name")
    except ProbeRefused:
        refused = True
    check("bad key_env refused", refused)

    print("router_probe.py self-test %d/%d" % (passed, total))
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
    config = {
        "sni": opt("--sni", DEFAULT_SNI),
        "connect_host": opt("--connect-host", DEFAULT_CONNECT_HOST),
        "port": int(opt("--port", DEFAULT_PORT)),
        "path": opt("--path", DEFAULT_PATH),
        "ca_file": opt("--ca-file"),
        "key_env": opt("--key-env"),
        "key_file": opt("--key-file"),
        "timeout": float(opt("--timeout", "5")),
    }
    result = run_probe(config)
    print(json.dumps(public_report(result), sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
