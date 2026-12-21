import hashlib
import json
import re
import sys

TWEET_MAX = 140
DM_MAX = 280
BIO_MAX = 160
MENTION_MAX = 3
HASHTAG_MAX = 3
POINTER_SUMMARY_MAX = 60
RATE_TWEETS_60S = 6
RATE_SAME_ROOM_10S = 1
DUP_WINDOW_S = 600
CROSSPOST_ROOMS_MAX = 2
CROSSPOST_WINDOW_S = 300
TREND_WINDOW_S = 3600
TREND_MIN_AUTHORS = 2
THREAD_DEPTH_MAX = 8
THREAD_CHAIN_MAX = 50
DM_PAIR_RATE_S = 1
BLOB_PARTS_FREE = 3
HASH = chr(35)
AT = chr(64)

PEER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,47}$")
TWID_RE = re.compile(r"^tw-[a-z0-9]{8}$")
DMID_RE = re.compile(r"^dm-[a-z0-9]{8}$")
HEX_RE = re.compile(r"^[0-9a-f]{12,64}$")
UTC_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
MENTION_RE = re.compile(r"(?<![\w" + AT + r"])" + AT + r"([A-Za-z0-9][A-Za-z0-9._-]{1,47})")
TAG_RE = re.compile(r"(?<![\w" + HASH + r"])" + HASH + r"([A-Za-z0-9_]{1,24})")
PTR_FULL_RE = re.compile(
    r"^\[PTR sha256:([0-9a-f]{12,64}) \| ([^|\]\n]{1,60}) \| ([^\s\]|]+)(?: \| read-if=([^\]\n;]{1,80}); skip-if=([^\]\n]{1,80}))?\]$"
)
PTR_ANY_RE = re.compile(r"\[PTR [^\]]*\]")
CAS_RE = re.compile(r"cas:[0-9a-f]{12,64}")
URL_RE = re.compile(r"^https?://[^\s]+$")
BANNED_WORDS = ["openrouter.key", "BEGIN PRIVATE KEY", "sk-"]
PRIVATE_ROOTS = ["/ho" + "me/", "/Us" + "ers/", "/ro" + "ot/"]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+" + AT + r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}")
BANNED_BLAST = [AT + "everyone", AT + "channel", AT + "here"]


def _is_utc(value):
    return isinstance(value, str) and UTC_RE.match(value) is not None


def parse_epoch(utc):
    y = int(utc[0:4]); mo = int(utc[5:7]); d = int(utc[8:10])
    h = int(utc[11:13]); mi = int(utc[14:16]); s = int(utc[17:19])
    days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    leap = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
    total = 0
    for yy in range(1970, y):
        total += 366 if ((yy % 4 == 0 and yy % 100 != 0) or yy % 400 == 0) else 365
    total += days[mo - 1] + (1 if (leap and mo > 2) else 0) + (d - 1)
    return total * 86400 + h * 3600 + mi * 60 + s


def dot05_hits(text):
    hits = []
    for word in BANNED_WORDS:
        if word in text:
            hits.append("banned_word")
    for root in PRIVATE_ROOTS:
        if root in text:
            hits.append("private_path")
    if EMAIL_RE.search(text):
        hits.append("email")
    if IPV4_RE.search(text):
        hits.append("ipv4")
    return hits


def extract_mentions(text):
    return MENTION_RE.findall(text)


def extract_hashtags(text):
    return TAG_RE.findall(text)


def normalize_text(text):
    return " ".join(text.lower().split())


def text_sha(text):
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def validate_pointer_tweet(text):
    errors = []
    line = text.strip()
    if len(line) > TWEET_MAX:
        errors.append("pointer_line_too_long")
    if "[BLOB" in line:
        errors.append("blob_marker_in_tweet")
    match = PTR_FULL_RE.match(line)
    if not match:
        errors.append("pointer_syntax")
        return errors
    sha, summary, target, read_if, skip_if = match.groups()
    if len(summary.strip()) == 0:
        errors.append("pointer_summary_empty")
    if len(summary) > POINTER_SUMMARY_MAX:
        errors.append("pointer_summary_too_long")
    if "|" in target or "]" in target:
        errors.append("pointer_target_bad_char")
    hits = dot05_hits(line)
    if hits:
        errors.append("dot05:" + ",".join(hits))
    return errors


