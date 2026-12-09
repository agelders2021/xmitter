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


def cheat_update_pcb_and_ratsnest():
    return ("3. Update PCB from schematic + refresh ratsnest", [
        ("h1",   "Primary action: Update PCB from Schematic (F8)"),
        ("bul",  "Pulls schematic edits into pcbnew: new/removed components,"),
        ("cont", "renamed nets, changed footprints, changed values."),
        ("bul",  "Ratsnest is recomputed automatically as part of the update."),
        ("bul",  "Save the schematic first (Ctrl+S in eeschema).  F8 reads the"),
        ("cont", "on-disk file, not the in-memory state - unsaved changes are"),
        ("cont", "invisible to pcbnew."),

        ("gap",  ""),
        ("h1",   "F8 dialog options - safe defaults"),
        ("bul",  "Tick 'Re-link footprints to schematic symbols based on their"),
        ("cont", "reference designators' - essential.  Prevents the duplicate-"),
        ("cont", "footprint bug when UUIDs drift after heavy schematic edits."),
        ("bul",  "Leave 'Delete footprints with no symbols' UNCHECKED during"),
        ("cont", "mid-layout.  Prevents accidental loss of placed footprints"),
        ("cont", "if a schematic edit went wrong.  Re-enable on a dedicated"),
        ("cont", "cleanup pass once you've confirmed the schematic is right."),
        ("bul",  "Leave 'Replace footprints with those specified in schematic'"),
        ("cont", "UNCHECKED unless you deliberately changed footprint libs and"),
        ("cont", "want the swap to propagate blindly."),

        ("gap",  ""),
        ("h1",   "Review the diff preview before applying"),
        ("bul",  "Dialog shows add/remove/modify per component."),
        ("bul",  "Clean sync shows only the changes you expect."),
        ("bul",  "If you see 'add Rxx' AND 'delete Rxx' on the same ref,"),
        ("cont", "that is the UUID-mismatch pattern.  Bail out (close without"),
        ("cont", "applying) and re-run with reference-based matching ticked."),

        ("gap",  ""),
        ("h1",   "Ratsnest display controls (no schematic pull)"),
        ("bul",  "Backtick (`)  - toggle ratsnest visibility."),
        ("bul",  "View -> Show Ratsnest - same toggle, menu version."),
        ("bul",  "Right-click a pad -> 'Highlight Net' - isolate one net's"),
        ("cont", "ratsnest + copper for easier reading."),
        ("bul",  "Appearance panel (right side) -> Nets tab -> eye icon to"),
        ("cont", "hide/show ratsnest for individual nets."),

        ("gap",  ""),
        ("h1",   "If ratsnest looks stale after moving parts"),
        ("bul",  "KiCad auto-recomputes ratsnest on component moves - should"),
        ("cont", "be live.  If display is wrong, backtick to toggle it."),
        ("bul",  "Edit -> Cleanup Tracks and Vias - occasionally triggers a"),
        ("cont", "refresh as a side effect."),
        ("bul",  "Save the PCB file - forces a full recompute on reload."),
        ("bul",  "None of these fix a schematic-vs-PCB mismatch.  Only F8 does."),

        ("gap",  ""),
        ("h1",   "If F8 reports 'nothing to update'"),
        ("bul",  "Confirm you saved the schematic.  Eeschema title bar shows"),
        ("cont", "an asterisk '*' next to the filename when there are unsaved"),
        ("cont", "changes."),
        ("bul",  "Confirm the sheet you edited is in the schematic hierarchy"),
        ("cont", "(referenced from the root schematic).  Orphan .kicad_sch"),
        ("cont", "files on disk but not in hierarchy don't propagate."),
    ])


