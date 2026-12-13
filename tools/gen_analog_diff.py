"""
Focused analog-only Mouser cart diff.

Differs from gen_cart_diff.py in three ways:

1. Only considers the analog board BOM — ss_pa and lpf are ignored for
   demand purposes BUT the matcher checks whether a cart line is also
   needed by those boards, so an "unneeded-by-analog" line can be flagged
   KEEP (for later board) rather than REMOVE.
2. Tolerates up to +10 overstock per line (price-break allowance). Only
   excess beyond need+10 is flagged as REDUCE.
3. Adds a Footprint_Audit tab that checks whether each capacitor cart
   line's physical dimensions (parsed from the Mouser description) match
   the KiCad footprint it was matched to. Catches "wrong-case cap" errors
   before soldering.

Also hunts for duplicate cart lines (same Mouser# or same Mfr#) in case
the user accidentally added the same part twice.

Output: Documentation/analog_diff.xlsx
"""
from __future__ import annotations
import re
import sys
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_cart_diff import (
    load_cart, load_bom_per_board, match_cart_to_demand,
    norm_mpn, Demand, CartLine,
    refs_display, connector_positions, round_up_10, is_quarter_watt_resistor,
    _cap_voltage_from_value,
)

DOCS = Path(__file__).resolve().parent.parent / "Documentation"
OUT  = DOCS / "analog_diff.xlsx"

OVERSTOCK_TOLERANCE = 10   # allow up to +10 over analog need (price-break)

HEADER_FILL = PatternFill("solid", fgColor="DDDDDD")
RED_FILL    = PatternFill("solid", fgColor="FFE4E1")
GREEN_FILL  = PatternFill("solid", fgColor="E6F4EA")
YELLOW_FILL = PatternFill("solid", fgColor="FFF8DC")
BLUE_FILL   = PatternFill("solid", fgColor="E1EBF5")
AMBER_FILL  = PatternFill("solid", fgColor="FFE4B5")   # INSTALL status


# ── Footprint dimension parsing ────────────────────────────────────────────

def parse_kicad_cap_footprint(fp: str) -> dict | None:
    """Pull physical specs out of a KiCad capacitor footprint string.

    Returns dict with 'kind' (smd|elec|disc|film), 'size' (SMD code or
    None), 'diameter_mm', 'pitch_mm', 'length_mm', 'width_mm' as
    applicable. Returns None for unknowns."""
    if not fp:
        return None
    s = fp.lower()
    out = {"kind": None, "size": None, "diameter_mm": None,
           "pitch_mm": None, "length_mm": None, "width_mm": None}

    # SMD imperial sizes
    m = re.search(r"c_(\d{4})_", s)
    if m:
        out["kind"] = "smd"
        out["size"] = m.group(1)
        return out

    # Through-hole radial electrolytic:  CP_Radial_D5.0mm_P2.00mm
    m = re.search(r"cp_radial_d(\d+(?:\.\d+)?)mm_p(\d+(?:\.\d+)?)mm", s)
    if m:
        out["kind"] = "elec"
        out["diameter_mm"] = float(m.group(1))
        out["pitch_mm"]    = float(m.group(2))
        return out

    # Axial electrolytic: CP_Axial_...
    if "cp_axial" in s:
        out["kind"] = "elec-axial"
        m = re.search(r"d(\d+(?:\.\d+)?)mm", s)
        if m: out["diameter_mm"] = float(m.group(1))
        m = re.search(r"p(\d+(?:\.\d+)?)mm", s)
        if m: out["pitch_mm"] = float(m.group(1))
        return out

    # Disc ceramic: C_Disc_D5.0mm_W2.5mm_P5.00mm
    m = re.search(r"c_disc_d(\d+(?:\.\d+)?)mm_w(\d+(?:\.\d+)?)mm_p(\d+(?:\.\d+)?)mm", s)
    if m:
        out["kind"] = "disc"
        out["diameter_mm"] = float(m.group(1))
        out["width_mm"]    = float(m.group(2))
        out["pitch_mm"]    = float(m.group(3))
        return out

    # Rectangular / film: C_Rect_L7.0mm_W2.5mm_P5.00mm
    # Also handles dual-pitch form C_Rect_L7.0mm_W3.5mm_P2.50mm_P5.00mm
    # (footprint accepts caps with either 2.5 or 5.0 mm lead spacing).
    m = re.search(r"c_rect_l(\d+(?:\.\d+)?)mm_w(\d+(?:\.\d+)?)mm_p(\d+(?:\.\d+)?)mm(?:_p(\d+(?:\.\d+)?)mm)?", s)
    if m:
        out["kind"] = "film"
        out["length_mm"] = float(m.group(1))
        out["width_mm"]  = float(m.group(2))
        out["pitch_mm"]  = float(m.group(3))
        if m.group(4):
            out["pitch_mm_alt"] = float(m.group(4))
        return out

    # Custom Aximax (Kemet C41X axial film): xmitter:C_Axial_Kemet_Aximax_C41X_L4.5mm_D2.6mm_P7.62mm_Horizontal
    m = re.search(r"aximax.*_l(\d+(?:\.\d+)?)mm_d(\d+(?:\.\d+)?)mm_p(\d+(?:\.\d+)?)mm", s)
    if m:
        out["kind"] = "axial"
        out["length_mm"]   = float(m.group(1))
        out["diameter_mm"] = float(m.group(2))
        out["pitch_mm"]    = float(m.group(3))
        return out

    # Axial C_Axial_L*_D*_P*
    m = re.search(r"c_axial_l(\d+(?:\.\d+)?)mm_d(\d+(?:\.\d+)?)mm_p(\d+(?:\.\d+)?)mm", s)
    if m:
        out["kind"] = "axial"
        out["length_mm"]   = float(m.group(1))
        out["diameter_mm"] = float(m.group(2))
        out["pitch_mm"]    = float(m.group(3))
        return out

    return None


