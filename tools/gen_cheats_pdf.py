"""Generate Documentation/cheats.pdf -- rolling KiCad cheatsheet.

Each cheat is one function that returns (title, lines).  The shared renderer
handles pagination automatically -- when content overflows the bottom margin
the next line continues on a fresh page titled '<title> (cont.)'.  Add new
cheats by writing a new cheat_*() function and appending it to CHEATS.

Line type legend (for the list of (kind, text) tuples each cheat returns):
  h1   section heading (bold, large)
  h2   subsection heading (bold, blue)
  body plain text line
  bul  bullet line (leading dot added)
  cont bullet-continuation line - indents to match bullet text, NO dot
  mono monospace line (for GUI paths and hotkeys)
  gap  blank spacer
"""
from __future__ import annotations
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

sys.stdout.reconfigure(encoding="utf-8")

OUT = Path(__file__).resolve().parent.parent / "Documentation" / "cheats.pdf"

# Page layout ---------------------------------------------------------------
PAGE_W, PAGE_H = 8.5, 11.0
MARGIN_L       = 0.75
MARGIN_R       = 0.75
MARGIN_T       = 0.85
MARGIN_B       = 0.75

TITLE_SIZE    = 20
H1_SIZE       = 14
H2_SIZE       = 11
BODY_SIZE     = 9.5
MONO_SIZE     = 9.5
LINE_SPACING  = 0.22
BULLET_INDENT = 0.18


def _new_page(title: str):
    fig = plt.figure(figsize=(PAGE_W, PAGE_H))
    ax  = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, PAGE_W)
    ax.set_ylim(0, PAGE_H)
    ax.axis("off")

    ax.text(MARGIN_L, PAGE_H - MARGIN_T + 0.25, title,
            fontsize=TITLE_SIZE, weight="bold", va="bottom")
    ax.plot([MARGIN_L, PAGE_W - MARGIN_R],
            [PAGE_H - MARGIN_T, PAGE_H - MARGIN_T],
            color="#333333", linewidth=0.8)

    ax.text(PAGE_W / 2, MARGIN_B - 0.35,
            "xmitter KiCad cheatsheet - append new topics in tools/gen_cheats_pdf.py",
            ha="center", fontsize=7, color="#888888")

    return fig, ax


def _line_height(kind: str) -> float:
    """How much vertical space a line of this kind will consume, in inches."""
    if kind == "h1":   return 0.05 + 0.33
    if kind == "h2":   return 0.03 + 0.26
    if kind == "gap":  return 0.14
    return LINE_SPACING          # body / bul / cont / mono


def _emit_line(ax, x, y, kind, text):
    """Draw one line.  Returns the new y."""
    if kind == "h1":
        y -= 0.05
        ax.text(x, y, text, fontsize=H1_SIZE, weight="bold", va="top")
        y -= 0.33
    elif kind == "h2":
        y -= 0.03
        ax.text(x, y, text, fontsize=H2_SIZE, weight="bold", va="top",
                color="#003366")
        y -= 0.26
    elif kind == "body":
        ax.text(x, y, text, fontsize=BODY_SIZE, va="top")
        y -= LINE_SPACING
    elif kind == "bul":
        ax.text(x,                 y, "•",  fontsize=BODY_SIZE, va="top")
        ax.text(x + BULLET_INDENT, y, text, fontsize=BODY_SIZE, va="top")
        y -= LINE_SPACING
    elif kind == "cont":
        # Continuation of the bullet above: indent to match bullet-text
        # column, no marker.
        ax.text(x + BULLET_INDENT, y, text, fontsize=BODY_SIZE, va="top")
        y -= LINE_SPACING
    elif kind == "mono":
        ax.text(x, y, text, fontsize=MONO_SIZE, va="top",
                family="DejaVu Sans Mono", color="#222222")
        y -= LINE_SPACING
    elif kind == "gap":
        y -= 0.14
    return y


