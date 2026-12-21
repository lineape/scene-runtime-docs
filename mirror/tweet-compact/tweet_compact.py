"""tweet_compact.py - Twitter-style <=280-char message compaction toolkit for Agent Bus rooms.

Modes (self-describing prefixes):
  raw                  no prefix, literal text
  ~S1|<body>           lossless shorthand dictionary (escaped tokens round-trip)
  ~V1|<cb>|<body>      lossless vowel-strip with per-message codebook
  ~Z1|<b64>            lossless zlib + base64
  ~B1|<b64>            lossless raw base64
  ~C1|<body>           LOSSY caveman (stopword drop + consonant skeleton), advisory only
  [PTR sha256:<hex> | <summary <=120> | <path-or-url>]   pointer-first message mode

Pointer-first is preferred when content is longer than the target (280 chars): keep the
room message tiny with a <=120-char what/why/gate summary and let the receiver decide
whether to fetch/read the referenced file.

Subcommands: stats, encode, decode, roundtrip, ptr, ptr-check, post-check, compact.
Pure Python 3 stdlib. Run with python3 -B -O -W error.
"""
import argparse
import base64
import hashlib
import json
import re
import sys
import zlib

TARGET_CHARS = 280
PTR_SUMMARY_MAX = 120
PTR_HINT_MAX = 80
ROOM_POST_SCHEMA = "t1c-room-post/1"

SHORT_DICT = {
    "please": "plz",
    "thanks": "thx",
    "message": "msg",
    "messages": "msgs",
    "question": "qst",
    "questions": "qsts",
    "because": "bcz",
    "before": "bfr",
    "tomorrow": "tmrw",
    "you": "u",
    "your": "ur",
    "are": "r",
    "confirm": "cfm",
    "confirmed": "cfmd",
    "update": "upd",
    "status": "stat",
    "about": "abt",
    "with": "wth",
    "without": "wout",
    "should": "shd",
    "would": "wld",
    "could": "cld",
    "have": "hv",
    "will": "wl",
    "people": "ppl",
    "really": "rly",
    "something": "smth",
    "anything": "anyth",
    "nothing": "nth",
    "minutes": "mins",
    "hours": "hrs",
    "today": "tdy",
    "approved": "aprv",
    "blocked": "blkd",
    "ready": "rdy",
    "check": "chk",
    "report": "rpt",
    "reply": "rply",
    "received": "rcvd",
    "request": "req",
    "requested": "reqd",
    "version": "ver",
    "artifact": "artf",
    "evidence": "evid",
    "summary": "sumy",
}
SHORT_TOKENS = {v: k for k, v in SHORT_DICT.items()}

STOPWORDS = frozenset(
    "the a an and or but is are was were be been being of to in on at for from by with that "
    "this it as so if then than we our you your i me my he she they them their his her its "
    "there here just very really please thanks will would should could can do does did have "
    "has had not no".split()
)
VOWELS = frozenset("aeiouAEIOU")
WORD_RE = re.compile(r"[A-Za-z]+")
LONG_WORD_RE = re.compile(r"[A-Za-z]{4,}")
PREFIX_RE = re.compile(r"^(~S1|~V1|~Z1|~B1|~C1)\|")
HEX_RE = re.compile(r"^[0-9a-f]{12,64}$")


def _fail(message):
    raise ValueError(message)


def encode_short(text):
    out = []
    pos = 0
    for m in WORD_RE.finditer(text):
        out.append(text[pos:m.start()])
        w = m.group(0)
        lw = w.lower()
        if w == lw and w in SHORT_DICT:
            out.append(SHORT_DICT[w])
        elif w == lw and w in SHORT_TOKENS:
            out.append("\\" + w)
        else:
            out.append(w)
        pos = m.end()
    out.append(text[pos:])
    return "~S1|" + "".join(out)