MPN_FAMILY_OVERRIDES = [
    # (regex on upper-case Mfr PN, kind-override-or-None, pitch_mm-or-None,
    #  short-note-for-report)
    # ─ Kemet Aximax axial MLCC: C410/C412/C430 series ─
    (r"^C4(10|12|30)[A-Z]", "axial", 7.62,
     "Kemet Aximax axial (body ~4mm, axial leads ~25mm) — "
     "requires axial footprint, not radial"),
    # ─ Kemet Goldmax radial (part# encodes lead spacing in suffix) ─
    (r"^C3[0-9]{2}.*R5[TH]A", None, 2.54,
     "Kemet Goldmax radial, '-R5TA/R5HA' suffix → 2.54mm (0.100\") pitch"),
    (r"^C3[0-9]{2}.*G5[TH]A", None, 5.08,
     "Kemet Goldmax radial, '-G5TA/G5HA' suffix → 5.08mm (0.200\") pitch"),
    # ─ AVX leaded A-series ('F5UAA' / 'F5TAA' suffix = radial 5.08mm) ─
    (r"^A\d{3}[JK]\d+.*F5[UT]AA", None, 5.08,
     "AVX A-series radial, 'F5UAA/F5TAA' package → 5.08mm (0.200\") pitch"),
    # ─ TDK FG radial MLCC (NT05 = 5mm pitch, NT06 = 2.5mm pitch) ─
    (r"^FG\d+.*NT06", None, 2.5,
     "TDK FG series, 'NT06' suffix → 2.5mm pitch"),
    (r"^FG\d+.*NT05", None, 5.0,
     "TDK FG series, 'NT05' suffix → 5.0mm pitch"),
]


def apply_mpn_family_override(mfr_pn: str, out: dict) -> str:
    """Mutate out[] if the MPN matches a known family; return a note or ''."""
    import re
    if not mfr_pn:
        return ""
    mfr_up = mfr_pn.upper()
    for pat, kind, pitch, note in MPN_FAMILY_OVERRIDES:
        if re.search(pat, mfr_up):
            if kind is not None:
                out["kind"] = kind
            if pitch is not None and out.get("pitch_mm") is None:
                out["pitch_mm"] = pitch
            return note
    return ""


