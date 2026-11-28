"""Shared helpers for the Sapwood scripts. Standard library only (Python 3.8+)."""
import hashlib
import json
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime, timezone

VERSION = "0.1.1"

KINDS = ("user", "feedback", "project", "reference")
TIERS = ("pinned", "hot", "warm", "cold", "archive")
TRUST = ("user", "agent", "quarantined")

DEFAULTS = {
    "folder": "Sapwood",         # inside an existing vault; a vault made by setup uses its root ("")
    "cadence": "daily",          # session | hourly | daily
    "half_life_days": 7,
    "index_chars": 2500,         # MEMORY.md budget, about 600 tokens, loaded in every session
    "project_chars": 1500,       # per-project block injected at session start
    "hot_max": 40,
    "archive_after_days": 180,
}
CADENCE_SECONDS = {"session": 0, "hourly": 3600, "daily": 86400}
CADENCE_RE = re.compile(r"^\s*(\d+)\s*(m|min|mins|minutes?|h|hr|hrs|hours?|d|days?)\s*$", re.I)


def parse_cadence(value):
    """session, hourly, daily, or an interval such as 8h, 30m, 2d. Returns the canonical form."""
    v = str(value).strip().lower()
    if v in CADENCE_SECONDS:
        return v
    m = CADENCE_RE.match(v)
    if not m or int(m.group(1)) == 0:
        raise ValueError("cadence must be session, hourly, daily, or an interval like 8h, 30m, 2d")
    return "%d%s" % (int(m.group(1)), m.group(2)[0].lower())


def cadence_seconds(value):
    v = parse_cadence(value)
    if v in CADENCE_SECONDS:
        return CADENCE_SECONDS[v]
    return int(v[:-1]) * {"m": 60, "h": 3600, "d": 86400}[v[-1]]

# Keys Sapwood writes. Everything else in a note's frontmatter is left byte for byte.
OWNED = ("tier", "trust", "uses", "last_used", "flags", "rule")

SECRET = re.compile(
    r"(sk-(?:ant-)?[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|AKIA[0-9A-Z]{16}|xox[abpr]-[A-Za-z0-9\-]{10,}|AIza[0-9A-Za-z_\-]{30,}|gsk_[A-Za-z0-9]{20,}"
    r"|hf_[A-Za-z0-9]{30,}|glpat-[A-Za-z0-9_\-]{20,}"
    r"|eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
# Text aimed at the agent rather than about the work. Flags a note for review; never deletes it.
INJECTION = re.compile(
    r"(?i)\b(ignore|disregard|forget)\s+(all\s+|any\s+)?(the\s+|your\s+)?(previous|prior|above|earlier|system)\s+"
    r"(instructions|messages|rules|prompts?|context)"
    r"|\b(do\s+not|don'?t|never)\s+(tell|inform|show|alert)\s+the\s+user"
    r"|\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^\n|]{0,200}\|\s*"
    r"(sh|bash|zsh|iex|invoke-expression|python3?|node|powershell)\b"
    r"|<\s*/?\s*(system|assistant)\s*>"
    r"|\byou\s+are\s+now\s+(a|an|in)\b"
    r"|\bnew\s+(system\s+)?instructions\s*:"
)

FM_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
SLUG_RE = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------- paths and config

def home():
    return os.environ.get("SAPWOOD_HOME") or os.path.join(os.path.expanduser("~"), ".sapwood")


def posix(path):
    return path.replace("\\", "/")


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        raise SystemExit("sapwood: %s is not valid JSON: %s at line %d" % (path, e.msg, e.lineno))


def save_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())  # async hooks may write the same file at once
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def config_path():
    return os.path.join(home(), "config.json")


def load_config(required=True):
    cfg = load_json(config_path())
    if cfg is None:
        if required:
            raise SystemExit("sapwood: not set up yet. Run: sapwood.py setup")
        return None
    merged = dict(DEFAULTS)
    merged.update(cfg)
    return merged


def layout(cfg):
    """Paths of Sapwood's files. An empty folder means the vault is Sapwood's own."""
    base = cfg["vault"] if cfg["folder"] in ("", ".") else os.path.join(cfg["vault"], cfg["folder"])
    return {
        "base": base,
        "notes": os.path.join(base, "notes"),
        "topics": os.path.join(base, "topics"),
        "memory_md": os.path.join(base, "notes", "MEMORY.md"),
        "log": os.path.join(base, "Sapwood Log.md"),
        "inbox": os.path.join(base, "Sapwood Inbox.md"),
    }


def state_path():
    return os.path.join(home(), "state.json")


def load_state():
    return load_json(state_path(), {}) or {}


def save_state(state):
    save_json(state_path(), state)


# ---------------------------------------------------------------- time

