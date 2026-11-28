"""A new vault for Sapwood, with an optional starter pack of one theme and a few community plugins.

Files come from each project's latest GitHub release (the same files Obsidian's own installer
fetches), or for themes without release assets, from the repository's default branch. Obsidian asks
you to trust the vault before any community plugin runs.
"""
import json
import os
import urllib.parse
import urllib.request

import _common as c

THEMES = {
    "minimal": ("Minimal", "kepano/obsidian-minimal", "Quiet, fast, the most used theme. Pairs with Minimal Theme Settings."),
    "everforest": ("Everforest Enchanted", "fireisgood/obsidian-everforest-enchanted", "Soft forest greens."),
    "flexoki": ("Flexoki", "kepano/flexoki-obsidian", "Warm ink-on-paper colours."),
    "things": ("Things", "colineckert/obsidian-things", "Friendly, rounded, light and dark."),
    "catppuccin": ("Catppuccin", "catppuccin/obsidian", "Pastel, four flavours."),
}
# key: (plugin id, GitHub repo, display name, what it is for)
PLUGINS = {
    "git": ("obsidian-git", "vinzent03/obsidian-git", "Git", "Version history and backup of your memory."),
    "omnisearch": ("omnisearch", "scambier/obsidian-omnisearch", "Omnisearch", "Full-text search that ranks well."),
    "style-settings": ("obsidian-style-settings", "obsidian-community/obsidian-style-settings", "Style Settings",
                       "Adjust the theme's colours and fonts."),
    "minimal-settings": ("obsidian-minimal-settings", "kepano/obsidian-minimal-settings", "Minimal Theme Settings",
                         "Settings for the Minimal theme."),
    "code-styler": ("code-styler", "mayurankv/Obsidian-Code-Styler", "Code Styler",
                    "Line numbers, titles and themes for code blocks."),
    "advanced-tables": ("table-editor-obsidian", "tgrosinger/advanced-tables-obsidian", "Advanced Tables",
                        "Edit Markdown tables quickly."),
    "dataview": ("dataview", "blacksmithgu/obsidian-dataview", "Dataview", "Query notes by their properties."),
    "hover-editor": ("obsidian-hover-editor", "nothingislost/obsidian-hover-editor", "Hover Editor",
                     "Preview and edit a linked note in a popover."),
    "switcher-plus": ("darlal-switcher-plus", "darlal/obsidian-switcher-plus", "Quick Switcher++",
                      "Jump to notes, headings and symbols."),
    "templater": ("templater-obsidian", "silentvoid13/Templater", "Templater", "Templates with variables and scripts."),
    "extended-graph": ("extended-graph", "elsatam/obsidian-extended-graph", "Extended Graph",
                       "More control over the graph view."),
    "recent-files": ("recent-files-obsidian", "tgrosinger/recent-files-obsidian", "Recent Files",
                     "A list of recently opened notes."),
    "linter": ("obsidian-linter", "platers/obsidian-linter", "Linter", "Keep Markdown and frontmatter tidy."),
}
PACKS = {
    "coder": ("minimal", ("git", "omnisearch", "style-settings", "minimal-settings", "code-styler", "advanced-tables",
                          "dataview", "hover-editor", "switcher-plus", "templater"),
              "For people who live in code: Minimal, git history, fast search, code blocks, tables, queries."),
    "forest": ("everforest", ("git", "omnisearch", "style-settings", "code-styler", "hover-editor", "extended-graph",
                              "recent-files"),
               "Forest greens and a richer graph, to watch memory grow."),
    "paper": ("flexoki", ("git", "omnisearch", "advanced-tables", "linter", "templater"),
              "Warm paper colours, tidy Markdown."),
    "bare": ("minimal", ("git",), "Minimal and git history, nothing else."),
}
DEFAULT_PACK = "coder"
UA = {"User-Agent": "sapwood-setup"}

HOME_NOTE = """# Sapwood

This vault is the long-term memory your coding agents share. Agents read and write the notes in
`notes/`; you can read, edit and link them like any other notes.

- `notes/MEMORY.md` is what agents see first. Sapwood regenerates it; lines you add become notes.
- `Sapwood.base` is the dashboard: what is loaded now, everything by tier, what waits for review.
- `Sapwood Log.md` records every tier change, quarantine and approval.
- `Sapwood Inbox.md` holds consolidation proposals, if you turned consolidation on.

In the graph view, violet notes are rules you set (and pinned notes), green are hot, orange are warm,
blue are cold, grey are archived, pink are waiting for your review, and brown nodes are topic hubs.
`sapwood.py rule <name>` makes a note a rule every agent follows.
"""


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def release_file(repo, name):
    return fetch("https://github.com/%s/releases/latest/download/%s" % (repo, name))