def render_cheat(pdf, title: str, lines):
    """Render a titled cheat across one or more pages.

    When the next line would overflow the bottom margin, close the current
    page and open a new one titled '<title> (cont.)'.  Headings (h1/h2) and
    their following body line are kept together: if a heading would be the
    last thing to fit on a page, it's bumped to the next page.
    """
    page_num     = 0
    fig, ax      = _new_page(title)
    x            = MARGIN_L
    y            = PAGE_H - MARGIN_T - 0.20
    bottom       = MARGIN_B + 0.10

    i = 0
    while i < len(lines):
        kind, text = lines[i]
        needed = _line_height(kind)

        # Keep heading with its next line: if h1 or h2 is followed by something
        # other than gap/another heading, require space for BOTH.
        if kind in ("h1", "h2") and i + 1 < len(lines):
            nxt_kind, _ = lines[i + 1]
            if nxt_kind not in ("gap", "h1", "h2"):
                needed += _line_height(nxt_kind)

        if y - needed < bottom:
            pdf.savefig(fig)
            plt.close(fig)
            page_num += 1
            fig, ax = _new_page(f"{title} (cont.)")
            y = PAGE_H - MARGIN_T - 0.20

        y = _emit_line(ax, x, y, kind, text)
        i += 1

    pdf.savefig(fig)
    plt.close(fig)


# Cheats --------------------------------------------------------------------

def cheat_netclasses():
    return ("1. Edit netclasses", [
        ("h1",   "Open the netclass table"),
        ("bul",  "Pcbnew:   File -> Board Setup -> Net Classes"),
        ("bul",  "Eeschema: File -> Schematic Setup -> Net Classes"),
        ("body", "Same dialog from either side; changes persist to .kicad_pro."),

        ("gap",  ""),
        ("h1",   "Add / edit a netclass"),
        ("bul",  "Click a row to edit, or click the '+' to add."),
        ("bul",  "Set: Clearance, Track Width, Via Diameter, Via Drill,"),
        ("cont", "uVia Diameter, uVia Drill, Diff Pair Width, Diff Pair Gap."),
        ("bul",  "Set a color override to highlight class traces on the board."),

        ("gap",  ""),
        ("h1",   "Assign nets to a class"),
        ("h2",   "By pattern (bulk, maintainable):"),
        ("bul",  "Scroll down to 'Net Class Patterns' section of same dialog."),
        ("bul",  "'+' row, enter pattern, pick class from dropdown."),
        ("bul",  "Patterns support '*' and '?' wildcards:"),
        ("mono", "    +12V        -> exact match"),
        ("mono", "    +*V         -> matches +12V, +5V, +3.3V, +13.8V"),
        ("mono", "    BIAS_*      -> matches BIAS_A, BIAS_B, BIAS_RAW ..."),
        ("bul",  "Pattern list is ordered; first match wins.  Reorder with"),
        ("cont", "the handle on the left of each row."),

        ("gap",  ""),
        ("h2",   "By individual net (one-off override):"),
        ("bul",  "See Cheat #2."),

        ("gap",  ""),
        ("h1",   "Current xmitter classes (as of this doc)"),
        ("mono", "    Default   track 0.20   via 0.60/0.30   clear 0.20"),
        ("mono", "    HIZ       track 0.30   via 0.60/0.30   clear 0.25"),
        ("mono", "    Power     track 0.50   via 0.80/0.40   clear 0.20"),
        ("mono", "    RF        track 0.40   via 0.60/0.30   clear 0.20"),
        ("body", "(all values in mm; dump via `python -c` on analog.kicad_pro)"),

        ("gap",  ""),
        ("h1",   "Sanity check after any netclass change"),
        ("bul",  "Tools -> Update PCB from Schematic (propagates class changes)"),
        ("bul",  "Edit -> Edit Track & Via Properties -> 'Use Netclass Values'"),
        ("cont", "tick to reset traces that were overridden per-trace."),
        ("bul",  "Run DRC after; new clearance rules may flag old routing."),
    ])