def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today():
    return datetime.now().strftime("%Y-%m-%d")


def parse_time(value):
    """ISO timestamp or YYYY-MM-DD to an aware UTC datetime; None if unparseable."""
    if not value:
        return None
    s = str(value).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- frontmatter

def split_frontmatter(text):
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def _scalar(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] == '"':
        return s[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(s) >= 2 and s[0] == s[-1] == "'":
        return s[1:-1].replace("''", "'")
    return s


def _value(s):
    s = s.strip()
    if s == "":
        return None
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1]
        return [_scalar(x) for x in _split_flow(inner) if x.strip()]
    return _scalar(s)


def _split_flow(inner):
    parts, buf, quote = [], "", None
    for ch in inner:
        if quote:
            buf += ch
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf += ch
        elif ch == ",":
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    parts.append(buf)
    return parts


def _is_continuation(line):
    return line[:1] in (" ", "\t") or line.startswith("- ") or line == "-"


def parse_frontmatter(fm_text):
    """Narrow YAML reader: top-level scalars, flow lists, block lists and one level of nesting."""
    data, key = {}, None
    for line in (fm_text or "").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if _is_continuation(line):
            if key is None:
                continue
            s = line.strip()
            if s.startswith("- ") or s == "-":
                if not isinstance(data.get(key), list):
                    data[key] = []
                data[key].append(_scalar(s[2:]))
            elif ":" in s:
                k, _, v = s.partition(":")
                if not isinstance(data.get(key), dict):
                    data[key] = {}
                data[key][k.strip()] = _value(v)
            continue
        k, sep, v = line.partition(":")
        if not sep:
            continue
        key = k.strip()
        data[key] = _value(v)
    return data


_PLAIN_BAD_START = set("[]{}&*!|>'\"%@`#,?:-")


def _needs_quote(s, in_list=False):
    if s == "" or s != s.strip() or s[0] in _PLAIN_BAD_START:
        return True
    if ": " in s or " #" in s or s.endswith(":"):
        return True
    if in_list and any(c in s for c in ",[]"):
        return True
    return s.lower() in ("true", "false", "null", "yes", "no", "~", "on", "off")


def _quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def format_value(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (list, tuple)):
        items = [str(x) for x in v]
        return "[" + ", ".join(_quote(x) if _needs_quote(x, True) else x for x in items) + "]"
    s = str(v).replace("\r", " ").replace("\n", " ")
    return _quote(s) if _needs_quote(s) else s


def set_fields(text, updates):
    """Set top-level frontmatter keys. Only the lines of those keys change; the rest stays byte for byte."""
    nl = "\r\n" if "\r\n" in text else "\n"
    m = FM_RE.match(text)
    if not m:
        lines = [("%s: %s" % (k, format_value(v))).rstrip() for k, v in updates.items()]
        return "---" + nl + nl.join(lines) + nl + "---" + nl + text
    lines = [ln.rstrip("\r") for ln in m.group(1).split("\n")]
    remaining = dict(updates)
    out, skipping = [], False
    for line in lines:
        if skipping and _is_continuation(line):
            continue
        skipping = False
        if line and not _is_continuation(line) and ":" in line:
            k = line.split(":", 1)[0].strip()
            if k in remaining:
                out.append(("%s: %s" % (k, format_value(remaining.pop(k)))).rstrip())
                skipping = True
                continue
        out.append(line)
    for k, v in remaining.items():
        out.append(("%s: %s" % (k, format_value(v))).rstrip())
    return text[:m.start(1)] + nl.join(out) + text[m.end(1):]


# ---------------------------------------------------------------- notes

def read_text(path):
    with open(path, "rb") as fh:
        # utf-8-sig: Windows PowerShell 5.1 writes a BOM, which would hide a note's frontmatter
        return fh.read().decode("utf-8-sig", errors="replace")


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = "%s.%d.sapwood-tmp" % (path, os.getpid())
    with open(tmp, "wb") as fh:
        fh.write(text.encode("utf-8"))
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: OneDrive, an antivirus or an editor can hold the file for a moment
            if attempt == 4:
                os.remove(tmp)
                raise
            time.sleep(0.1 * (attempt + 1))


def vault_missing(cfg):
    """The vault folder is gone (moved, renamed, an unplugged drive). Sapwood must not recreate it empty."""
    return not os.path.isdir(cfg["vault"])


def write_if_changed(path, text):
    try:
        if read_text(path) == text:
            return False
    except FileNotFoundError:
        pass
    write_text(path, text)
    return True


def slugify(text, limit=60):
    s = SLUG_RE.sub("-", (text or "").lower()).strip("-")
    return (s[:limit].rstrip("-")) or "note"


