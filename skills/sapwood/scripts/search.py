"""Recall over notes: SQLite FTS5 with BM25, plus optional CPU embeddings fused by reciprocal rank.

Embeddings switch on when `model2vec` is installed (pip install model2vec). Without it, keyword
search only. No network calls at query time; the model downloads once on first use.
"""
import math
import os
import re
import sqlite3

from _common import content_hash, home, layout, load_notes

STOP = set("""a an and are as at be but by can did do does for from had has have how i if in into is it its
me my no not of on or our so than that the their them then there these they this to was we were what when
where which who why will with you your about after again all also any because been before being both each
just more most other over same should some such only own very would could""".split())
TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-']*")
RRF_K = 60
EMBED_MODEL = os.environ.get("SAPWOOD_EMBED_MODEL", "minishlab/potion-base-8M")
_MODEL = None


def index_path():
    return os.path.join(home(), "index.sqlite")


def vectors_path():
    return os.path.join(home(), "vectors.npz")


def tokens(text):
    return [t for t in (m.group(0).lower().strip("'-") for m in TOKEN_RE.finditer(text or ""))
            if len(t) > 1 and t not in STOP]


def _row(n, tiers):
    return (n["stem"], str(n["name"]), n["description"], " ".join(n["topics"]), n["body"],
            tiers.get(n["stem"], n["tier"] or "cold"), n["trust"] or "agent")


def build_index(notes, tiers, vectors=True):
    """Rebuild the FTS5 index (and the embedding cache if available). Skips quietly when a reader holds it."""
    path = index_path()
    tmp = "%s.%d.tmp" % (path, os.getpid())
    os.makedirs(home(), exist_ok=True)
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    try:
        con.execute("CREATE VIRTUAL TABLE notes USING fts5(stem, name, description, topics, body, "
                    "tier UNINDEXED, trust UNINDEXED, tokenize='porter unicode61')")
        con.executemany("INSERT INTO notes VALUES (?,?,?,?,?,?,?)", [_row(n, tiers) for n in notes])
        con.commit()
    except sqlite3.OperationalError:
        con.close()
        os.remove(tmp)
        return False
    con.close()
    try:
        os.replace(tmp, path)
    except PermissionError:
        os.remove(tmp)
        return False
    if vectors:
        update_vectors(notes)
    return True


def _fts_query(query):
    toks = tokens(query)
    return " OR ".join('"%s"' % t.replace('"', "") for t in toks) if toks else None


def search_fts(query, limit, include_archive):
    q = _fts_query(query)
    if q is None or not os.path.isfile(index_path()):
        return None
    con = sqlite3.connect(index_path())
    try:
        rows = con.execute(
            "SELECT stem, description, tier, trust, bm25(notes, 3.0, 3.0, 5.0, 4.0, 1.0) AS r FROM notes "
            "WHERE notes MATCH ? ORDER BY r LIMIT ?", (q, limit * 4)).fetchall()
    except sqlite3.OperationalError:
        return None
    finally:
        con.close()
    out = [{"stem": s, "description": d, "tier": t, "trust": tr, "score": -r} for s, d, t, tr, r in rows
           if include_archive or t != "archive"]
    return out[:limit * 2]


def bm25_rank(query, notes, tiers, limit, include_archive, k1=1.2, b=0.75):
    """Pure-Python BM25 over the same fields. Used when FTS5 is missing, and as an eval baseline."""
    q = set(tokens(query))
    if not q:
        return []
    docs = []
    for n in notes:
        tier = tiers.get(n["stem"], n["tier"] or "cold")
        if not include_archive and tier == "archive":
            continue
        text = " ".join([n["stem"].replace("-", " ")] * 3 + [n["description"]] * 5 + [" ".join(n["topics"])] * 4
                        + [n["body"]])
        docs.append((n, tier, tokens(text)))
    if not docs:
        return []
    avg = sum(len(d[2]) for d in docs) / len(docs)
    df = {t: sum(1 for d in docs if t in d[2]) for t in q}
    scored = []
    for n, tier, toks in docs:
        s = 0.0
        for t in q:
            f = toks.count(t)
            if not f:
                continue
            idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(toks) / avg))
        if s > 0:
            scored.append({"stem": n["stem"], "description": n["description"], "tier": tier,
                           "trust": n["trust"] or "agent", "score": s})
    scored.sort(key=lambda r: -r["score"])
    return scored[:limit * 2]


# ---------------------------------------------------------------- optional embeddings

def model():
    global _MODEL
    if os.environ.get("SAPWOOD_EMBEDDINGS") == "0":
        return None
    if _MODEL is None:
        try:
            from model2vec import StaticModel
        except ImportError:
            _MODEL = False
            return None
        try:
            _MODEL = StaticModel.from_pretrained(EMBED_MODEL)
        except Exception:  # noqa: BLE001 - offline, a proxy, or a broken download: keyword search still works
            _MODEL = False
    return _MODEL or None


