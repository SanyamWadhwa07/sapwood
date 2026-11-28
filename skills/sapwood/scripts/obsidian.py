"""Obsidian side: tier colours in the graph, a Bases dashboard, and the Obsidian CLI when it is available.

Sapwood never needs Obsidian to run. The CLI is used only when it is installed and the app is
already open, because any CLI command launches the app otherwise.
"""
import json
import os
import platform
import shutil
import subprocess

import _common as c

# First matching group wins in Obsidian, so quarantine comes first.
GROUPS = [
    ("[trust:quarantined]", 0xD9534F),
    ("[tier:pinned]", 0xE8A33D),
    ("[tier:hot]", 0x4CC38A),
    ("[tier:warm]", 0x2F9E6A),
    ("[tier:cold]", 0x1F5E43),
    ("[tier:archive]", 0x6B7280),
]
HUB_COLOUR = 0x9C7A4A


def graph_path(cfg):
    return os.path.join(cfg["vault"], ".obsidian", "graph.json")


def _folder(cfg):
    return c.posix(cfg["folder"]).strip("/")


def colour_groups(cfg):
    folder = _folder(cfg)
    groups = [{"query": 'path:"%s/notes" %s' % (folder, q), "color": {"a": 1, "rgb": rgb}} for q, rgb in GROUPS]
    groups.append({"query": 'path:"%s/topics"' % folder, "color": {"a": 1, "rgb": HUB_COLOUR}})
    return groups


def is_ours(group, cfg):
    return ('path:"%s/' % _folder(cfg)) in str(group.get("query", ""))


def graph_change(cfg, remove=False):
    path = graph_path(cfg)
    if not os.path.isdir(os.path.dirname(path)):
        return []
    try:
        old = c.read_text(path)
    except FileNotFoundError:
        old = None
    data = json.loads(old) if old and old.strip() else {}
    new = dict(data)
    kept = [g for g in data.get("colorGroups", []) if not is_ours(g, cfg)]
    new["colorGroups"] = kept if remove else colour_groups(cfg) + kept
    return [{"harness": "obsidian", "path": path, "old": old,
             "new": json.dumps(new, indent=2, ensure_ascii=False) + "\n", "meta": {}}]


def base_text(cfg):
    notes = "%s/notes" % _folder(cfg)
    cols = ["file.name", "note.description", "note.tier", "note.uses", "note.last_used", "note.kind", "note.trust"]
    lines = [
        "filters:",
        "  and:",
        '    - file.inFolder("%s")' % notes,
        '    - \'file.name != "MEMORY"\'',
        "properties:",
    ]
    for key, label in (("note.description", "Description"), ("note.tier", "Tier"), ("note.uses", "Uses"),
                       ("note.last_used", "Last used"), ("note.kind", "Kind"), ("note.trust", "Trust"),
                       ("note.flags", "Flags"), ("note.source", "Source")):
        lines += ["  %s:" % key, "    displayName: %s" % label]
    lines.append("views:")
    lines += ["  - type: table", "    name: Loaded now", "    filters:", "      or:",
              "        - 'tier == \"pinned\"'", "        - 'tier == \"hot\"'", "    order:"]
    lines += ["      - %s" % col for col in cols]
    lines += ["  - type: table", "    name: All memory", "    groupBy:", "      property: note.tier",
              "      direction: ASC", "    order:"]
    lines += ["      - %s" % col for col in cols]
    lines += ["  - type: table", "    name: Waiting for review", "    filters:", "      and:",
              "        - 'trust == \"quarantined\"'", "    order:"]
    lines += ["      - %s" % col for col in ("file.name", "note.flags", "note.description", "note.source")]
    return "\n".join(lines) + "\n"


def write_base(cfg):
    return c.write_if_changed(os.path.join(c.layout(cfg)["base"], "Sapwood.base"), base_text(cfg))


# ---------------------------------------------------------------- Obsidian CLI (optional)

def is_running():
    try:
        if platform.system() == "Windows":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Obsidian.exe", "/NH"],
                                 capture_output=True, text=True, timeout=10).stdout
            return "obsidian.exe" in out.lower()
        return subprocess.run(["pgrep", "-xi", "obsidian"], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def cli_ready():
    return shutil.which("obsidian") is not None and is_running()


def cli(cfg, *args, timeout=20):
    """Run an Obsidian CLI command against this vault. Returns stdout, or None if the CLI can't be used."""
    if not cli_ready():
        return None
    vault = os.path.basename(os.path.abspath(cfg["vault"]).rstrip("\\/"))
    try:
        out = subprocess.run(["obsidian", "vault=%s" % vault] + list(args), capture_output=True, text=True,
                             timeout=timeout, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def unresolved_links(cfg):
    """Broken [[links]] inside Sapwood's folder, via the CLI. None when the CLI is unavailable."""
    out = cli(cfg, "unresolved", "verbose")
    if out is None:
        return None
    prefix = _folder(cfg) + "/"
    return [ln.strip() for ln in out.splitlines() if prefix in ln.replace("\\", "/")]


def open_note(cfg, stem):
    rel = "%s/notes/%s.md" % (_folder(cfg), stem)
    return cli(cfg, "open", "path=%s" % rel) is not None