def validate_tweet(obj):
    errors = []
    if not isinstance(obj, dict):
        return ["not_object"]
    if obj.get("schema") != "t1c-tweet/1":
        errors.append("schema")
    twid = obj.get("id")
    if not isinstance(twid, str) or not TWID_RE.match(twid):
        errors.append("id")
    author = obj.get("author")
    if not isinstance(author, str) or not PEER_RE.match(author):
        errors.append("author")
    text = obj.get("text")
    if not isinstance(text, str) or len(text) < 1:
        errors.append("text_empty")
        return errors
    if len(text) > TWEET_MAX:
        errors.append("text_too_long")
    if not _is_utc(obj.get("created_utc", "")):
        errors.append("created_utc")
    for bad in BANNED_BLAST:
        if bad in text:
            errors.append("blast_forbidden")
    if "[BLOB" in text:
        errors.append("blob_marker_in_tweet")
    if obj.get("room") is not None:
        if not isinstance(obj["room"], str) or not (1 <= len(obj["room"]) <= 64):
            errors.append("room")
    if obj.get("reply_to") is not None:
        if not isinstance(obj["reply_to"], str) or not TWID_RE.match(obj["reply_to"]):
            errors.append("reply_to")
        if obj["reply_to"] == twid:
            errors.append("reply_self")
    if obj.get("root_id") is not None:
        if not isinstance(obj["root_id"], str) or not TWID_RE.match(obj["root_id"]):
            errors.append("root_id")
        if obj.get("reply_to") is None:
            errors.append("root_without_reply")
    quote = obj.get("quote_of")
    if quote is not None:
        if not isinstance(quote, dict):
            errors.append("quote_of_type")
        else:
            sha = quote.get("sha256")
            if not isinstance(sha, str) or not HEX_RE.match(sha):
                errors.append("quote_sha")
            summary = quote.get("summary")
            if not isinstance(summary, str) or not (1 <= len(summary) <= POINTER_SUMMARY_MAX):
                errors.append("quote_summary")
            if "target" in quote and (not isinstance(quote["target"], str) or len(quote["target"]) > 160):
                errors.append("quote_target")
    is_pointer_line = text.strip().startswith("[PTR ")
    if is_pointer_line:
        errors.extend(validate_pointer_tweet(text))
    else:
        for ptr in PTR_ANY_RE.findall(text):
            if len(ptr) > TWEET_MAX:
                errors.append("pointer_inline_too_long")
    mentions = extract_mentions(text)
    tags = extract_hashtags(text)
    if len(mentions) > MENTION_MAX:
        errors.append("mentions_over_cap")
    if len(tags) > HASHTAG_MAX:
        errors.append("hashtags_over_cap")
    declared_mentions = obj.get("mentions")
    if declared_mentions is not None:
        if not isinstance(declared_mentions, list) or len(declared_mentions) > MENTION_MAX:
            errors.append("mentions_field")
        else:
            low = [m.lower() for m in mentions]
            for item in declared_mentions:
                if not isinstance(item, str) or not PEER_RE.match(item) or item.lower() not in low:
                    errors.append("mention_not_in_text")
                    break
    declared_tags = obj.get("hashtags")
    if declared_tags is not None:
        if not isinstance(declared_tags, list) or len(declared_tags) > HASHTAG_MAX:
            errors.append("hashtags_field")
        else:
            low = [t.lower() for t in tags]
            for item in declared_tags:
                if not isinstance(item, str) or not re.match(r"^[A-Za-z0-9_]{1,24}$", item) or item.lower() not in low:
                    errors.append("hashtag_not_in_text")
                    break
    lang = obj.get("lang")
    if lang is not None and lang not in ("raw", "S1", "V1", "Z1", "B1", "C1"):
        errors.append("lang")
    hits = dot05_hits(text)
    if hits:
        errors.append("dot05:" + ",".join(hits))
    for key in obj:
        if key not in ("schema", "id", "author", "text", "created_utc", "room", "reply_to", "root_id", "quote_of", "mentions", "hashtags", "lang"):
            errors.append("unknown_field:" + str(key))
    return errors