def _note_text(n):
    return "%s. %s. %s\n%s" % (n["stem"].replace("-", " "), n["description"], ", ".join(n["topics"]), n["body"][:2000])


def update_vectors(notes):
    m = model()
    if m is None:
        return False
    import numpy as np
    path = vectors_path()
    old = {}
    if os.path.isfile(path):
        with np.load(path, allow_pickle=False) as data:  # closes the file, or Windows can't replace it below
            for s, h, v in zip(data["stems"], data["hashes"], data["vectors"]):
                old[str(s)] = (str(h), v.copy())
    stems, hashes, vecs, todo = [], [], [], []
    for n in notes:
        h = content_hash(_note_text(n))
        stems.append(n["stem"])
        hashes.append(h)
        if n["stem"] in old and old[n["stem"]][0] == h:
            vecs.append(old[n["stem"]][1])
        else:
            vecs.append(None)
            todo.append(len(vecs) - 1)
    if todo:
        fresh = m.encode([_note_text(notes[i]) for i in todo])
        for i, v in zip(todo, fresh):
            vecs[i] = v
    if not vecs:
        return False
    mat = np.vstack(vecs).astype("float32")
    mat /= np.linalg.norm(mat, axis=1, keepdims=True) + 1e-9
    tmp = path + ".tmp.npz"
    np.savez(tmp, stems=np.array(stems), hashes=np.array(hashes), vectors=mat)
    os.replace(tmp, path)
    return True


def search_vectors(query, limit):
    m = model()
    if m is None or not os.path.isfile(vectors_path()):
        return None
    import numpy as np
    with np.load(vectors_path(), allow_pickle=False) as data:
        stems, vectors = data["stems"], data["vectors"]
    q = m.encode([query])[0].astype("float32")
    q /= np.linalg.norm(q) + 1e-9
    sims = vectors @ q
    order = np.argsort(-sims)[: limit * 4]
    return [(str(stems[i]), float(sims[i])) for i in order]


def fuse(keyword, semantic, by_stem, limit):
    """Reciprocal rank fusion of two ranked lists."""
    score = {}
    for rank, r in enumerate(keyword):
        score[r["stem"]] = score.get(r["stem"], 0.0) + 1.0 / (RRF_K + rank + 1)
    for rank, (stem, _) in enumerate(semantic):
        if stem in by_stem:
            score[stem] = score.get(stem, 0.0) + 1.0 / (RRF_K + rank + 1)
    ranked = sorted(score.items(), key=lambda kv: -kv[1])[:limit]
    return [dict(by_stem[s], score=v) for s, v in ranked]


# ---------------------------------------------------------------- entry point

def refresh(cfg, vectors=True):
    """Rebuild the index if a note changed after it was built. Other sessions and agents write notes
    all the time (Claude Code's own memory writes files directly), and those must be findable now,
    not after the next maintain. vectors=False keeps the prompt hook fast: no model load."""
    notes_dir = layout(cfg)["notes"]
    if not os.path.isdir(notes_dir):  # a moved vault or an unplugged drive: keep the index we have
        return
    try:
        built = os.path.getmtime(index_path())
        # >= because file times tick coarsely on some systems (about 4 ms on Linux): a tie may hide a change
        stale = os.path.getmtime(notes_dir) >= built or any(
            e.name.endswith(".md") and e.stat().st_mtime >= built for e in os.scandir(notes_dir))
    except OSError:
        stale = True
    if stale:
        build_index(load_notes(notes_dir), {}, vectors=vectors)
    elif vectors and os.path.isfile(vectors_path()) and os.path.getmtime(vectors_path()) < built:
        update_vectors(load_notes(notes_dir))  # the prompt hook rebuilt keywords only


def find(cfg, query, limit=5, include_archive=False, mode="auto"):
    """mode: auto (hybrid when embeddings exist), keyword, semantic."""
    refresh(cfg)
    notes = None
    keyword = search_fts(query, limit, include_archive) if mode != "semantic" else []
    if keyword is None:
        notes = load_notes(layout(cfg)["notes"])
        keyword = bm25_rank(query, notes, {}, limit, include_archive)
    semantic = search_vectors(query, limit) if mode in ("auto", "semantic") else None
    if not semantic:
        return keyword[:limit]
    notes = notes or load_notes(layout(cfg)["notes"])
    by_stem = {}
    for n in notes:
        tier = n["tier"] or "cold"
        if include_archive or tier != "archive":
            by_stem[n["stem"]] = {"stem": n["stem"], "description": n["description"], "tier": tier,
                                  "trust": n["trust"] or "agent"}
    for r in keyword:
        by_stem.setdefault(r["stem"], r)
    if mode == "semantic":
        return [dict(by_stem[s], score=v) for s, v in semantic if s in by_stem][:limit]
    return fuse(keyword, semantic, by_stem, limit)