def install_plugin(vault, key, fetcher=None):
    fetcher = fetcher or release_file
    pid, repo, _, _ = PLUGINS[key]
    dest = os.path.join(vault, ".obsidian", "plugins", pid)
    files = {"manifest.json": fetcher(repo, "manifest.json"), "main.js": fetcher(repo, "main.js")}
    manifest = json.loads(files["manifest.json"].decode("utf-8"))
    if manifest.get("id") != pid:
        raise SystemExit("sapwood: %s's release manifest says id %r, expected %r; not installing"
                         % (repo, manifest.get("id"), pid))
    try:
        files["styles.css"] = fetcher(repo, "styles.css")
    except OSError:
        pass
    os.makedirs(dest, exist_ok=True)
    for name, data in files.items():
        with open(os.path.join(dest, name), "wb") as fh:
            fh.write(data)
    return pid, sum(len(d) for d in files.values())


def install_theme(vault, key, fetcher=None):
    fetcher = fetcher or release_file
    name, repo, _ = THEMES[key]
    try:
        manifest, css = fetcher(repo, "manifest.json"), fetcher(repo, "theme.css")
    except OSError:
        raw = "https://raw.githubusercontent.com/%s/HEAD/" % repo
        manifest, css = fetch(raw + "manifest.json"), fetch(raw + "theme.css")
    name = json.loads(manifest.decode("utf-8")).get("name") or name
    dest = os.path.join(vault, ".obsidian", "themes", name)
    os.makedirs(dest, exist_ok=True)
    for fname, data in (("manifest.json", manifest), ("theme.css", css)):
        with open(os.path.join(dest, fname), "wb") as fh:
            fh.write(data)
    return name, len(manifest) + len(css)


def resolve_pack(pack=None, theme=None, plugins=None):
    """(theme, plugins) from a pack name, overridden by an explicit theme or plugin list. "none" clears."""
    base_theme, base_plugins = (None, ())
    if pack and pack != "none":
        if pack not in PACKS:
            raise SystemExit("sapwood: unknown pack %r. Choose: %s" % (pack, ", ".join(PACKS)))
        base_theme, base_plugins, _ = PACKS[pack]
    if theme is not None:
        base_theme = None if theme == "none" else theme
    if plugins is not None:
        base_plugins = () if plugins in ("", "none") else tuple(p.strip() for p in plugins.split(",") if p.strip())
    if base_theme and base_theme not in THEMES:
        raise SystemExit("sapwood: unknown theme %r. Choose: %s" % (base_theme, ", ".join(THEMES)))
    unknown = [p for p in base_plugins if p not in PLUGINS]
    if unknown:
        raise SystemExit("sapwood: unknown plugin %s. Choose from: %s" % (", ".join(unknown), ", ".join(PLUGINS)))
    return base_theme, tuple(base_plugins)


def describe():
    lines = ["Packs for a new vault (a theme plus plugins; --pack <name>, or --pack none):"]
    for k, (theme, plugins, blurb) in PACKS.items():
        lines.append("  %-7s %s Theme: %s. Plugins: %s." % (k, blurb, THEMES[theme][0],
                                                            ", ".join(PLUGINS[p][2] for p in plugins)))
    lines.append("Or choose yourself with --theme <%s|none> and --plugins <a,b,...|none>:" % "|".join(THEMES))
    lines += ["  %-16s %s: %s" % (k, v[2], v[3]) for k, v in PLUGINS.items()]
    lines.append("Everything downloads from each project's GitHub releases. Obsidian asks you to trust the vault "
                 "before plugins run.")
    return "\n".join(lines)


def create_vault(vault, theme=None, plugins=(), fetcher=None):
    """Create a vault folder Obsidian can open. Returns what was installed."""
    obs = os.path.join(vault, ".obsidian")
    os.makedirs(obs, exist_ok=True)
    report = {"theme": None, "plugins": [], "bytes": 0}
    appearance = {"theme": "system"}
    if theme:
        name, size = install_theme(vault, theme, fetcher)
        appearance["cssTheme"] = name
        report.update(theme=name, bytes=report["bytes"] + size)
    enabled = []
    for key in plugins:
        pid, size = install_plugin(vault, key, fetcher)
        enabled.append(pid)
        report["plugins"].append(pid)
        report["bytes"] += size
    c.save_json(os.path.join(obs, "appearance.json"), appearance)
    if enabled:
        c.save_json(os.path.join(obs, "community-plugins.json"), enabled)
    home = os.path.join(vault, "Sapwood.md")
    if not os.path.exists(home):
        c.write_text(home, HOME_NOTE)
    return report


def open_uri(vault):
    return "obsidian://open?path=" + urllib.parse.quote(os.path.abspath(vault))