def decode_short(body):
    out = []
    pos = 0
    for m in re.finditer(r"\\?[A-Za-z]+", body):
        out.append(body[pos:m.start()])
        w = m.group(0)
        if w.startswith("\\"):
            out.append(w[1:])
        elif w in SHORT_TOKENS:
            out.append(SHORT_TOKENS[w])
        else:
            out.append(w)
        pos = m.end()
    out.append(body[pos:])
    return "".join(out)


def _skeleton(word):
    return word[0] + "".join(c for c in word[1:] if c not in VOWELS)


def encode_vowel(text):
    words = list(LONG_WORD_RE.finditer(text))
    untouched = set()
    for m in WORD_RE.finditer(text):
        w = m.group(0)
        if len(w) >= 4 and _skeleton(w) != w:
            continue
        untouched.add(w)
    word_key = {}
    used_keys = set()
    key_word = {}
    for m in words:
        w = m.group(0)
        if w in word_key:
            continue
        sk = _skeleton(w)
        if sk == w:
            continue
        key = sk
        if key in used_keys or key in key_word or key in untouched:
            n = 2
            while True:
                cand = sk + "~" + str(n)
                if cand not in used_keys and cand not in key_word and cand not in untouched:
                    key = cand
                    break
                n += 1
        word_key[w] = key
        used_keys.add(key)
        key_word[key] = w
    codebook = ",".join(k + "=" + key_word[k] for k in key_word)
    out = []
    pos = 0
    for m in words:
        w = m.group(0)
        if w not in word_key:
            continue
        out.append(text[pos:m.start()])
        out.append(word_key[w])
        pos = m.end()
    out.append(text[pos:])
    return "~V1|" + codebook + "|" + "".join(out)


def decode_vowel(payload):
    if "|" not in payload:
        _fail("bad vowel payload")
    codebook, body = payload.split("|", 1)
    mapping = {}
    if codebook:
        for pair in codebook.split(","):
            if "=" not in pair:
                _fail("bad vowel codebook pair")
            key, word = pair.split("=", 1)
            if not key or not word:
                _fail("empty vowel codebook entry")
            mapping[key] = word
    out = []
    pos = 0
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9~]*", body):
        out.append(body[pos:m.start()])
        tok = m.group(0)
        out.append(mapping.get(tok, tok))
        pos = m.end()
    out.append(body[pos:])
    return "".join(out)


def encode_zlib(text):
    raw = zlib.compress(text.encode("utf-8"), 9)
    return "~Z1|" + base64.b64encode(raw).decode("ascii")


def decode_zlib(body):
    return zlib.decompress(base64.b64decode(body.encode("ascii"))).decode("utf-8")


def encode_b64(text):
    return "~B1|" + base64.b64encode(text.encode("utf-8")).decode("ascii")


def decode_b64(body):
    return base64.b64decode(body.encode("ascii")).decode("utf-8")


def caveman(text):
    out = []
    for tok in re.findall(r"[A-Za-z]+|[^A-Za-z]+", text):
        if WORD_RE.fullmatch(tok):
            if tok.lower() in STOPWORDS:
                continue
            if len(tok) >= 4:
                out.append(_skeleton(tok))
            else:
                out.append(tok)
        else:
            out.append(tok)
    body = re.sub(r"[ \t]+", " ", "".join(out)).strip()
    return "~C1|" + body


def encode_text(text, mode):
    if mode == "short":
        return encode_short(text)
    if mode == "vowel":
        return encode_vowel(text)
    if mode == "zlib":
        return encode_zlib(text)
    if mode == "b64":
        return encode_b64(text)
    if mode == "caveman":
        return caveman(text)
    return text