def cheat_connector_orientation():
    return ("4. Connector orientation on the PCB", [
        ("h1",   "Core rule"),
        ("bul",  "The USER-facing side of any connector (wire entry, jack"),
        ("cont", "opening, plug face) must face the BOARD EDGE / chassis"),
        ("cont", "panel, not the interior of the board."),
        ("bul",  "Wires / cables approach from outside; nothing on the board"),
        ("cont", "should be in the path."),

        ("gap",  ""),
        ("h1",   "Phoenix MKDS screw terminals - reading the silkscreen"),
        ("bul",  "WIDE plain rectangle on one side = closed back of housing."),
        ("cont", "This side faces INWARD toward the board center."),
        ("bul",  "NARROW parallel lines on the other side = wire-entry mouth."),
        ("cont", "This side faces OUTWARD toward the board edge."),
        ("bul",  "Screw heads (circles over pads) are accessed from above"),
        ("cont", "regardless of orientation - irrelevant to the choice."),

        ("gap",  ""),
        ("h1",   "Fixing a wrong-oriented connector (mid-design)"),
        ("bul",  "Click footprint, press R twice (180 degrees total), OR"),
        ("cont", "right-click -> Rotate -> 180."),
        ("bul",  "Phoenix MKDS footprints are SYMMETRIC about the pin"),
        ("cont", "centerline, so a 180 rotation keeps pads in the EXACT"),
        ("cont", "same positions.  No net breakage, no re-routing needed."),
        ("bul",  "Multi-select all affected connectors first (box-select"),
        ("cont", "or Ctrl+click) to flip the whole row at once."),

        ("gap",  ""),
        ("h1",   "Same principle applies to other connectors"),
        ("bul",  "RJ45 jacks - the cable-insertion opening faces outward,"),
        ("cont", "not the solder-tail side."),
        ("bul",  "SMA / BNC - mating surface toward chassis panel; solder"),
        ("cont", "tails and GND tabs toward board interior."),
        ("bul",  "Barrel power jacks - jack opening toward panel."),
        ("bul",  "USB-A receptacles - jack mouth toward panel."),
        ("bul",  "DC pin headers / shrouded boxed headers - the key / notch"),
        ("cont", "position determines cable orientation, but the mating"),
        ("cont", "face still points outward."),

        ("gap",  ""),
        ("h1",   "Verify in 3D view before committing"),
        ("bul",  "Pcbnew -> View -> 3D Viewer (Alt+3)."),
        ("bul",  "Rotate the 3D model (right-click drag) and confirm each"),
        ("cont", "connector's opening points toward board edge."),
        ("bul",  "3D model is the source of truth - if the silkscreen and"),
        ("cont", "3D disagree on orientation, trust the 3D model."),

        ("gap",  ""),
        ("h1",   "Common mistake pattern"),
        ("bul",  "Placing all connectors facing INWARD by default (because"),
        ("cont", "the KiCad footprint pads are at a specific offset from"),
        ("cont", "the body, and the first rotation feels 'natural')."),
        ("bul",  "Catch it by: lay out all connectors first, then do a 3D"),
        ("cont", "sanity check BEFORE routing anything."),
        ("bul",  "If you catch it post-routing: the 180 rotation is still"),
        ("cont", "safe because pads are symmetric - traces stay attached."),
    ])


