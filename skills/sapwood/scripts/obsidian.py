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

# First matching group wins in Obsidian, so quarantine comes first. Hues keep their meaning (green
# hot, orange warm, blue cold, grey archive) and were chosen by searching for the largest CIEDE2000
# distance between every pair, in normal vision and simulated deuteranopia and protanopia. Each keeps
# at least 3:1 contrast on a dark graph background and 2.5:1 on a light one.
GROUPS = [
    ("[trust:quarantined]", 0xE2888A),
    ("[rule:true]", 0x8952E7),  # rules you set share the pinned colour: pinned notes are rules too
    ("[tier:pinned]", 0x8952E7),
    ("[tier:hot]", 0x1C7B00),
    ("[tier:warm]", 0xF28401),
    ("[tier:cold]", 0x509FCE),
    ("[tier:archive]", 0x72797A),
]
HUB_COLOUR = 0x9C7458


def graph_path(cfg):
    return os.path.join(cfg["vault"], ".obsidian", "graph.json")


def prefix(cfg):
    """Sapwood's folder as Obsidian writes paths: "Sapwood/" inside a vault, "" when the vault is its own."""
    folder = c.posix(cfg["folder"] or "").strip("/")
    return "" if folder in ("", ".") else folder + "/"


def colour_groups(cfg):
    p = prefix(cfg)
    groups = [{"query": 'path:"%snotes" %s' % (p, q), "color": {"a": 1, "rgb": rgb}} for q, rgb in GROUPS]
    groups.append({"query": 'path:"%stopics"' % p, "color": {"a": 1, "rgb": HUB_COLOUR}})
    return groups


def is_ours(group, cfg):
    q = str(group.get("query", ""))
    p = prefix(cfg)
    return q.startswith('path:"%snotes" [' % p) or q == 'path:"%stopics"' % p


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
    notes = prefix(cfg) + "notes"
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
    lines += ["  - type: table", "    name: Rules", "    filters:", "      and:",
              "        - 'rule == true'", "    order:"]
    lines += ["      - %s" % col for col in ("file.name", "note.description", "note.tier", "note.uses")]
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


def open_note(cfg, stem):
    return cli(cfg, "open", "path=%snotes/%s.md" % (prefix(cfg), stem)) is not None