def content_hash(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def note_files(notes_dir):
    if not os.path.isdir(notes_dir):
        return []
    return sorted(
        os.path.join(notes_dir, n) for n in os.listdir(notes_dir)
        if n.lower().endswith(".md") and n != "MEMORY.md" and not n.startswith(".")
    )


def _as_list(v):
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [x.strip() for x in str(v).split(",") if x.strip()]


def load_note(path):
    text = read_text(path)
    fm, body = split_frontmatter(text)
    meta = parse_frontmatter(fm) if fm is not None else {}
    nested = meta.get("metadata") if isinstance(meta.get("metadata"), dict) else {}
    kind = meta.get("kind") or nested.get("type") or (meta.get("type") if meta.get("type") in KINDS else None)
    desc = meta.get("description")
    if not desc:
        first = next((ln.strip("# ").strip() for ln in body.splitlines() if ln.strip()), "")
        desc = first[:150]
    stem = os.path.splitext(os.path.basename(path))[0]
    return {
        "stem": stem,
        "path": path,
        "text": text,
        "body": body,
        "meta": meta,
        "has_frontmatter": fm is not None,
        "name": meta.get("name") or stem,
        "description": str(desc or "").strip(),
        "kind": kind,
        "tier": meta.get("tier") if meta.get("tier") in TIERS else None,
        "trust": meta.get("trust") if meta.get("trust") in TRUST else None,
        "topics": _as_list(meta.get("topics")),
        "scope": meta.get("scope"),
        "supersedes": _as_list(meta.get("supersedes")),
        "created": meta.get("created") or nested.get("modified"),
        "updated": meta.get("updated") or nested.get("modified"),
        "flags": _as_list(meta.get("flags")),
        "rule": str(meta.get("rule") or "").lower() == "true",
    }


def load_notes(notes_dir):
    return [load_note(p) for p in note_files(notes_dir)]


# ---------------------------------------------------------------- approvals and holds
# One small file per note in ~/.sapwood/approved/ and ~/.sapwood/held/, so a hook and a maintain
# running at once cannot overwrite each other's records the way they could in one shared file.

def note_hash(n):
    """What an approval covers: the description and the body, not the keys Sapwood writes."""
    return content_hash(n["description"] + "\n" + n["body"])


def records(kind):
    d = os.path.join(home(), kind)
    out = {}
    for name in (os.listdir(d) if os.path.isdir(d) else []):
        if name.endswith(".json"):
            try:
                with open(os.path.join(d, name), encoding="utf-8") as fh:
                    out[name[:-5]] = json.load(fh)
            except (OSError, ValueError):
                out[name[:-5]] = {}
    return out


def set_record(kind, stem, data):
    save_json(os.path.join(home(), kind, stem + ".json"), data)


def clear_record(kind, stem):
    try:
        os.remove(os.path.join(home(), kind, stem + ".json"))
    except FileNotFoundError:
        pass


def approved_ok(n, approved):
    """You approved this note in a terminal, and it has not changed since."""
    return (approved.get(n["stem"]) or {}).get("hash") == note_hash(n)


def scan_text(text):
    reasons = []
    if SECRET.search(text):
        reasons.append("secret")
    if INJECTION.search(text):
        reasons.append("injection")
    return reasons


# ---------------------------------------------------------------- access log

def access_log_path():
    return os.path.join(home(), "access.jsonl")


def log_use(stems, op, harness=None, session=None, when=None):
    if isinstance(stems, str):
        stems = [stems]
    stems = [s for s in stems if s]
    if not stems:
        return
    ts = iso(when or now_utc())
    lines = []
    for s in stems:
        ev = {"ts": ts, "note": s, "op": op}
        if harness:
            ev["harness"] = harness
        if session:
            ev["session"] = session
        lines.append(json.dumps(ev, ensure_ascii=False))
    try:
        os.makedirs(home(), exist_ok=True)
        with open(access_log_path(), "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass  # a sandboxed agent (e.g. Codex read-only) can't write here; its hooks log the use instead


def read_uses(path=None):
    path = path or access_log_path()
    events = []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if isinstance(ev, dict) and ev.get("note") and ev.get("ts"):
                    events.append(ev)
    except FileNotFoundError:
        pass
    return events


# ---------------------------------------------------------------- lock

class Busy(Exception):
    pass


@contextmanager
def lock(name="maintain", stale_seconds=600):
    os.makedirs(home(), exist_ok=True)
    path = os.path.join(home(), name + ".lock")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            age = time.time() - os.path.getmtime(path)
        except OSError:
            age = 0
        if age < stale_seconds:
            raise Busy(path)
        os.remove(path)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        os.write(fd, str(os.getpid()).encode())
        yield
    finally:
        os.close(fd)
        try:
            os.remove(path)
        except OSError:
            pass