def cheat_routing_traces_vias():
    return ("5. Routing traces, vias, and back-side routing", [
        ("h1",   "Route a single trace - step by step"),
        ("bul",  "Set the ACTIVE layer first.  Right-side Appearance panel ->"),
        ("cont", "click F.Cu (red/orange) or B.Cu (blue/green).  New segments"),
        ("cont", "land on the active layer."),
        ("bul",  "Hover over a pad on the net you want to route, press X."),
        ("cont", "A trace stub appears attached to the cursor."),
        ("bul",  "Left-click at each corner to anchor a segment.  The trace"),
        ("cont", "follows the cursor between clicks."),
        ("bul",  "Finish by clicking the destination pad, or double-click"),
        ("cont", "anywhere to stop at that point.  Esc aborts without saving"),
        ("cont", "the current trace."),
        ("bul",  "Backspace while routing removes the last placed segment."),

        ("gap",  ""),
        ("h1",   "Corner angle"),
        ("bul",  "Default is 45 degrees (H / V / diagonal).  Press / to cycle"),
        ("cont", "45 -> 90 -> free-angle."),
        ("bul",  "Keep 45 for general routing; free-angle only for curved RF"),
        ("cont", "paths or where geometry demands it."),

        ("gap",  ""),
        ("h1",   "Router behavior modes"),
        ("bul",  "Highlight collisions (default): stub turns red at obstacles,"),
        ("cont", "trace stops.  You reposition manually."),
        ("bul",  "Shove: existing traces get pushed aside to make room."),
        ("bul",  "Walk around: router auto-detours around the obstacle."),
        ("bul",  "Shift+Space cycles modes mid-route.  Preferences -> PCB"),
        ("cont", "Editor -> Routing sets the startup default."),

        ("gap",  ""),
        ("h1",   "Width / via size while routing"),
        ("mono", "    W / Shift+W   cycle track width presets (from netclass)"),
        ("mono", "    ' (apostrophe) cycle via size presets"),
        ("mono", "    E on a trace   open Properties -> override width"),
        ("body", "Presets come from the current netclass.  To widen one trace"),
        ("body", "without touching the class, use E and untick 'Use Netclass"),
        ("body", "Values'."),

        ("gap",  ""),
        ("h1",   "Switch active layer (anytime)"),
        ("mono", "    PgUp           -> F.Cu (front copper)"),
        ("mono", "    PgDn           -> B.Cu (back copper)"),
        ("mono", "    + / -          -> cycle to next/previous copper layer"),
        ("mono", "    V (mid-route)  -> drop via + switch to opposite layer"),
        ("mono", "    Ctrl+/         -> toggle active layer (no via)"),
        ("bul",  "The top toolbar (left of canvas) has clickable layer swatches."),
        ("cont", "Same effect, mouse-friendly, works even if Appearance panel is"),
        ("cont", "scrolled or collapsed."),

        ("gap",  ""),
        ("h1",   "Place a via (switch layers mid-trace)"),
        ("bul",  "Start a trace with X on, say, F.Cu."),
        ("bul",  "Route until you want to switch sides."),
        ("bul",  "Press V.  A via appears at the cursor and the trace"),
        ("cont", "continues on the opposite layer.  Active-layer swatch in"),
        ("cont", "the Appearance panel flips."),
        ("bul",  "Continue clicking to lay segments on the new layer."),
        ("bul",  "Finish with a click on the destination pad."),

        ("gap",  ""),
        ("h1",   "Standalone via (not during routing)"),
        ("bul",  "Press V with no tool active - opens the 'Add Via' tool."),
        ("bul",  "Click to place.  Via inherits the active layer's netclass"),
        ("cont", "via size."),
        ("bul",  "Useful for stitching vias (multiple parallel vias on a"),
        ("cont", "high-current node, GND stitching along a tight return path)."),

        ("gap",  ""),
        ("h1",   "Routing on the back side (B.Cu)"),
        ("body", "The Metro ESP32-S3 (U16) is mounted on B.Cu with top-side"),
        ("body", "components above it.  Most housekeeping routes on B.Cu;"),
        ("body", "power / RF / fault latch go on F.Cu."),
        ("gap",  ""),
        ("bul",  "Watch the trace color.  F.Cu = red/orange, B.Cu = blue/green"),
        ("cont", "in the default scheme.  Wrong color = wrong active layer -"),
        ("cont", "Esc, flip layer, start over."),
        ("bul",  "To start a trace on B.Cu: PgDn to make B.Cu active, hover"),
        ("cont", "a pad, press X.  Segments land on B.Cu."),
        ("bul",  "PgUp / PgDn cycle layers WITHOUT dropping a via (vs. V"),
        ("cont", "which drops one).  Use for just switching focus."),
        ("bul",  "View -> Flip Board (Ctrl+F) mirrors the view so B.Cu reads"),
        ("cont", "left-to-right as if looking through the board.  Useful when"),
        ("cont", "B.Cu routing must avoid F.Cu pads you can't see otherwise."),
        ("cont", "Flip back when done so silk / outline read correctly."),

        ("gap",  ""),
        ("h1",   "Through-hole vs SMD pad access"),
        ("bul",  "THT pads (socket headers, screw terminals, diodes, ICs in"),
        ("cont", "DIP) are accessible from both sides - no via needed, route"),
        ("cont", "on either layer directly to the pad."),
        ("bul",  "SMD pads are single-sided.  Route on the matching layer or"),
        ("cont", "via over to it first."),
        ("bul",  "The Metro's socket pins are THT - top-side components can"),
        ("cont", "connect to Metro pins on F.Cu without a via."),

        ("gap",  ""),
        ("h1",   "GND stitching vias (dual-GND plane boards)"),
        ("body", "This board has TWO inner GND planes (In1.Cu + In2.Cu). A"),
        ("body", "signal via crossing F.Cu <-> B.Cu passes BETWEEN both GND"),
        ("body", "planes without shorting them together.  The signal's return"),
        ("body", "current has to detour to the nearest point where the planes"),
        ("body", "are joined - that's at a GND via.  No nearby GND via = long"),
        ("body", "return loop = antenna = EMI."),
        ("gap",  ""),
        ("h2",   "Rule: drop a GND stitch via next to every F.Cu<->B.Cu signal via."),
        ("gap",  ""),
        ("h2",   "How to place one"),
        ("bul",  "Prereq: both inner GND zones are filled (B to refill)."),
        ("bul",  "Finish the signal via as part of your route."),
        ("bul",  "With NO tool active, press V -> 'Add Via' tool activates."),
        ("bul",  "Click 0.5-1 mm away from the signal via, inside the GND pour."),
        ("bul",  "Via drops; because its drill passes through both GND zones,"),
        ("cont", "it automatically picks up net = GND. No dialog needed."),
        ("bul",  "Esc exits the via tool."),
        ("bul",  "Verify: hover the via -> status bar reads 'Net: GND'. If not,"),
        ("cont", "select the via -> E -> set Net = GND -> OK."),
        ("gap",  ""),
        ("h2",   "Where else to stitch"),
        ("bul",  "Board perimeter, every ~10-15 mm, especially near connectors"),
        ("cont", "and cable entries (confines return currents inside the board)."),
        ("bul",  "Along the RF path (Si5351 -> DGFET -> LPF -> LM7171), every"),
        ("cont", "~5 mm.  Overkill at 14 MHz but cheap insurance."),
        ("bul",  "Near fast digital switching (SPI, shift registers), every"),
        ("cont", "~1 cm for clean return paths."),
        ("bul",  "Right next to every decoupling cap.  The cap's GND pad ties"),
        ("cont", "into both planes via a short via, zero trace inductance."),
        ("gap",  ""),
        ("h2",   "High-current stitching"),
        ("body", "For PA return currents or anywhere with high transient GND"),
        ("body", "current, drop 2-4 GND vias in parallel at the transition"),
        ("body", "(cluster ~2 mm on a side).  Inductance drops with via count."),

        ("gap",  ""),
        ("h1",   "Zones for GND / power fills"),
        ("bul",  "Instead of hand-routing GND (174+ nets on this board), drop"),
        ("cont", "a filled zone with net = GND on both F.Cu and B.Cu."),
        ("bul",  "Right toolbar -> 'Add filled zone' -> click to outline"),
        ("cont", "just inside the board edge -> Zone Properties: Net=GND,"),
        ("cont", "Layer=F.Cu -> OK -> double-click to close polygon."),
        ("bul",  "B refills all zones after routing changes.  Habit: B every"),
        ("cont", "few traces so the fill stays current."),

        ("gap",  ""),
        ("h1",   "Practical order on THIS board"),
        ("bul",  "Power and GND strategy FIRST.  +13.8V (HighCurrent, 2.0mm),"),
        ("cont", "then +12V / -12V / +5V / +3.3V (Power, 0.5mm).  GND via pour."),
        ("bul",  "RF next - Si5351 -> DGFET -> LPF -> LM7171 PP.  Short, no"),
        ("cont", "vias where avoidable, GND return underneath."),
        ("bul",  "Fault-shutdown latch loops - LM393 + CD74HC4066 + startup RC."),
        ("bul",  "Short / obvious housekeeping - decouplers, pull-ups, bypass."),
        ("bul",  "Long flexible runs LAST - I2C, SPI, GPIO, shift registers,"),
        ("cont", "LEDs.  These have the most slack and can snake around"),
        ("cont", "everything placed before them."),

        ("gap",  ""),
        ("h1",   "Sanity checks while routing"),
        ("bul",  "Every ~10 traces: hover a trace, confirm status bar shows"),
        ("cont", "the expected net name + class (e.g. 'HighCurrent' not 'Power')."),
        ("bul",  "Run DRC (Inspect -> Design Rules Checker) periodically."),
        ("cont", "Catching a clearance mistake now is faster than later."),
        ("bul",  "B to refill zones before DRC, so pour-connected pads show"),
        ("cont", "as connected (not unrouted)."),
    ])