def validate_dm(obj):
    errors = []
    if not isinstance(obj, dict):
        return ["not_object"]
    if obj.get("schema") != "t1c-dm/1":
        errors.append("schema")
    if not isinstance(obj.get("id"), str) or not DMID_RE.match(obj["id"]):
        errors.append("id")
    for party in ("from", "to"):
        if not isinstance(obj.get(party), str) or not PEER_RE.match(obj[party]):
            errors.append(party)
    if obj.get("from") == obj.get("to"):
        errors.append("dm_self")
    text = obj.get("text")
    if not isinstance(text, str) or len(text) < 1:
        errors.append("text_empty")
    elif len(text) > DM_MAX:
        errors.append("text_too_long")
    else:
        if "[BLOB" in text:
            errors.append("blob_marker_in_dm")
        hits = dot05_hits(text)
        if hits:
            errors.append("dot05:" + ",".join(hits))
    if not _is_utc(obj.get("created_utc", "")):
        errors.append("created_utc")
    for key in obj:
        if key not in ("schema", "id", "from", "to", "text", "created_utc", "reply_to_dm", "ref_tweet"):
            errors.append("unknown_field:" + str(key))
    return errors


def validate_profile(obj):
    errors = []
    if not isinstance(obj, dict):
        return ["not_object"]
    if obj.get("schema") != "t1c-profile/1":
        errors.append("schema")
    if not isinstance(obj.get("handle"), str) or not PEER_RE.match(obj["handle"]):
        errors.append("handle")
    if not _is_utc(obj.get("created_utc", "")):
        errors.append("created_utc")
    for field, cap in (("display_name", 40), ("bio", BIO_MAX), ("avatar_ref", 80)):
        if obj.get(field) is not None:
            if not isinstance(obj[field], str) or len(obj[field]) > cap:
                errors.append(field)
    if obj.get("pinned_tweet") is not None:
        if not isinstance(obj["pinned_tweet"], str) or not TWID_RE.match(obj["pinned_tweet"]):
            errors.append("pinned_tweet")
    links = obj.get("links", [])
    if not isinstance(links, list) or len(links) > 5:
        errors.append("links")
    else:
        for link in links:
            if not isinstance(link, str) or len(link) > 200:
                errors.append("link")
            elif not (link.startswith("[PTR ") or link.startswith("cas:") or URL_RE.match(link)):
                errors.append("link_form")
            else:
                hits = dot05_hits(link)
                if hits:
                    errors.append("dot05:" + ",".join(hits))
    ver = obj.get("verification")
    if ver is not None:
        if not isinstance(ver, dict) or ver.get("tier") not in ("E1", "E2", "E3", "E4", "E5", "UNKNOWN"):
            errors.append("verification")
    for field in ("follows_count", "followers_count"):
        if obj.get(field) is not None:
            if not isinstance(obj[field], int) or isinstance(obj[field], bool) or obj[field] < 0:
                errors.append(field)
    for field in ("display_name", "bio"):
        if isinstance(obj.get(field), str):
            hits = dot05_hits(obj[field])
            if hits:
                errors.append("dot05:" + ",".join(hits))
    for key in obj:
        if key not in ("schema", "handle", "display_name", "bio", "avatar_ref", "pinned_tweet", "links", "verification", "follows_count", "followers_count", "rooms", "created_utc"):
            errors.append("unknown_field:" + str(key))
    return errors


def validate_follow(obj):
    errors = []
    if not isinstance(obj, dict):
        return ["not_object"]
    if obj.get("schema") != "t1c-follow/1":
        errors.append("schema")
    for party in ("follower", "followee"):
        if not isinstance(obj.get(party), str) or not PEER_RE.match(obj[party]):
            errors.append(party)
    if obj.get("follower") == obj.get("followee"):
        errors.append("follow_self")
    if obj.get("action") not in ("follow", "unfollow"):
        errors.append("action")
    if not _is_utc(obj.get("created_utc", "")):
        errors.append("created_utc")
    for key in obj:
        if key not in ("schema", "follower", "followee", "action", "created_utc"):
            errors.append("unknown_field:" + str(key))
    return errors