def decode_message(text):
    m = PREFIX_RE.match(text)
    if not m:
        return {"ok": True, "mode": "raw", "lossless": True, "text": text, "prefix": None}
    tag = m.group(1)
    body = text[len(tag) + 1:]
    try:
        if tag == "~S1":
            return {"ok": True, "mode": "short", "lossless": True, "text": decode_short(body), "prefix": tag}
        if tag == "~V1":
            return {"ok": True, "mode": "vowel", "lossless": True, "text": decode_vowel(body), "prefix": tag}
        if tag == "~Z1":
            return {"ok": True, "mode": "zlib", "lossless": True, "text": decode_zlib(body), "prefix": tag}
        if tag == "~B1":
            return {"ok": True, "mode": "b64", "lossless": True, "text": decode_b64(body), "prefix": tag}
        return {"ok": True, "mode": "caveman", "lossless": False, "text": None, "prefix": tag,
                "reason": "LOSSY_MODE: caveman gist is advisory and not reversible"}
    except Exception as exc:
        return {"ok": False, "mode": "unknown", "lossless": False, "text": None, "prefix": tag,
                "error": type(exc).__name__ + ": " + str(exc)}


def roundtrip_check(text):
    rows = []
    for mode in ("short", "vowel", "zlib", "b64"):
        enc = encode_text(text, mode)
        dec = decode_message(enc)
        rows.append({
            "mode": mode,
            "encoded_len": len(enc),
            "ok": bool(dec.get("ok")),
            "lossless": bool(dec.get("lossless")),
            "match": dec.get("text") == text,
        })
    cav = caveman(text)
    cdec = decode_message(cav)
    rows.append({
        "mode": "caveman",
        "encoded_len": len(cav),
        "ok": bool(cdec.get("ok")),
        "lossless": bool(cdec.get("lossless")),
        "match": False,
        "note": cdec.get("reason"),
    })
    return rows


def compact(text, target=TARGET_CHARS, allow_lossy=False):
    original_len = len(text)
    raw_ok = original_len <= target
    candidates = {}
    for mode in ("short", "vowel", "zlib", "b64"):
        enc = encode_text(text, mode)
        candidates[mode] = {"encoded": enc, "len": len(enc), "fits": len(enc) <= target, "lossless": True}
    fitting = [(v["len"], k) for k, v in candidates.items() if v["fits"]]
    best_lossless = min(candidates.items(), key=lambda kv: kv[1]["len"])[0]
    lossy = None
    if allow_lossy and not raw_ok:
        cav = caveman(text)
        lossy = {"mode": "caveman", "encoded": cav, "len": len(cav), "fits": len(cav) <= target}
    result = {
        "original_len": original_len,
        "target": target,
        "raw_fits": raw_ok,
        "candidates": candidates,
        "best_lossless": best_lossless,
        "lossless_fits": bool(fitting),
        "lossy": lossy,
    }
    if raw_ok:
        result.update({"fits": True, "mode": "raw", "encoded": text, "encoded_len": original_len,
                       "lossless": True, "prefer": "raw"})
        return result
    if fitting:
        _, mode = min(fitting)
        result.update({"fits": True, "mode": mode, "encoded": candidates[mode]["encoded"],
                       "encoded_len": candidates[mode]["len"], "lossless": True, "prefer": "pointer"})
        result["note"] = "fits via lossless codec, but pointer-first is preferred for content over the target"
        return result
    if allow_lossy and lossy is not None and lossy["fits"]:
        result.update({"fits": True, "mode": "caveman", "encoded": lossy["encoded"], "encoded_len": lossy["len"],
                       "lossless": False, "prefer": "pointer"})
        result["note"] = "lossy caveman gist fits; pointer-first still preferred for long content"
        return result
    result.update({"fits": False, "mode": None, "encoded": None, "encoded_len": None,
                   "lossless": False, "prefer": "pointer"})
    result["note"] = "over target; use pointer-first [PTR sha256:... | summary<=120 | path-or-url]"
    return result


