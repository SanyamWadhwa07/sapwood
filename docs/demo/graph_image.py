#!/usr/bin/env python3
"""Draw a demo vault's note graph (notes linked to their topic hubs), coloured by tier the way
setup colours Obsidian's graph view. Writes an SVG; render it to PNG with any browser.

    python docs/demo/graph_image.py "D:/Sapwood Demo" docs/assets/graph.svg
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "sapwood", "scripts"))

import _common as c  # noqa: E402
import obsidian  # noqa: E402

COLOURS = {q.strip("[]").split(":")[1]: "#%06X" % rgb for q, rgb in obsidian.GROUPS}
COLOURS["hub"] = "#%06X" % obsidian.HUB_COLOUR
W, H = 1200, 720


def layout(nodes, edges, iters=600, seed=5):
    rng = random.Random(seed)
    pos = {n: [rng.uniform(-1, 1) * W / 3, rng.uniform(-1, 1) * H / 3] for n in nodes}
    k = math.sqrt(W * H / len(nodes)) * 0.8
    temp = W / 8
    for _ in range(iters):
        disp = {n: [0.0, 0.0] for n in nodes}
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                d = math.hypot(dx, dy) or 0.01
                f = k * k / d
                disp[a][0] += dx / d * f
                disp[a][1] += dy / d * f
                disp[b][0] -= dx / d * f
                disp[b][1] -= dy / d * f
        for a, b in edges:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            d = math.hypot(dx, dy) or 0.01
            f = d * d / k
            disp[a][0] -= dx / d * f
            disp[a][1] -= dy / d * f
            disp[b][0] += dx / d * f
            disp[b][1] += dy / d * f
        for n in nodes:
            dx, dy = disp[n]
            d = math.hypot(dx, dy) or 0.01
            pos[n][0] += dx / d * min(d, temp) - pos[n][0] * 0.004
            pos[n][1] += dy / d * min(d, temp) - pos[n][1] * 0.007
        temp *= 0.992
    return pos


def main(vault, out):
    notes = c.load_notes(os.path.join(vault, "notes"))
    nodes, edges, colour, size = [], [], {}, {}
    for n in notes:
        nodes.append(n["stem"])
        tier = "quarantined" if n["trust"] == "quarantined" else (n["tier"] or "cold")
        colour[n["stem"]] = COLOURS[tier]
        size[n["stem"]] = 9 if tier in ("pinned", "hot") else 7
        for t in n["topics"]:
            hub = "topic:" + t
            if hub not in colour:
                nodes.append(hub)
                colour[hub] = COLOURS["hub"]
                size[hub] = 13
            edges.append((n["stem"], hub))
        for s in n["supersedes"]:
            edges.append((n["stem"], s))
    hubs = [n for n in nodes if n.startswith("topic:")]
    tethers = [(h, "__centre__") for h in hubs]  # a centring force, like Obsidian's; not drawn
    pos = layout(nodes + ["__centre__"], edges + tethers)
    pos.pop("__centre__")
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    sx = (W - 120) / (max(xs) - min(xs))
    sy = (H - 170) / (max(ys) - min(ys))
    s = min(sx, sy)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def xy(n):
        return W / 2 + (pos[n][0] - cx) * s, (H - 50) / 2 + (pos[n][1] - cy) * s

    font = 'font-family="Segoe UI, system-ui, sans-serif"'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">' % (W, H, W, H),
             '<rect width="100%" height="100%" fill="#1E1E1E"/>']  # Obsidian's dark graph background
    for a, b in edges:
        if a in pos and b in pos:
            (x1, y1), (x2, y2) = xy(a), xy(b)
            parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#3C3C3C" stroke-width="1.2"/>'
                         % (x1, y1, x2, y2))
    for n in sorted(nodes, key=lambda n: size[n]):
        x, y = xy(n)
        parts.append('<circle cx="%.1f" cy="%.1f" r="%d" fill="%s"/>' % (x, y, size[n], colour[n]))
        if n.startswith("topic:"):
            parts.append('<text x="%.1f" y="%.1f" fill="#C8C8C8" %s font-size="15" text-anchor="middle">%s</text>'
                         % (x, y - 20, font, n[6:]))
    x0 = 40
    for label, key in (("pinned", "pinned"), ("hot", "hot"), ("warm", "warm"), ("cold", "cold"), ("archive", "archive"),
                       ("waiting for review", "quarantined"), ("topic hub", "hub")):
        parts.append('<circle cx="%d" cy="%d" r="7" fill="%s"/>' % (x0, H - 28, COLOURS[key]))
        parts.append('<text x="%d" y="%d" fill="#C8C8C8" %s font-size="15">%s</text>' % (x0 + 14, H - 23, font, label))
        x0 += 44 + 8 * len(label)
    parts.append("</svg>")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))
    print(out, len(nodes), "nodes", len(edges), "edges")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