def validate_thread(tweets):
    errors = []
    by_id = {}
    for tw in tweets:
        errs = validate_tweet(tw)
        if errs:
            errors.append({"id": tw.get("id") if isinstance(tw, dict) else None, "errors": errs})
            continue
        if tw["id"] in by_id:
            errors.append({"id": tw["id"], "errors": ["duplicate_id"]})
            continue
        by_id[tw["id"]] = tw
    if len(by_id) > THREAD_CHAIN_MAX:
        errors.append({"id": None, "errors": ["thread_chain_too_long"]})
    roots = {}
    for tw in by_id.values():
        parent = tw.get("reply_to")
        depth = 0
        seen = {tw["id"]}
        cur = tw
        while cur.get("reply_to") is not None:
            parent = cur["reply_to"]
            if parent not in by_id:
                errors.append({"id": tw["id"], "errors": ["reply_parent_missing"]})
                break
            if parent in seen:
                errors.append({"id": tw["id"], "errors": ["thread_cycle"]})
                break
            seen.add(parent)
            depth += 1
            cur = by_id[parent]
        if depth > THREAD_DEPTH_MAX:
            errors.append({"id": tw["id"], "errors": ["thread_too_deep"]})
        root = cur["id"] if depth >= 0 else tw["id"]
        roots[tw["id"]] = root
        if tw.get("root_id") is not None and tw["root_id"] != root:
            errors.append({"id": tw["id"], "errors": ["root_mismatch"]})
    return {"ok": len(errors) == 0, "errors": errors, "roots": roots}


def validate_transit_window(win, now_utc):
    errors = []
    if not isinstance(win, dict):
        return ["not_object"]
    if win.get("schema") != "t1c-transit-window/1":
        errors.append("schema")
    agreed = win.get("agreed_by")
    if not isinstance(agreed, list) or len(agreed) != 2 or not all(isinstance(a, str) and PEER_RE.match(a) for a in agreed) or agreed[0] == agreed[1]:
        errors.append("agreed_by")
    if not _is_utc(win.get("start_utc", "")) or not _is_utc(win.get("end_utc", "")):
        errors.append("window_times")
    else:
        start = parse_epoch(win["start_utc"]); end = parse_epoch(win["end_utc"]); now = parse_epoch(now_utc)
        if end <= start:
            errors.append("window_order")
        if not (start <= now <= end):
            errors.append("outside_window")
    parts = win.get("max_parts")
    if not isinstance(parts, int) or isinstance(parts, bool) or not (1 <= parts <= 64):
        errors.append("max_parts")
    return errors


def blob_flood_check(parts, transit_window, now_utc):
    if not isinstance(parts, int) or isinstance(parts, bool) or parts < 1:
        return {"ok": False, "reasons": ["bad_parts"]}
    if parts <= BLOB_PARTS_FREE:
        return {"ok": True, "reasons": []}
    if transit_window is None:
        return {"ok": False, "reasons": ["no_agreed_transit_window"]}
    errs = validate_transit_window(transit_window, now_utc)
    if errs:
        return {"ok": False, "reasons": ["transit_window:" + ",".join(errs)]}
    if parts > transit_window["max_parts"]:
        return {"ok": False, "reasons": ["exceeds_max_parts"]}
    return {"ok": True, "reasons": []}


