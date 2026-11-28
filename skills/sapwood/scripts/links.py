"""[[Wikilinks]] in memory notes, read the way Obsidian reads them: by file name, never by alias.

Claude Code names memory files `feedback_x.md` but links them by their `name:` (`[[feedback-x]]`),
and imported notes keep their old names as aliases. Obsidian resolves neither, so those links show
as dead ends. `relink` rewrites them to `[[file|name]]`, which reads the same and resolves.
"""
import os
import re

from _common import _as_list

CODE = re.compile(r"(```.*?```|~~~.*?~~~|<!--.*?-->|``[^`].*?``|`[^`\n]*`)", re.S)
WIKI = re.compile(r"(!?)\[\[([^\]\|#\n]+)(#[^\]\|\n]*)?(\|[^\]\n]*)?\]\]")


def _outside_code(text, fn):
    parts = CODE.split(text)
    return "".join(p if i % 2 else fn(p) for i, p in enumerate(parts))


def name_map(notes):
    """Lower-cased `name` and `aliases` of each note that are not some note's file name, to that note's stem.

    A name two notes share is left out: there is no way to tell which one a link meant.
    """
    stems = {n["stem"].lower() for n in notes}
    owners = {}
    for n in notes:
        for name in [n["name"]] + _as_list(n["meta"].get("aliases")):
            key = str(name).strip().lower()
            if key and key not in stems:
                owners.setdefault(key, set()).add(n["stem"])
    return {k: next(iter(v)) for k, v in owners.items() if len(v) == 1}


def relink(body, names):
    def fix(m):
        bang, target, heading, display = m.groups()
        stem = names.get(target.strip().lower())
        if stem is None:
            return m.group(0)
        return "%s[[%s%s|%s]]" % (bang, stem, heading or "", display[1:] if display else target)
    return _outside_code(body, lambda s: WIKI.sub(fix, s))


def missing(notes, vault):
    """(stem, target) for each link in a memory note that no file anywhere in the vault answers to."""
    known = set()
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            known.add(f.lower())
            if f.lower().endswith(".md"):
                known.add(f[:-3].lower())
    out = []
    for n in notes:
        for m in WIKI.finditer(CODE.sub("", n["body"])):
            target = m.group(2).strip()
            if os.path.basename(target).lower() not in known:
                out.append((n["stem"], target))
    return out