def cheat_edit_net_properties():
    return ("2. Edit a single net's properties", [
        ("h1",   "Inspect a net"),
        ("bul",  "Hover a trace or pad - status bar at bottom shows net name"),
        ("cont", "and net class."),
        ("bul",  "Right-click trace/pad -> 'Net Tools' -> 'Highlight Net'"),
        ("cont", "('`' hotkey) lights up all copper on that net."),
        ("bul",  "Appearance panel (right) -> Nets tab shows every net with"),
        ("cont", "its class; click the eye icon to hide/show individually."),

        ("gap",  ""),
        ("h1",   "Change a net's class (one net only)"),
        ("bul",  "Right-click any copper on the net -> Properties."),
        ("bul",  "Net Class dropdown -> pick the new class -> OK."),
        ("bul",  "Change applies to the net, not just the clicked trace -"),
        ("cont", "every trace/via on that net picks up the new rules."),

        ("gap",  ""),
        ("h1",   "Override trace width / via size on a single segment"),
        ("bul",  "Right-click a specific trace segment -> Properties."),
        ("bul",  "Untick 'Use Netclass Values'."),
        ("bul",  "Set explicit width (e.g. widen +13.8V to 1.2mm just for"),
        ("cont", "the high-current run without changing the whole netclass)."),
        ("bul",  "Multi-select traces first (box-select, Ctrl+click) to"),
        ("cont", "override several at once."),

        ("gap",  ""),
        ("h1",   "Rename a net"),
        ("h2",   "Preferred: change in the schematic"),
        ("bul",  "Eeschema: double-click the label -> rename -> save."),
        ("bul",  "Pcbnew: Tools -> Update PCB from Schematic (F8)."),
        ("cont", "Tick 'Re-link footprints to schematic' and apply."),
        ("cont", "Nets with changed names get updated; routed copper"),
        ("cont", "stays in place, just on the new net."),

        ("gap",  ""),
        ("h2",   "Emergency: rename in pcbnew only"),
        ("bul",  "Right-click net -> 'Edit Net Class Assignments' is NOT a"),
        ("cont", "rename.  True rename requires schematic + F8."),

        ("gap",  ""),
        ("h1",   "Change pad connection style to pour"),
        ("bul",  "Right-click a pad -> Properties -> 'Connection to Zones'."),
        ("cont", "Options: From parent / Solid / Thermal spoke / None."),
        ("bul",  "'Solid' - full copper pour contact (lowest resistance,"),
        ("cont", "harder to solder by hand)."),
        ("bul",  "'Thermal spoke' - 4 narrow bridges (easier hand solder,"),
        ("cont", "tiny extra resistance - fine for signal/control)."),
        ("bul",  "'None' - pad fully isolated from the pour (use for small"),
        ("cont", "SMD pads where you want to wire explicitly)."),

        ("gap",  ""),
        ("h1",   "Useful hotkeys while a net is selected"),
        ("mono", "    `         highlight net (toggle)"),
        ("mono", "    ~         toggle high-contrast mode (active layer)"),
        ("mono", "    E         edit selected item properties"),
        ("mono", "    D         drag segment, keep angle"),
        ("mono", "    V         drop a via at cursor"),
        ("mono", "    B         redraw / toggle ratsnest"),
    ])


# Table of contents ---------------------------------------------------------

CHEATS = [
    cheat_netclasses,
    cheat_edit_net_properties,
]


def draw_toc(pdf):
    fig, ax = _new_page("xmitter KiCad cheats")
    x = MARGIN_L
    y = PAGE_H - MARGIN_T - 0.20

    ax.text(x, y, "Contents", fontsize=H1_SIZE, weight="bold", va="top")
    y -= 0.45

    for cheat in CHEATS:
        title, _ = cheat()
        # Split '1. Edit netclasses' into number and label for aligned layout
        parts = title.split(". ", 1)
        num = parts[0] if len(parts) == 2 else ""
        label = parts[1] if len(parts) == 2 else title
        ax.text(x,        y, num,   fontsize=BODY_SIZE + 1, va="top",
                weight="bold")
        ax.text(x + 0.35, y, label, fontsize=BODY_SIZE + 1, va="top")
        y -= 0.28

    y -= 0.5
    ax.text(x, y,
            "Rolling reference - add a cheat by writing a new cheat_*()",
            fontsize=BODY_SIZE, color="#555555", va="top",
            style="italic")
    y -= LINE_SPACING
    ax.text(x, y,
            "function in tools/gen_cheats_pdf.py and appending it to CHEATS.",
            fontsize=BODY_SIZE, color="#555555", va="top",
            style="italic")
    pdf.savefig(fig)
    plt.close(fig)


def main():
    OUT.parent.mkdir(exist_ok=True)
    with PdfPages(OUT) as pdf:
        draw_toc(pdf)
        for cheat in CHEATS:
            title, lines = cheat()
            render_cheat(pdf, title, lines)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