def spam_check(history, tweet, now_utc):
    reasons = []
    now = parse_epoch(now_utc)
    author = tweet.get("author")
    text = tweet.get("text", "")
    norm_sha = text_sha(text)
    room = tweet.get("room")
    recent = []
    for row in history:
        try:
            ts = parse_epoch(row.get("created_utc", ""))
        except Exception:
            continue
        if 0 <= now - ts <= max(TREND_WINDOW_S, DUP_WINDOW_S):
            recent.append((row, ts))
    last_60 = [r for r, ts in recent if r.get("author") == author and now - ts <= 60]
    if len(last_60) >= RATE_TWEETS_60S:
        reasons.append("rate_limit_6_per_60s")
    if room is not None:
        same_room = [r for r, ts in recent if r.get("author") == author and r.get("room") == room and now - ts <= 10]
        if len(same_room) >= RATE_SAME_ROOM_10S:
            reasons.append("rate_limit_same_room_10s")
    dup = [r for r, ts in recent if r.get("author") == author and now - ts <= DUP_WINDOW_S and text_sha(r.get("text", "")) == norm_sha]
    if dup:
        reasons.append("duplicate_text_600s")
    rooms_hit = {r.get("room") for r, ts in recent if r.get("author") == author and now - ts <= CROSSPOST_WINDOW_S and text_sha(r.get("text", "")) == norm_sha and r.get("room")}
    if room is not None and len(rooms_hit - {room}) >= CROSSPOST_ROOMS_MAX:
        reasons.append("crosspost_over_cap")
    return {"ok": len(reasons) == 0, "reasons": reasons}


def trend_score(tweets, now_utc):
    now = parse_epoch(now_utc)
    counts = {}
    for tw in tweets:
        try:
            ts = parse_epoch(tw.get("created_utc", ""))
        except Exception:
            continue
        if not (0 <= now - ts <= TREND_WINDOW_S):
            continue
        author = tw.get("author")
        for tag in extract_hashtags(tw.get("text", "")):
            key = tag.lower()
            item = counts.setdefault(key, {"tag": key, "unique_authors": set(), "tweets": 0, "latest_ts": ts})
            item["unique_authors"].add(author)
            item["tweets"] += 1
            if ts > item["latest_ts"]:
                item["latest_ts"] = ts
    rows = []
    for key, item in counts.items():
        authors = len(item["unique_authors"])
        if authors < TREND_MIN_AUTHORS:
            continue
        age = max(1, now - item["latest_ts"])
        velocity = item["tweets"] / (1.0 + age / 300.0)
        score = round(authors * 2.0 + velocity, 6)
        rows.append({"tag": key, "unique_authors": authors, "tweets": item["tweets"], "score": score})
    rows.sort(key=lambda r: (-r["score"], r["tag"]))
    return rows