def cheat_keepout():
    return ("6. Keepout / Rule Area - protect a GND patch from routing", [
        ("h1",   "When to use this"),
        ("body", "You want GND on an inner signal layer under a specific"),
        ("body", "region (e.g. ISig = In2.Cu under the RF front end), and"),
        ("body", "you want to GUARANTEE that no signal trace ever cuts"),
        ("body", "through that pour and breaks the GND continuity."),
        ("gap",  ""),
        ("body", "A GND zone alone is not enough.  Routing a trace across"),
        ("body", "it just carves a clearance channel through the fill,"),
        ("body", "breaking the plane exactly where you wanted it intact."),
        ("body", "You need a KEEPOUT on the same layer to block routing."),

        ("gap",  ""),
        ("h1",   "Three objects, same layer"),
        ("bul",  "Filled zone (Net = GND, Layer = ISig) - provides the pour"),
        ("bul",  "Rule area (Layer = ISig, No tracks ticked, No vias UNticked)"),
        ("cont", "- blocks signal traces, allows GND stitching vias"),
        ("bul",  "Lock on both - so routine editing cannot delete or resize"),

        ("gap",  ""),
        ("h1",   "Step 1 - draw the GND zone"),
        ("bul",  "Set active layer to ISig (or whatever inner signal layer)."),
        ("bul",  "Right toolbar -> Add filled zone (solid-square icon)."),
        ("bul",  "Click first corner -> Zone Properties dialog:"),
        ("cont", "Net = GND"),
        ("cont", "Layer = ISig"),
        ("cont", "Priority = 0 (nothing else on layer to conflict)"),
        ("cont", "Clearance / min thickness / thermal gap = defaults"),
        ("bul",  "Click remaining corners around the protected region."),
        ("bul",  "Double-click to close, then B to fill."),

        ("gap",  ""),
        ("h1",   "Step 2 - add the rule area (keepout)"),
        ("bul",  "Right toolbar -> Add rule area."),
        ("bul",  "Click first corner -> Rule Area Properties:"),
        ("cont", "Layer: tick ISig only"),
        ("cont", "No tracks: TICKED  (blocks signal routing)"),
        ("cont", "No vias:   UNticked (GND stitch vias still work)"),
        ("cont", "No zones:  UNticked (keeps the GND zone from step 1)"),
        ("cont", "No pads:   UNticked (existing pads keep working)"),
        ("bul",  "Trace the SAME outline as the GND zone (corners snap"),
        ("cont", "to existing zone vertices as you hover near them)."),
        ("bul",  "Double-click to close."),

        ("gap",  ""),
        ("h1",   "Step 3 - lock both"),
        ("bul",  "Box-select both overlapping objects."),
        ("bul",  "Confirm Zones ticked in the Selection Filter."),
        ("bul",  "Right-click -> Lock."),
        ("bul",  "Padlock icon shows on hover.  Neither moves, resizes,"),
        ("cont", "nor deletes until you unlock."),

        ("gap",  ""),
        ("h1",   "Verify"),
        ("bul",  "Try to route a trace through the keepout on ISig."),
        ("cont", "Router should refuse - stub turns red / forbidden cursor."),
        ("bul",  "Try the same on F.Cu or B.Cu - should work normally."),
        ("cont", "Keepout is scoped to ISig only."),
        ("bul",  "Press B to confirm GND zone is still filled."),

        ("gap",  ""),
        ("h1",   "Troubleshooting"),
        ("bul",  "Router lets you draw through: rule area has no layer (or"),
        ("cont", "wrong layer).  E on outline -> Layers -> tick ISig."),
        ("bul",  "GND zone isn't filling in the keepout: rule area has"),
        ("cont", "'No zones' checked.  E -> untick -> B."),
        ("bul",  "Stitching vias blocked: rule area has 'No vias' checked."),
        ("cont", "E -> untick."),
        ("bul",  "Can't delete anything: still locked.  Right-click -> Unlock."),

        ("gap",  ""),
        ("h1",   "Where else this pattern applies"),
        ("bul",  "Under RF front-end (receiver LNA, mixer, etc.)"),
        ("bul",  "Under voltage references (noise-free VREF)"),
        ("bul",  "Under ADC input / sample-and-hold traces"),
        ("bul",  "Under precision instrumentation amps (clean GND = good CMRR)"),
        ("bul",  "Under crystal / oscillator footprints (clock jitter containment)"),
        ("body", "Any time 'no signals on this layer here, but keep GND"),
        ("body", "continuous' matters, this is the right tool."),

        ("gap",  ""),
        ("body", "Full write-up: Documentation/keepout.md"),
    ])


# Table of contents ---------------------------------------------------------

CHEATS = [
    cheat_netclasses,
    cheat_edit_net_properties,
    cheat_update_pcb_and_ratsnest,
    cheat_connector_orientation,
    cheat_routing_traces_vias,
    cheat_keepout,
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