def _check_summary(summary):
    if not isinstance(summary, str) or not summary.strip():
        _fail("summary required")
    if len(summary) > PTR_SUMMARY_MAX:
        _fail("summary exceeds " + str(PTR_SUMMARY_MAX) + " chars")
    if "|" in summary or "]" in summary or "\n" in summary or "\r" in summary:
        _fail("summary contains forbidden characters")


def _check_target(target):
    if not isinstance(target, str) or not target.strip():
        _fail("target required")
    if "|" in target or "]" in target or "[" in target or any(c.isspace() for c in target):
        _fail("target must be one path-or-url token without whitespace or brackets")


def _check_hint_field(hint):
    if hint is None:
        return None
    if not isinstance(hint, str) or len(hint) > PTR_HINT_MAX:
        _fail("hint must be <= " + str(PTR_HINT_MAX) + " chars")
    if "|" in hint or "]" in hint or "\n" in hint or "\r" in hint:
        _fail("hint contains forbidden characters")
    return hint


def make_pointer(summary, target, sha256=None, text=None, read_if=None, skip_if=None):
    _check_summary(summary)
    _check_target(target)
    if sha256 is None:
        if text is None:
            _fail("sha256 or text required")
        sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if not isinstance(sha256, str) or not HEX_RE.fullmatch(sha256):
        _fail("sha256 must be 12-64 lowercase hex chars")
    parts = ["sha256:" + sha256, summary, target]
    hint = None
    if read_if is not None or skip_if is not None:
        ri = _check_hint_field(read_if) or ""
        si = _check_hint_field(skip_if) or ""
        if "|" in ri or "|" in si or "]" in ri or "]" in si:
            _fail("hint contains forbidden characters")
        hint = "read-if=" + ri + "; skip-if=" + si
        if len(hint) > PTR_HINT_MAX:
            _fail("hint exceeds " + str(PTR_HINT_MAX) + " chars")
        parts.append(hint)
    line = "[PTR " + " | ".join(parts) + "]"
    if len(line) > TARGET_CHARS:
        _fail("pointer line exceeds " + str(TARGET_CHARS) + " chars")
    problems = validate_pointer(line)
    if problems:
        _fail("pointer invalid: " + "; ".join(problems))
    return line


def parse_pointer(line):
    if not isinstance(line, str):
        _fail("pointer must be text")
    if not line.startswith("[PTR ") or not line.endswith("]"):
        _fail("pointer must be [PTR ...]")
    inner = line[5:-1]
    fields = [f.strip() for f in inner.split(" | ")]
    if len(fields) not in (3, 4):
        _fail("pointer must have 3 or 4 fields")
    if not fields[0].startswith("sha256:"):
        _fail("first field must be sha256:<hex>")
    sha = fields[0][7:]
    if not HEX_RE.fullmatch(sha):
        _fail("sha256 must be 12-64 lowercase hex chars")
    summary = fields[1]
    _check_summary(summary)
    target = fields[2]
    _check_target(target)
    hint = fields[3] if len(fields) == 4 else None
    read_if = None
    skip_if = None
    if hint is not None:
        if not hint.startswith("read-if=") or "; skip-if=" not in hint:
            _fail("hint must be read-if=<...>; skip-if=<...>")
        body = hint[len("read-if="):]
        ri, si = body.split("; skip-if=", 1)
        read_if = ri if ri else None
        skip_if = si if si else None
    return {"sha256": sha, "summary": summary, "target": target, "hint": hint,
            "read_if": read_if, "skip_if": skip_if}


def validate_pointer(line):
    problems = []
    if not isinstance(line, str):
        return ["not a string"]
    if len(line) > TARGET_CHARS:
        problems.append("line exceeds " + str(TARGET_CHARS) + " chars")
    try:
        parse_pointer(line)
    except ValueError as exc:
        problems.append(str(exc))
    return problems