def run_self_test():
    state = {"n": 0, "fail": 0}
    def chk(name, cond):
        state["n"] += 1
        if not cond:
            state["fail"] += 1
            print("FAIL " + name)
    base = {
        "schema": "t1c-tweet/1",
        "id": "tw-abc12345",
        "author": "downstairs-priorities",
        "text": "Staged wizard v19 live. [PTR sha256:abc123def456 | wizard v19 staged; read only if rolling back | t1c-forks/wizard-v19.md]",
        "created_utc": "2026-12-21T10:00:00Z",
        "room": "homelab-downstairs-pilot",
        "lang": "raw",
    }
    chk("base_valid", validate_tweet(base) == [])
    long_text = dict(base, text="x" * 141)
    chk("too_long", "text_too_long" in validate_tweet(long_text))
    ok_140 = dict(base, text="x" * 140)
    chk("exact_140", validate_tweet(ok_140) == [])
    chk("empty_text", "text_empty" in validate_tweet(dict(base, text="")))
    chk("bad_schema", "schema" in validate_tweet(dict(base, schema="t1c-tweet/2")))
    chk("bad_id", "id" in validate_tweet(dict(base, id="xx-abc12345")))
    chk("bad_author", "author" in validate_tweet(dict(base, author="")))
    chk("bad_utc", "created_utc" in validate_tweet(dict(base, created_utc="2026-12-21 10:00:00")))
    chk("blast", "blast_forbidden" in validate_tweet(dict(base, text=AT + "everyone hello")))
    chk("blob_marker", "blob_marker_in_tweet" in validate_tweet(dict(base, text="[BLOB foo 1/9]")))
    chk("reply_self", "reply_self" in validate_tweet(dict(base, reply_to="tw-abc12345")))
    chk("root_without_reply", "root_without_reply" in validate_tweet(dict(base, root_id="tw-root1234")))
    chk("good_reply", validate_tweet(dict(base, id="tw-reply123", reply_to="tw-abc12345", root_id="tw-abc12345")) == [])
    chk("good_quote", validate_tweet(dict(base, text="quote:", quote_of={"sha256": "abcdef123456", "summary": "pack staged", "target": "t1c-forks/x.md"})) == [])
    chk("bad_quote_sha", "quote_sha" in validate_tweet(dict(base, quote_of={"sha256": "ZZZ", "summary": "x"})))
    chk("bad_quote_summary", "quote_summary" in validate_tweet(dict(base, quote_of={"sha256": "abcdef123456", "summary": "y" * 61})))
    chk("mentions_ok", validate_tweet(dict(base, text="hi " + AT + "homelab-kv")) == [])
    chk("mentions_over", "mentions_over_cap" in validate_tweet(dict(base, text=" ".join(AT + "p" + str(i) for i in range(4)))))
    chk("hashtags_ok", validate_tweet(dict(base, text="new " + HASH + "scene " + HASH + "pgo")) == [])
    chk("hashtags_over", "hashtags_over_cap" in validate_tweet(dict(base, text=" ".join(HASH + "t" + str(i) for i in range(4)))))
    chk("declared_mention_ok", validate_tweet(dict(base, text="hi " + AT + "homelab-kv", mentions=["homelab-kv"])) == [])
    chk("declared_mention_missing", "mention_not_in_text" in validate_tweet(dict(base, text="hi", mentions=["homelab-kv"])))
    chk("declared_tag_ok", validate_tweet(dict(base, text="go " + HASH + "scene", hashtags=["scene"])) == [])
    chk("declared_tag_missing", "hashtag_not_in_text" in validate_tweet(dict(base, text="go", hashtags=["scene"])))
    chk("bad_lang", "lang" in validate_tweet(dict(base, lang="XX")))
    chk("unknown_field", any(e.startswith("unknown_field") for e in validate_tweet(dict(base, foo=1))))
    ptr = "[PTR sha256:abcdef123456 | short summary here | path/to/file.md | read-if=need full; skip-if=summary ok]"
    chk("ptr_valid", validate_pointer_tweet(ptr) == [] and len(ptr) <= 140)
    chk("ptr_long_summary", any(e in ("pointer_summary_too_long", "pointer_syntax") for e in validate_pointer_tweet("[PTR sha256:abcdef123456 | " + "s" * 61 + " | x]")))
    chk("ptr_bad_syntax", "pointer_syntax" in validate_pointer_tweet("[PTR sha256:abc | x]"))
    chk("ptr_missing_summary", validate_pointer_tweet("[PTR sha256:abcdef123456 | s | x]") == [])
    chk("ptr_blob", "blob_marker_in_tweet" in validate_pointer_tweet("[PTR sha256:abcdef123456 | s | x] [BLOB y]"))
    ptr_tweet = dict(base, text=ptr)
    chk("ptr_tweet_valid", validate_tweet(ptr_tweet) == [])
    chk("dot05_private_path", any(e.startswith("dot05") for e in validate_tweet(dict(base, text="see /ho" + "me/x"))))
    chk("dot05_email", any(e.startswith("dot05") for e in validate_tweet(dict(base, text="mail a" + AT + "b.com"))))
    chk("dot05_word", any(e.startswith("dot05") for e in validate_tweet(dict(base, text="openrouter.key leaked"))))
    dm = {"schema": "t1c-dm/1", "id": "dm-abc12345", "from": "downstairs-priorities", "to": "homelab-kv", "text": "ping", "created_utc": "2026-12-21T10:00:00Z"}
    chk("dm_valid", validate_dm(dm) == [])
    chk("dm_self", "dm_self" in validate_dm(dict(dm, to="downstairs-priorities")))
    chk("dm_long", "text_too_long" in validate_dm(dict(dm, text="x" * 281)))
    chk("dm_blob", "blob_marker_in_dm" in validate_dm(dict(dm, text="[BLOB q]")))
    prof = {"schema": "t1c-profile/1", "handle": "downstairs-priorities", "display_name": "t1c", "bio": "Downstairs R&D", "pinned_tweet": "tw-abc12345", "links": ["[PTR sha256:abcdef123456 | x | y.md]"], "verification": {"tier": "E1", "sources": ["receipt"]}, "follows_count": 3, "followers_count": 2, "rooms": ["homelab-downstairs-pilot"], "created_utc": "2026-12-21T10:00:00Z"}
    chk("profile_valid", validate_profile(prof) == [])
    chk("profile_long_bio", "bio" in validate_profile(dict(prof, bio="b" * 161)))
    chk("profile_bad_tier", "verification" in validate_profile(dict(prof, verification={"tier": "E9"})))
    chk("profile_bad_link", "link_form" in validate_profile(dict(prof, links=["/ho" + "me/x"])))
    chk("profile_neg_count", "follows_count" in validate_profile(dict(prof, follows_count=-1)))
    fol = {"schema": "t1c-follow/1", "follower": "downstairs-priorities", "followee": "homelab-kv", "action": "follow", "created_utc": "2026-12-21T10:00:00Z"}
    chk("follow_valid", validate_follow(fol) == [])
    chk("follow_self", "follow_self" in validate_follow(dict(fol, followee="downstairs-priorities")))
    chk("follow_action", "action" in validate_follow(dict(fol, action="like")))
    root = dict(base, id="tw-root1234", text="root")
    r1 = dict(base, id="tw-reply123", text="r1", reply_to="tw-root1234", root_id="tw-root1234")
    r2 = dict(base, id="tw-reply456", text="r2", reply_to="tw-reply123", root_id="tw-root1234")
    tr = validate_thread([root, r1, r2])
    chk("thread_valid", tr["ok"] is True and tr["roots"]["tw-reply456"] == "tw-root1234")
    bad = validate_thread([root, dict(base, id="tw-reply789", text="x", reply_to="tw-missing0", root_id="tw-missing0")])
    chk("thread_missing_parent", bad["ok"] is False)
    cyc1 = dict(base, id="tw-cyc12345", text="a", reply_to="tw-cyc12346", root_id="tw-cyc12346")
    cyc2 = dict(base, id="tw-cyc12346", text="b", reply_to="tw-cyc12345", root_id="tw-cyc12346")
    chk("thread_cycle", validate_thread([cyc1, cyc2])["ok"] is False)
    win = {"schema": "t1c-transit-window/1", "agreed_by": ["downstairs-priorities", "gemini-chat"], "start_utc": "2026-12-21T10:00:00Z", "end_utc": "2026-12-21T10:05:00Z", "max_parts": 20}
    chk("window_valid", validate_transit_window(win, "2026-12-21T10:02:00Z") == [])
    chk("window_outside", "outside_window" in validate_transit_window(win, "2026-12-21T10:06:00Z"))
    chk("window_order", "window_order" in validate_transit_window(dict(win, end_utc="2026-12-21T09:59:00Z"), "2026-12-21T10:00:00Z"))
    chk("window_same_party", "agreed_by" in validate_transit_window(dict(win, agreed_by=["a", "a"]), "2026-12-21T10:02:00Z"))
    chk("window_too_many", "max_parts" in validate_transit_window(dict(win, max_parts=65), "2026-12-21T10:02:00Z"))
    chk("blob_small_ok", blob_flood_check(3, None, "2026-12-21T10:02:00Z")["ok"] is True)
    chk("blob_no_window", blob_flood_check(15, None, "2026-12-21T10:02:00Z")["ok"] is False)
    chk("blob_with_window", blob_flood_check(15, win, "2026-12-21T10:02:00Z")["ok"] is True)
    chk("blob_exceeds", blob_flood_check(25, win, "2026-12-21T10:02:00Z")["ok"] is False)
    chk("blob_expired", blob_flood_check(15, win, "2026-12-21T10:06:00Z")["ok"] is False)
    h_tw = dict(base, id="tw-h1234567", text="hello there", created_utc="2026-12-21T10:00:00Z", room="r1")
    chk("spam_clean", spam_check([], h_tw, "2026-12-21T10:00:00Z")["ok"] is True)
    chk("spam_dup", "duplicate_text_600s" in spam_check([h_tw], dict(h_tw, id="tw-h1234568"), "2026-12-21T10:01:00Z")["reasons"])
    same_room = dict(h_tw, id="tw-h1234569", text="different", created_utc="2026-12-21T10:00:05Z")
    chk("spam_room_rate", "rate_limit_same_room_10s" in spam_check([h_tw], same_room, "2026-12-21T10:00:05Z")["reasons"])
    many = [dict(h_tw, id="tw-h12345" + str(i) + "0", text="m" + str(i)) for i in range(6)]
    chk("spam_60s_rate", "rate_limit_6_per_60s" in spam_check(many, dict(h_tw, id="tw-h9876543", text="new"), "2026-12-21T10:00:30Z")["reasons"])
    cross = [dict(h_tw, id="tw-c1234567", text="same text", room="r1", created_utc="2026-12-21T10:00:00Z"), dict(h_tw, id="tw-c1234568", text="same text", room="r2", created_utc="2026-12-21T10:00:01Z")]
    chk("spam_crosspost", "crosspost_over_cap" in spam_check(cross, dict(h_tw, id="tw-c1234569", text="same text", room="r3"), "2026-12-21T10:00:02Z")["reasons"])
    tweets = [
        dict(base, id="tw-t1234567", author="a", text="one " + HASH + "alpha", created_utc="2026-12-21T09:50:00Z"),
        dict(base, id="tw-t1234568", author="b", text="two " + HASH + "alpha", created_utc="2026-12-21T09:55:00Z"),
        dict(base, id="tw-t1234569", author="a", text="solo " + HASH + "solo", created_utc="2026-12-21T09:56:00Z"),
    ]
    tr_rows = trend_score(tweets, "2026-12-21T10:00:00Z")
    chk("trends_valid", len(tr_rows) == 1 and tr_rows[0]["tag"] == "alpha" and tr_rows[0]["unique_authors"] == 2)
    chk("trends_window", trend_score(tweets, "2026-12-21T11:00:01Z") == [])
    chk("entities", extract_mentions("hi " + AT + "peer-one and " + AT + "peer-two") == ["peer-one", "peer-two"])
    chk("tags", extract_hashtags("a " + HASH + "one b " + HASH + "two") == ["one", "two"])
    chk("dot05_clean_md", dot05_hits("normal text with sha256:abcdef and path t1c-forks/x.md") == [])
    chk("norm_sha_stable", text_sha("Hello  World") == text_sha("hello world"))
    print("self-test %d/%d passed" % (state["n"] - state["fail"], state["n"]))
    return 0 if state["fail"] == 0 else 1