def parse_mouser_cap_spec(desc: str, mfr_pn: str) -> dict:
    """Pull physical specs out of a Mouser description / MPN.

    Returns dict with 'kind' (smd|elec|disc|film|axial|unknown), 'size' (SMD),
    'diameter_mm', 'pitch_mm', possibly 'case_size' (electrolytic LxD),
    and 'mpn_note' (extra info from MPN decoding).
    """
    out = {"kind": "unknown", "size": None, "diameter_mm": None,
           "pitch_mm": None, "case_size": None}
    if not desc and not mfr_pn:
        return out
    s = (desc or "") + " " + (mfr_pn or "")
    sl = s.lower()

    # SMD imperial size (0603, 0805, 1206, 1210, etc.)
    m = re.search(r"\b(0201|0402|0603|0805|1206|1210|1812|2220)\b", s)
    if m:
        out["kind"] = "smd"
        out["size"] = m.group(1)
        return out

    # Aluminum electrolytic cues
    if "aluminum" in sl or "aluminium" in sl or "electrolytic" in sl:
        out["kind"] = "elec"
    # Film / polyester / polypropylene cues
    elif "polyester" in sl or "polypropylene" in sl or "film" in sl or "mkt" in sl or "mkp" in sl:
        out["kind"] = "film"
    # Disc / "through hole ceramic" / Multilayer Ceramic leaded
    elif ("disc" in sl
          or "mlcc" in sl
          or "multilayer ceramic" in sl and "leaded" in sl
          or ("ceramic" in sl and ("through hole" in sl or "radial" in sl or "leaded" in sl))):
        out["kind"] = "mlcc_leaded"

    # Lead spacing / pitch patterns.  Covers: "LS:2.5mm", "LS=2.54mm",
    # "LS 2.54 mm", "Lead Spacing: 5mm", "Pitch: 2.5mm", "P=5.0mm",
    # "2.54 mm" when preceded by nothing else (Mouser descriptions
    # sometimes just end with the spacing).
    pitch_patterns = [
        r"lead\s*spacing[:\s=]*(\d+(?:\.\d+)?)\s*mm",
        r"\bls[\s:=]+(\d+(?:\.\d+)?)\s*mm",
        r"\bpitch[:\s=]*(\d+(?:\.\d+)?)\s*mm",
        r"\bp\s*[:=]\s*(\d+(?:\.\d+)?)\s*mm",
        r"(\d+(?:\.\d+)?)\s*mm\s*(?:lead\s*space|lead\s*pitch|pitch|ls)",
    ]
    for pat in pitch_patterns:
        m = re.search(pat, sl)
        if m:
            out["pitch_mm"] = float(m.group(1))
            break

    # Case size "5 x 11 mm" or "6.3x11" (DxH for electrolytic)
    m = re.search(r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*mm", sl)
    if m:
        out["case_size"] = f"{m.group(1)}x{m.group(2)}mm"
        out["diameter_mm"] = float(m.group(1))

    # Standalone diameter
    if out["diameter_mm"] is None:
        m = re.search(r"diameter[:\s]*(\d+(?:\.\d+)?)\s*mm", sl)
        if m: out["diameter_mm"] = float(m.group(1))

    # MPN-based family override (catches cases where Mouser desc is bare)
    out["mpn_note"] = apply_mpn_family_override(mfr_pn, out)
    return out


def audit_footprint(fp_kicad: dict | None, fp_cart: dict) -> tuple[str, str]:
    """Return (status, note) where status is OK / WARN / MISMATCH / UNKNOWN."""
    if fp_kicad is None:
        return "UNKNOWN", "KiCad footprint not parseable — check manually"
    if fp_cart["kind"] == "unknown":
        return "UNKNOWN", "Mouser desc doesn't name a package — check manually"

    k_kind = fp_kicad["kind"]
    c_kind = fp_cart["kind"]

    # SMD side
    if k_kind == "smd" or c_kind == "smd":
        if k_kind != "smd" or c_kind != "smd":
            return "MISMATCH", (f"KiCad is {k_kind}, cart is {c_kind} — "
                                "SMD vs through-hole mix")
        if fp_kicad.get("size") != fp_cart.get("size"):
            return "MISMATCH", (f"KiCad {fp_kicad.get('size')} vs "
                                f"cart {fp_cart.get('size')}")
        return "OK", f"both {fp_kicad.get('size')} SMD"

    # Through-hole family mismatch handling.
    #   • Electrolytic vs non-electrolytic — always hard-fail
    #     (polarity + round-can geometry + can-defined lead pitch).
    #   • Axial cap vs radial footprint — depends on pitch:
    #       pitch ≥ 4mm AND ≤ 6mm: INSTALL (vertical stand-up mount —
    #         small axial body stands on-end, one lead through-mounted
    #         direct, the other bent 180° over the top. Standard trick
    #         for Kemet Aximax C410/C412/C430/C440 into radial 5mm pads).
    #       pitch ≥ 7mm: OK (horizontal mount, leads bent 90° at each
    #         body end — ideal for 7.62mm Aximax footprints).
    #       pitch < 4mm: MISMATCH (U-bend doesn't clear body + lead bend).
    def fam(k):
        if k in ("elec", "elec-axial"): return "elec"
        if k in ("axial",): return "axial"
        if k in ("film", "disc", "mlcc_leaded"): return "radial"
        return k
    k_fam = fam(k_kind)
    c_fam = fam(c_kind)
    if k_fam != c_fam:
        # Specific allowance: axial cap in radial footprint via stand-up form
        if c_fam == "axial" and k_fam == "radial":
            pitch = fp_kicad.get("pitch_mm")
            if pitch and 4.0 <= pitch <= 6.0:
                return "INSTALL", (
                    f"axial cap ({c_kind}) in {pitch}mm radial footprint — "
                    "mount vertically: cut one lead short + form the other "
                    "into a 180° U-bend over the body. Body stands on-end."
                )
            if pitch and pitch >= 7.0:
                return "OK", (f"axial cap in {pitch}mm pad spacing — "
                               "standard horizontal mount with 90° end bends")
        if c_fam == "elec" or k_fam == "elec":
            return "MISMATCH", (
                f"KiCad footprint is {k_kind}, cart is {c_kind} — "
                "incompatible: polarity + round-can geometry"
            )
        return "MISMATCH", (
            f"KiCad footprint is {k_kind}, cart is {c_kind} — "
            "incompatible body geometry"
        )

    # Compare pitch if both known. Allow the KiCad footprint to list an
    # alternate pitch (dual-drilled footprints).
    k_pitch = fp_kicad.get("pitch_mm")
    k_pitch_alt = fp_kicad.get("pitch_mm_alt")
    c_pitch = fp_cart.get("pitch_mm")
    if k_pitch and c_pitch:
        pitches = [k_pitch] + ([k_pitch_alt] if k_pitch_alt else [])
        closest = min(pitches, key=lambda p: abs(p - c_pitch))
        if abs(closest - c_pitch) > 0.5:
            spec = (f"{k_pitch}mm" if k_pitch_alt is None
                    else f"{k_pitch}/{k_pitch_alt}mm")
            return "MISMATCH", (f"lead pitch: KiCad {spec} vs "
                                f"cart {c_pitch}mm")
        return "OK", f"pitch OK ({closest}mm)"

    # Compare diameter if both known
    k_d = fp_kicad.get("diameter_mm")
    c_d = fp_cart.get("diameter_mm")
    if k_d and c_d:
        if c_d > k_d + 1.0:   # cap wider than footprint allows
            return "WARN", (f"cart cap diameter {c_d}mm vs footprint "
                            f"{k_d}mm — may hang over pads")

    if k_pitch and not c_pitch:
        return "UNKNOWN", (f"cart desc doesn't state lead pitch — "
                           f"verify datasheet shows {k_pitch}mm pitch")
    return "UNKNOWN", (f"couldn't fully verify — KiCad pitch="
                       f"{k_pitch}, cart pitch={c_pitch}")


# ── Duplicate-cart-line detection ──────────────────────────────────────────

def find_effective_dups(cart_lines, remove_rows, matched_lines) -> dict:
    """Return dict[cart_line] -> "effective dup of Lxx" note.

    Flags two situations:
     1. A cart line in remove_rows whose electrical part is already
        covered by another cart line (matched_lines): "effective
        duplicate — demand already covered by Lxx".
     2. A cart line in remove_rows that pairs with ANOTHER remove_rows
        line with the same electrical part: "duplicate pair — both
        unneeded; probably the same value added twice in error".

    Matching is: same ohms (R), same pF (C), same normalized MPN (other).
    """
    hints = {}
    matched_set = {c.line for c in matched_lines}
    remove_set  = {c.line for c in remove_rows}

    def _match(a, b):
        if a.kind_hint == "R" and b.kind_hint == "R":
            if a.ohms is None or b.ohms is None: return False
            return abs(a.ohms - b.ohms) / max(a.ohms, 1e-9) < 0.01
        if a.kind_hint == "C" and b.kind_hint == "C":
            if a.farads_pf is None or b.farads_pf is None: return False
            return abs(a.farads_pf - b.farads_pf) / max(a.farads_pf, 1e-9) < 0.03
        if a.mpn_key and b.mpn_key:
            return a.mpn_key == b.mpn_key
        return False

    for c in remove_rows:
        # Case 1: covered by another matched cart line
        best_matched = None
        for other in cart_lines:
            if other.line == c.line or other.line not in matched_set:
                continue
            if _match(c, other):
                best_matched = other
                break
        if best_matched:
            hints[c.line] = (f"effective duplicate of L{best_matched.line} "
                             f"({best_matched.mfr} x{best_matched.qty}) — "
                             "same electrical part; demand already covered")
            continue
        # Case 2: pair of unmatched lines with same part
        for other in cart_lines:
            if other.line == c.line or other.line not in remove_set:
                continue
            if _match(c, other):
                hints[c.line] = (f"duplicate pair with L{other.line} "
                                 f"({other.mfr} x{other.qty}) — same "
                                 "electrical part, neither used by any "
                                 "board; probably an accidental duplicate")
                break
    return hints


def find_duplicates(cart_lines: list[CartLine]) -> dict:
    """Return dict[cart_line] -> 'duplicate note' for lines that share a
    Mouser# or Mfr# with another line. Also catches near-duplicates on
    MPN (one with trailing '-NOPB' and one without, etc.)."""
    by_mouser = defaultdict(list)
    by_mfr    = defaultdict(list)
    by_mfr_norm = defaultdict(list)
    for c in cart_lines:
        if c.mouser:
            by_mouser[c.mouser.strip().upper()].append(c)
        if c.mfr:
            by_mfr[c.mfr.strip().upper()].append(c)
        nk = norm_mpn(c.mfr)
        if nk:
            by_mfr_norm[nk].append(c)

    notes = {}
    for key, lst in by_mouser.items():
        if len(lst) > 1:
            lines_str = ", ".join(f"L{c.line}×{c.qty}" for c in lst)
            for c in lst:
                notes[c.line] = f"DUPLICATE Mouser# — also on {lines_str}"
    for key, lst in by_mfr.items():
        if len(lst) > 1 and all(c.line not in notes for c in lst):
            lines_str = ", ".join(f"L{c.line}×{c.qty}" for c in lst)
            for c in lst:
                notes[c.line] = f"DUPLICATE Mfr# — also on {lines_str}"
    for key, lst in by_mfr_norm.items():
        if len(lst) > 1 and all(c.line not in notes for c in lst):
            lines_str = ", ".join(f"L{c.line}×{c.qty}" for c in lst)
            for c in lst:
                notes[c.line] = f"NEAR-DUP (same normalized Mfr#) — {lines_str}"
    return notes


# ── Output builders ────────────────────────────────────────────────────────

KIND_ORDER = {"R":0,"RV":1,"C":2,"L":3,"T":4,"D":5,"Q":6,"K":7,"U":8,
              "F":9,"SW":10,"J":11,"TP":99,"X":100}


def write_add_tab(wb, add_rows):
    ws = wb.create_sheet("Add")
    headers = ["In stock", "Kind", "Value / MPN", "Voltage", "Analog qty short",
               "Order qty (10× for 1/4W)", "Footprint",
               "Analog refs", "Notes"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True); cell.fill = HEADER_FILL

    for d, short, note in sorted(add_rows,
            key=lambda t: (KIND_ORDER.get(t[0].kind, 50), t[0].value or "")):
        qty10 = round_up_10(short) if is_quarter_watt_resistor(d) else short
        voltage = _cap_voltage_from_value(d.value) if d.kind == "C" else ""
        extras_note = (f"wattage: {d.extras}" if (d.kind == "R" and d.extras)
                       else "")
        pos_note = connector_positions(d)
        combined = "  |  ".join(filter(None, [pos_note, note, extras_note]))
        ws.append(["", d.kind, d.value, voltage or "", short, qty10,
                   d.footprint, refs_display(d), combined])
        ws.cell(row=ws.max_row, column=2).fill = RED_FILL
    return ws


def _excel_row(mouser_line: int) -> int:
    """Convert Mouser-assigned line number (column A in cart XLS) to the
    actual Excel row the user sees when they open the spreadsheet.
    Mouser cart exports have 9 header rows, so line N lives at Excel row N+9."""
    return mouser_line + 9


def write_remove_tab(wb, cart_lines, analog_matches, analog_overstock,
                     analog_unneeded, other_board_demand, dup_notes,
                     eff_dup_notes):
    """
    cart_lines : full list of cart lines
    analog_matches : set[line#] matched to analog with qty_used > 0
    analog_overstock : list[(CartLine, used_qty)] matched but cart > need
    analog_unneeded : list[CartLine] no analog demand at all
    other_board_demand : dict[line#] -> {board: qty} (for KEEP annotations)
    dup_notes : dict[line#] -> duplicate note
    """
    ws = wb.create_sheet("Remove")
    headers = ["Done", "Mouser Line #", "XLS row", "Mouser #", "Mfr #",
               "Manufacturer", "Description", "Cart qty", "Analog need",
               "Allowed", "Suggested qty", "Action", "Reason"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True); cell.fill = HEADER_FILL

    # Build union of entries to write
    entries = []

    # REDUCE: overstock beyond +10
    for c, used in analog_overstock:
        allowed = used + OVERSTOCK_TOLERANCE
        if c.qty > allowed:
            excess = c.qty - allowed
            other = other_board_demand.get(c.line, {})
            reason_parts = [
                f"Analog need={used}, allowed up to {allowed} (+10 "
                f"price-break tolerance). Have {c.qty}. Reduce by {excess}."
            ]
            if other:
                parts = [f"{b}:{q}" for b, q in sorted(other.items())]
                reason_parts.append(f"other-board demand: {', '.join(parts)} "
                                    f"(consider keeping if feeding those)")
            if c.line in dup_notes:
                reason_parts.append(dup_notes[c.line])
            entries.append((c, used, allowed, allowed, "REDUCE",
                            "  |  ".join(reason_parts), "yellow"))

    # REMOVE: not needed by analog (regardless of other-board demand).
    # The Action column tells the user what to do; the Reason column
    # preserves the other-board context so they can decide whether the
    # part belongs in a later (ss_pa / lpf) order.
    for c in analog_unneeded:
        other = other_board_demand.get(c.line, {})
        eff_dup = eff_dup_notes.get(c.line)
        if other:
            parts = [f"{b}:{q}" for b, q in sorted(other.items())]
            board_tag = "/".join(sorted(other.keys()))
            reason = (f"Not needed by analog. Needed by: {', '.join(parts)}. "
                      f"Remove for analog-only order; re-add for the "
                      f"{board_tag} order.")
            action = f"REMOVE (for {board_tag})"
            color = "blue"
        elif eff_dup:
            reason = f"Not needed by analog — {eff_dup}"
            action = "REMOVE (eff-dup)"
            color = "yellow"
        else:
            reason = "Not needed by analog and no other board uses it."
            action = "REMOVE"
            color = "red"
        if c.line in dup_notes:
            reason += "  |  " + dup_notes[c.line]
        entries.append((c, 0, 0, 0, action, reason, color))

    # Explicit dup-only rows (matched to analog AND is a duplicate but not
    # overstock-flagged) — flag so the user audits the pair.
    seen = {c.line for c, *_ in entries}
    for c in cart_lines:
        if c.line in seen:
            continue
        if c.line in dup_notes:
            analog_used_qty = 0
            for ln, usedq in analog_matches.items():
                if ln == c.line:
                    analog_used_qty = usedq
            entries.append((c, analog_used_qty, analog_used_qty + OVERSTOCK_TOLERANCE,
                            analog_used_qty + OVERSTOCK_TOLERANCE,
                            "AUDIT DUP", dup_notes[c.line], "yellow"))

    entries.sort(key=lambda e: e[0].line)
    color_map = {"red": RED_FILL, "yellow": YELLOW_FILL, "blue": BLUE_FILL}
    for c, used, allowed, suggested, action, reason, color in entries:
        ws.append(["", c.line, _excel_row(c.line), c.mouser, c.mfr,
                   c.manufacturer, c.desc, c.qty, used, allowed, suggested,
                   action, reason])
        ws.cell(row=ws.max_row, column=12).fill = color_map[color]
    return ws


def write_footprint_audit_tab(wb, matches):
    """One row per cap match: compare KiCad FP vs Mouser-described case."""
    ws = wb.create_sheet("Footprint_Audit")
    headers = ["Status", "Kind", "BOM value", "BOM footprint",
               "Analog refs", "Mouser Line #", "XLS row", "Cart Mouser #",
               "Cart Mfr #", "Cart description", "Detail"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True); cell.fill = HEADER_FILL

    for m in matches:
        d = m["demand"]; c = m["cart"]
        if d.kind != "C":
            continue
        fp_kicad = parse_kicad_cap_footprint(d.footprint)
        fp_cart  = parse_mouser_cap_spec(c.desc, c.mfr)
        status, note = audit_footprint(fp_kicad, fp_cart)
        mpn_note = fp_cart.get("mpn_note", "")
        if mpn_note:
            note = f"{note}  |  MPN decode: {mpn_note}"
        ws.append([status, d.kind, d.value, d.footprint,
                   refs_display(d), c.line, _excel_row(c.line), c.mouser,
                   c.mfr, c.desc, note])
        fill = {"OK": GREEN_FILL, "WARN": YELLOW_FILL,
                "MISMATCH": RED_FILL, "UNKNOWN": BLUE_FILL,
                "INSTALL": AMBER_FILL}[status]
        ws.cell(row=ws.max_row, column=1).fill = fill
    return ws


def write_overview(wb, cart_file, stats):
    ws = wb.create_sheet("Overview", 0)
    ws["A1"] = "xmitter Rev F — Analog-only Cart Diff"
    ws["A1"].font = Font(bold=True, size=16)
    ws["A2"] = f"Cart file : {cart_file}"
    ws["A3"] = f"BOM source: KiCAD/analog/analog.net (live)"
    ws["A4"] = f"Generated : {date.today().isoformat()}"
    ws["A4"].font = Font(italic=True, color="555555")
    ws["A6"] = "Rules:"
    ws["A6"].font = Font(bold=True)
    ws["A7"]  = (f"  • Overstock tolerance: up to +{OVERSTOCK_TOLERANCE} "
                 "over analog need is OK (price-break buys).")
    ws["A8"]  =  "  • Only excess beyond need+10 is flagged REDUCE."
    ws["A9"]  =  "  • Remove tab lists EVERY cart line not on the analog BOM."
    ws["A10"] =  "    Lines needed by ss_pa or lpf are tagged REMOVE (for ss_pa)"
    ws["A11"] =  "    etc. so you know to re-add them for a later order."
    ws["A12"] =  "  • Duplicate cart-line detection runs on Mouser# AND Mfr#."
    ws["A13"] =  ("  • 'Mouser Line #' = the line number Mouser assigns (col A in "
                  "the XLS, also shown in the web cart UI). 'XLS row' = that "
                  "entry's actual row in the spreadsheet (= Line # + 9).")
    ws["A14"] = "Tabs:"
    ws["A14"].font = Font(bold=True)
    ws["A15"] = "  • Add             — analog BOM demand still uncovered"
    ws["A16"] = "  • Remove          — everything NOT on analog BOM: REDUCE,"
    ws["A17"] = "                      REMOVE, REMOVE (for ss_pa|lpf), eff-dup"
    ws["A18"] = "  • Footprint_Audit — cap cart lines vs KiCad footprint"
    ws["A19"] = "                      (OK / INSTALL / WARN / MISMATCH / UNKNOWN)"
    ws["A20"] = "  • Matched_All     — every matched pair for sanity review"
    ws["A22"] = "Summary:"
    ws["A22"].font = Font(bold=True)
    r = 23
    for k, v in stats.items():
        ws[f"A{r}"] = f"  • {k}: {v}"
        r += 1

    ws.column_dimensions["A"].width = 90


def write_matched_all_tab(wb, matches):
    ws = wb.create_sheet("Matched_All")
    headers = ["Kind", "BOM value", "Analog refs", "BOM qty",
               "Qty used from cart", "Mouser Line #", "XLS row",
               "Cart Mouser #", "Cart Mfr #", "Cart qty", "Cart desc", "Note"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True); cell.fill = HEADER_FILL
    for m in sorted(matches, key=lambda m: (KIND_ORDER.get(m["demand"].kind, 50),
                                            m["demand"].value or "")):
        d = m["demand"]; c = m["cart"]
        ws.append([d.kind, d.value, refs_display(d), d.qty, m["qty_used"],
                   c.line, _excel_row(c.line), c.mouser, c.mfr, c.qty,
                   c.desc, m["note"]])
        if m["note"]:
            ws.cell(row=ws.max_row, column=12).fill = YELLOW_FILL


# ── Main ──────────────────────────────────────────────────────────────────

def main():
    from gen_cart_diff import CART_XLS
    print(f"Cart file: {CART_XLS.name}")

    print("Loading BOM demand (per board)...")
    per_board_demand = load_bom_per_board()

    print("Loading Mouser cart...")
    cart = load_cart()
    print(f"  {len(cart)} cart lines")

    # Analog match (this is what we care about)
    print("Matching cart vs analog BOM...")
    analog_demand = per_board_demand["analog"]
    a_matches, a_add, a_remove, a_overstock = \
        match_cart_to_demand(analog_demand, cart)
    print(f"  matched={len(a_matches)} add={len(a_add)} "
          f"remove={len(a_remove)} overstock={len(a_overstock)}")

    # Also match cart against ss_pa and lpf — tells us which "unneeded"
    # analog lines are actually earmarked for another board.
    other_board_demand = defaultdict(lambda: defaultdict(int))
    for board, demand in per_board_demand.items():
        if board == "analog":
            continue
        print(f"Matching cart vs {board} BOM (for other-board hints)...")
        b_matches, _, _, _ = match_cart_to_demand(demand, cart)
        for m in b_matches:
            if m["qty_used"] > 0:
                other_board_demand[m["cart"].line][board] += m["qty_used"]

    dup_notes = find_duplicates(cart)
    if dup_notes:
        print(f"Found {len(dup_notes)} cart lines flagged as duplicate/near-dup")

    # Across ALL boards: which cart lines were used for ANY demand?
    all_used_lines = {m["cart"].line for m in a_matches if m["qty_used"] > 0}
    for ln in other_board_demand:
        all_used_lines.add(ln)
    used_cart_objs = [c for c in cart if c.line in all_used_lines]
    eff_dup_notes = find_effective_dups(cart, a_remove, used_cart_objs)
    if eff_dup_notes:
        print(f"Found {len(eff_dup_notes)} cart lines that are effective "
              "duplicates (same part as a line that already covered demand)")

    # Convert analog_matches to {line#: qty_used}
    analog_matches = {}
    for m in a_matches:
        if m["qty_used"] > 0:
            analog_matches[m["cart"].line] = (
                analog_matches.get(m["cart"].line, 0) + m["qty_used"])

    stats = {
        "Analog demand groups"     : len(analog_demand),
        "Cart lines (total)"       : len(cart),
        "Matched to analog"        : len(analog_matches),
        "Add rows"                 : len(a_add),
        "Overstock rows"           : len(a_overstock),
        "Unmatched to analog"      : len(a_remove),
        "Duplicate/near-dup lines" : len(dup_notes),
    }

    wb = Workbook(); wb.remove(wb.active)
    write_overview(wb, CART_XLS.name, stats)
    write_add_tab(wb, a_add)
    write_remove_tab(wb, cart, analog_matches, a_overstock, a_remove,
                     other_board_demand, dup_notes, eff_dup_notes)
    write_footprint_audit_tab(wb, a_matches)
    write_matched_all_tab(wb, a_matches)

    # Column widths
    widths = {
        "Overview":         [90],
        "Add":              [8, 6, 22, 9, 15, 22, 50, 50, 55],
        "Remove":           [6, 9, 8, 22, 24, 20, 55, 9, 10, 9, 10, 18, 65],
        "Footprint_Audit":  [10, 6, 22, 50, 50, 9, 8, 22, 22, 55, 50],
        "Matched_All":      [6, 22, 50, 8, 9, 9, 8, 22, 22, 8, 55, 40],
    }
    for sn, ws_widths in widths.items():
        if sn not in wb.sheetnames:
            continue
        ws = wb[sn]
        for col, w in enumerate(ws_widths, start=1):
            ws.column_dimensions[chr(ord("A") + col - 1)].width = w

    DOCS.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"\nWrote {OUT}")


if __name__ == "__main__":
    main()