def suggest_pointer_decision(ptr_line):
    info = parse_pointer(ptr_line)
    if info["read_if"] or info["skip_if"]:
        return {
            "decision": "evaluate-hint",
            "read_if": info["read_if"],
            "skip_if": info["skip_if"],
            "note": "read only if read-if matches; skip when skip-if matches",
        }
    return {
        "decision": "read-if-needed",
        "note": "read-if you need full content or the gate/decision depends on it; skip-if the summary answers your question",
    }


def make_room_post(text, room, sender, created_utc, post_id, reply_to=None, artifact=None, ack=None):
    if not isinstance(text, str):
        _fail("text must be a string")
    if len(text) > TARGET_CHARS:
        _fail("text exceeds " + str(TARGET_CHARS) + " chars; use pointer-first or a lossless codec")
    dec = decode_message(text)
    encoding = dec.get("mode") if dec.get("mode") != "raw" else ("ptr" if text.startswith("[PTR ") else "raw")
    lossless = True if encoding == "ptr" else bool(dec.get("lossless"))
    post = {
        "schema": ROOM_POST_SCHEMA,
        "id": post_id,
        "room": room,
        "from": sender,
        "created_utc": created_utc,
        "text": text,
        "encoding": encoding,
        "lossless": lossless,
    }
    if reply_to is not None:
        post["reply_to"] = reply_to
    if artifact is not None:
        post["artifact"] = artifact
    if ack is not None:
        post["ack"] = ack
    return post


def validate_room_post(post):
    problems = []
    if not isinstance(post, dict):
        return ["post must be an object"]
    required = ["schema", "id", "room", "from", "created_utc", "text", "encoding", "lossless"]
    for k in required:
        if k not in post:
            problems.append("missing field: " + k)
    if post.get("schema") != ROOM_POST_SCHEMA:
        problems.append("schema must be " + ROOM_POST_SCHEMA)
    for k in ("id", "room", "from", "created_utc"):
        if k in post and (not isinstance(post[k], str) or not post[k].strip()):
            problems.append(k + " must be a non-empty string")
    text = post.get("text")
    if not isinstance(text, str):
        problems.append("text must be a string")
        return problems
    if len(text) > TARGET_CHARS:
        problems.append("text exceeds " + str(TARGET_CHARS) + " chars")
    allowed_enc = {"raw", "short", "vowel", "zlib", "b64", "caveman", "ptr"}
    if post.get("encoding") not in allowed_enc:
        problems.append("encoding not in allowed set")
    is_ptr = text.startswith("[PTR ")
    if is_ptr:
        problems.extend("pointer: " + p for p in validate_pointer(text))
        if post.get("encoding") != "ptr":
            problems.append("PTR text requires encoding=ptr")
    else:
        if post.get("encoding") == "ptr":
            problems.append("encoding=ptr requires PTR text")
        dec = decode_message(text)
        expected = dec.get("mode")
        if expected == "raw" and post.get("encoding") not in ("raw",):
            problems.append("encoding mismatch: text has no prefix so encoding must be raw")
        elif expected != "raw" and post.get("encoding") != expected:
            problems.append("encoding mismatch: prefix says " + str(expected))
        if bool(post.get("lossless")) != bool(dec.get("lossless")):
            problems.append("lossless flag mismatch for " + str(expected))
        if dec.get("ok") is False:
            problems.append("text fails decode: " + str(dec.get("error")))
    if "reply_to" in post and post["reply_to"] is not None and not isinstance(post["reply_to"], (str, int)):
        problems.append("reply_to must be string or int")
    return problems