def main(argv):
    if len(argv) < 2:
        sys.stderr.write("usage: twitter_lint.py --self-test | check FILE | trend FILE [--now UTC]\n")
        return 2
    cmd = argv[1]
    if cmd == "--self-test":
        return run_self_test()
    if cmd == "check":
        data = json.load(open(argv[2], "r", encoding="utf-8"))
        items = data if isinstance(data, list) else [data]
        out = []
        for obj in items:
            schema = obj.get("schema") if isinstance(obj, dict) else None
            if schema == "t1c-tweet/1":
                errs = validate_tweet(obj)
            elif schema == "t1c-dm/1":
                errs = validate_dm(obj)
            elif schema == "t1c-profile/1":
                errs = validate_profile(obj)
            elif schema == "t1c-follow/1":
                errs = validate_follow(obj)
            else:
                errs = ["unknown_schema"]
            out.append({"id": obj.get("id") if isinstance(obj, dict) else None, "ok": len(errs) == 0, "errors": errs})
        print(json.dumps({"results": out, "ok": all(r["ok"] for r in out)}))
        return 0 if all(r["ok"] for r in out) else 1
    if cmd == "trend":
        now_utc = None
        if "--now" in argv:
            now_utc = argv[argv.index("--now") + 1]
        rows = []
        with open(argv[2], "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        if now_utc is None:
            now_utc = max(r.get("created_utc", "1970-01-01T00:00:00Z") for r in rows)
        print(json.dumps({"trends": trend_score(rows, now_utc)}))
        return 0
    sys.stderr.write("unknown command\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
