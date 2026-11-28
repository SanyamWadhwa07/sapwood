# Sapwood site: design

**Idea: amber in heartwood.** A dark, warm wood ground; text the colour of fresh sapwood; one rationed
accent, amber resin. The only other colours are the five tier colours, and they appear only where
they mean a tier: the tree-ring diagram, the legend, the Obsidian screenshot.

## Colour

| Token | Hex | Use |
|---|---|---|
| `--heartwood` | `#1E1610` | page background |
| `--bark` | `#2A1F17` | code blocks, the ring diagram's disc |
| `--grain` | `#3D2E22` | hairlines, table rules, borders |
| `--sapwood` | `#F1E7D3` | body text and headings |
| `--dust` | `#B5A48A` | secondary text (contrast 7.2:1 on heartwood) |
| `--resin` | `#E9A83A` | primary action, links, focus ring; nowhere decorative |
| `--t-pinned` | `#E9A83A` | pinned (the same resin) |
| `--t-hot` | `#6FCB8F` | hot |
| `--t-warm` | `#3E9A64` | warm |
| `--t-cold` | `#2E6E4D` | cold |
| `--t-archive` | `#7A6A58` | archive |
| `--t-quarantine` | `#E0614F` | waiting for review |

No gradients, no glows, no shadows. Depth comes from the bark surface against the heartwood ground.

## Type

- **Zilla Slab** 600 for headings, tracking -0.02em at display sizes. A slab with the solidity of
  timber; it is the voice of the page.
- **IBM Plex Sans** 400/500 for body, 18px / 1.6, measure under 70 characters.
- **IBM Plex Mono** 400 for commands, note names and the index excerpt. Never for decorative labels.
- Sentence case everywhere. No all-caps labels, no eyebrow text above headings.

## Layout

- One column, left-aligned, max 1120px, 24px gutters on phones.
- The hero splits: text left, the tree-ring diagram right; below 900px the diagram follows the text.
- Sections are separated by space and a single grain hairline, not by cards.
- Numbers only where the content is a sequence (the install steps).

## The one memorable thing

The hero's tree-ring diagram is the product, drawn. Rings from the bark inward: pinned, hot, warm,
cold, archive. Each dot is a note. "Use a note" pulls a note out to the living sapwood; "Let a week
pass" lets every note settle one ring deeper. Beside it, the index an agent would load updates to
match. It plays one short sequence on load and then waits for the reader; with reduced motion it
does not animate at all.

## Components

- Primary button: resin fill, heartwood text, 6px radius. Secondary: grain outline, sapwood text.
- Code block: bark fill, 1px grain border, mono text, a "Copy" button that changes to "Copied".
- Tables: grain hairlines between rows only, numbers right-aligned in tabular figures.
- Focus: 2px resin outline, 3px offset, on every interactive element.

## Writing

Plain, specific, second person. Say what a thing does, then stop. Every number on the page links to
the eval that produced it. No superlatives.