def stats(text):
    words = WORD_RE.findall(text)
    return {
        "chars": len(text),
        "words": len(words),
        "est_tokens": max(1, (len(text) + 3) // 4),
        "fits_280": len(text) <= TARGET_CHARS,
        "over_by": max(0, len(text) - TARGET_CHARS),
    }


def run_self_test():
    total = 0
    passed = 0

    def chk(name, cond):
        nonlocal total, passed
        total += 1
        if cond:
            passed += 1
        else:
            print("FAIL: " + name)

    fixtures = [
        "Please confirm the update before tomorrow.",
        "Hello, world! 123: exact? yes.",
        "Mixed CASE Please and msg and u words.",
        "short",
        "Messages about status; please check the report, really.",
        "A" * 40 + " with punctuation... and (parens) [brackets].",
    ]
    for i, f in enumerate(fixtures):
        rows = roundtrip_check(f)
        for row in rows:
            if row["mode"] == "caveman":
                chk("caveman marked lossy fixture " + str(i), row["ok"] and not row["lossless"])
            else:
                chk("roundtrip " + row["mode"] + " fixture " + str(i), row["ok"] and row["lossless"] and row["match"])
    enc = encode_short("please confirm the message.")
    chk("short prefix", enc.startswith("~S1|"))
    chk("short replaces please", "plz" in enc and "please" not in enc)
    chk("short decode", decode_message(enc)["text"] == "please confirm the message.")
    lit = "u r msg stat plz thx cfm"
    enc_lit = encode_short(lit)
    chk("short escapes literal tokens", decode_message(enc_lit)["text"] == lit)
    chk("short literal tokens escaped", "\\u" in enc_lit and "\\r" in enc_lit)
    chk("short uppercase untouched", encode_short("Please please PLEASE") == "~S1|Please plz PLEASE")
    chk("short noop text", decode_message(encode_short(""))["text"] == "")
    sh = encode_short("Please confirm the request and update the report.")
    chk("short shrinks", len(sh) < len("Please confirm the request and update the report."))

    vtxt = "rate route state site rhythm sky"
    venc = encode_vowel(vtxt)
    chk("vowel prefix", venc.startswith("~V1|"))
    chk("vowel roundtrip collision", decode_message(venc)["text"] == vtxt)
    chk("vowel collision disambiguated", "~2" in venc)
    v2 = "state stt and state again"
    v2enc = encode_vowel(v2)
    chk("vowel untouched-key collision roundtrip", decode_message(v2enc)["text"] == v2)
    chk("vowel empty", decode_message(encode_vowel("a b"))["text"] == "a b")
    long_repeat = "please confirm the update " * 30
    zenc = encode_zlib(long_repeat)
    chk("zlib prefix", zenc.startswith("~Z1|"))
    chk("zlib roundtrip", decode_message(zenc)["text"] == long_repeat)
    chk("zlib shrinks long repeat", len(zenc) < len(long_repeat))
    benc = encode_b64(long_repeat)
    chk("b64 prefix", benc.startswith("~B1|"))
    chk("b64 roundtrip", decode_message(benc)["text"] == long_repeat)
    bad = decode_message("~Z1|not-base64!!")
    chk("decode bad zlib reported", bad["ok"] is False)

    cav = caveman("The quick brown fox is really jumping over the lazy dog please")
    chk("caveman prefix", cav.startswith("~C1|"))
    chk("caveman drops stopwords", "really" not in cav and " please" not in cav)
    cdec = decode_message(cav)
    chk("caveman decode lossy flagged", cdec["ok"] and cdec["lossless"] is False and cdec["text"] is None)
    chk("raw decode passthrough", decode_message("plain text")["text"] == "plain text")

    c1 = compact("tiny msg")
    chk("compact tiny fits raw", c1["fits"] and c1["mode"] == "raw" and c1["lossless"])
    long_text = "update " + ("please confirm the status of the artifact " * 12)
    c2 = compact(long_text)
    chk("compact long over target", len(long_text) > TARGET_CHARS and c2["prefer"] == "pointer")
    chk("compact long candidate fits info", "zlib" in c2["candidates"])
    c3 = compact(long_text, allow_lossy=True)
    chk("compact allow_lossy includes caveman", c3["lossy"] is not None and c3["lossy"]["mode"] == "caveman")
    mid = "please confirm the update " * 4
    c4 = compact(mid, target=60)
    chk("compact tight target", c4["prefer"] == "pointer" and c4["candidates"]["zlib"]["fits"] is True)

    ok_sha = hashlib.sha256(b"artifact").hexdigest()
    p = make_pointer("Gate PASS for sample pack", "packs/sample/MANIFEST.json", sha256=ok_sha[:16])
    chk("pointer built", p.startswith("[PTR sha256:") and p.endswith("]") and len(p) <= TARGET_CHARS)
    chk("pointer valid", validate_pointer(p) == [])
    pi = parse_pointer(p)
    chk("pointer parse fields", pi["sha256"] == ok_sha[:16] and pi["summary"] == "Gate PASS for sample pack"
        and pi["target"] == "packs/sample/MANIFEST.json")
    chk("pointer from text sha", make_pointer("Sum", "a/b.md", text="hello").find(hashlib.sha256(b"hello").hexdigest()) > 0)
    ph = make_pointer("Why and gate", "reports/r.md", sha256=ok_sha, read_if="gate fails", skip_if="summary ok")
    chk("pointer hint built", ph.endswith("read-if=gate fails; skip-if=summary ok]") and validate_pointer(ph) == [])
    pdec = suggest_pointer_decision(ph)
    chk("pointer decision hint", pdec["decision"] == "evaluate-hint" and pdec["read_if"] == "gate fails")
    chk("pointer default decision", suggest_pointer_decision(p)["decision"] == "read-if-needed")
    try:
        make_pointer("x" * 121, "a/b")
        chk("pointer rejects long summary", False)
    except ValueError:
        chk("pointer rejects long summary", True)
    try:
        make_pointer("sum", "a b")
        chk("pointer rejects space target", False)
    except ValueError:
        chk("pointer rejects space target", True)
    try:
        make_pointer("sum|bad", "a/b")
        chk("pointer rejects pipe summary", False)
    except ValueError:
        chk("pointer rejects pipe summary", True)
    try:
        make_pointer("sum", "a/b", sha256="xyz")
        chk("pointer rejects bad sha", False)
    except ValueError:
        chk("pointer rejects bad sha", True)
    chk("pointer rejects missing body", validate_pointer("[PTR sha256:abc | sum | a/b]") != [])
    try:
        make_pointer("s" * 120, "x" * 160, sha256=ok_sha)
        chk("pointer rejects too-long line", False)
    except ValueError:
        chk("pointer rejects too-long line", True)
    try:
        make_pointer("s" * 100, "x" * 120, sha256=ok_sha)
        chk("pointer line bound enforced", False)
    except ValueError:
        chk("pointer line bound enforced", True)

    post = make_room_post("Please confirm the update.", "downstairs-pilot", "t1c", "2026-12-21T09:40:00Z", "p-001")
    chk("room post built", post["schema"] == ROOM_POST_SCHEMA and post["encoding"] == "raw" and post["lossless"] is True)
    chk("room post valid", validate_room_post(post) == [])
    pshort = make_room_post(encode_short("Please confirm the update."), "r", "t1c", "2026-12-21T09:40:00Z", "p-002")
    chk("room post short encoding", pshort["encoding"] == "short" and validate_room_post(pshort) == [])
    ppost = make_room_post(p, "r", "t1c", "2026-12-21T09:40:00Z", "p-003")
    chk("room post ptr", ppost["encoding"] == "ptr" and validate_room_post(ppost) == [])
    bad_post = dict(post)
    bad_post["text"] = "x" * 281
    chk("room post rejects >280", validate_room_post(bad_post) != [])
    bad_enc = dict(pshort)
    bad_enc["encoding"] = "raw"
    chk("room post rejects encoding mismatch", validate_room_post(bad_enc) != [])
    bad_loss = dict(pshort)
    bad_loss["lossless"] = False
    chk("room post rejects lossless mismatch", validate_room_post(bad_loss) != [])
    chk("room post rejects wrong schema", validate_room_post({"schema": "x"}) != [])
    st = stats("hello world")
    chk("stats fields", st["chars"] == 11 and st["words"] == 2 and st["fits_280"] is True)
    st2 = stats("a" * 300)
    chk("stats over target", st2["fits_280"] is False and st2["over_by"] == 20)

    print("PASS " + str(passed) + "/" + str(total) + " checks (tweet_compact self-test)")
    if passed != total:
        return 1
    return 0


def _print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, sort_keys=True))


def main(argv):
    if "--self-test" in argv:
        return run_self_test()
    parser = argparse.ArgumentParser(description="Twitter-style <=280-char message compaction toolkit")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stats")
    p_enc = sub.add_parser("encode")
    p_enc.add_argument("--mode", default="auto", choices=("auto", "short", "vowel", "zlib", "b64", "caveman"))
    sub.add_parser("decode")
    sub.add_parser("roundtrip")
    p_cmp = sub.add_parser("compact")
    p_cmp.add_argument("--target", type=int, default=TARGET_CHARS)
    p_cmp.add_argument("--allow-lossy", action="store_true")
    p_ptr = sub.add_parser("ptr")
    p_ptr.add_argument("--summary", required=True)
    p_ptr.add_argument("--target", required=True)
    p_ptr.add_argument("--sha256")
    p_ptr.add_argument("--file")
    p_ptr.add_argument("--read-if")
    p_ptr.add_argument("--skip-if")
    sub.add_parser("ptr-check")
    sub.add_parser("post-check")
    args = parser.parse_args(argv)
    if args.cmd == "stats":
        text = sys.stdin.read()
        _print_json(stats(text))
        return 0
    if args.cmd == "encode":
        text = sys.stdin.read()
        if args.mode == "auto":
            _print_json(compact(text))
            return 0
        enc = encode_text(text, args.mode)
        _print_json({"mode": args.mode, "encoded": enc, "len": len(enc), "fits_280": len(enc) <= TARGET_CHARS})
        return 0
    if args.cmd == "decode":
        text = sys.stdin.read().strip()
        _print_json(decode_message(text))
        return 0
    if args.cmd == "roundtrip":
        text = sys.stdin.read()
        rows = roundtrip_check(text)
        _print_json({"rows": rows, "all_lossless_match": all(r["match"] for r in rows if r["mode"] != "caveman")})
        return 0
    if args.cmd == "compact":
        text = sys.stdin.read()
        _print_json(compact(text, target=args.target, allow_lossy=args.allow_lossy))
        return 0
    if args.cmd == "ptr":
        sha = args.sha256
        if args.file:
            try:
                with open(args.file, "rb") as fh:
                    sha = hashlib.sha256(fh.read()).hexdigest()
            except OSError as exc:
                print("cannot read file: " + type(exc).__name__)
                return 2
        try:
            line = make_pointer(args.summary, args.target, sha256=sha, read_if=args.read_if, skip_if=args.skip_if)
        except ValueError as exc:
            print("invalid pointer: " + str(exc))
            return 2
        _print_json({"pointer": line, "len": len(line), "decision": suggest_pointer_decision(line)})
        return 0
    if args.cmd == "ptr-check":
        text = sys.stdin.read().strip()
        problems = validate_pointer(text)
        out = {"ok": not problems, "problems": problems}
        if not problems:
            out["parsed"] = parse_pointer(text)
            out["decision"] = suggest_pointer_decision(text)
        _print_json(out)
        return 0 if not problems else 2
    if args.cmd == "post-check":
        text = sys.stdin.read()
        try:
            obj = json.loads(text)
        except Exception as exc:
            _print_json({"ok": False, "problems": ["bad JSON: " + type(exc).__name__]})
            return 2
        problems = validate_room_post(obj)
        _print_json({"ok": not problems, "problems": problems})
        return 0 if not problems else 2
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
