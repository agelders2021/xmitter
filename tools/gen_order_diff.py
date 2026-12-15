"""
Upcoming-Mouser-order add/remove spreadsheet.

Accounts for stock on hand from prior purchase orders (Mouser + DigiKey)
minus what was consumed by the Rev A analog + Rev A frontpanel builds.
Resistors use the Resistor inventory(1).xlsx as authoritative stock.

Pipeline:
  1. Extract Rev A analog BOM from commit c21b3ad (gerbers submitted
     to JLCPCB 2026-07-14 — monolithic KiCAD/ project, 10 sheets).
     Extract Rev A frontpanel BOM from commit c8cae28 (2026-07-22).
  2. Load POs: 2 Mouser (.xls), 4 DigiKey (.csv) in Documentation/pos/.
  3. For caps/actives: match PO lines to Rev A BOM demand via the
     gen_cart_diff matcher. Remaining PO qty = stock on hand.
  4. For resistors: load Resistor inventory(1).xlsx directly.
  5. Load current cart (Cart_Dec14_0959AM.xls).
  6. Match current cart + stock (as one virtual pool) against Rev F
     analog BOM. Unmet demand → Add tab. Cart items not needed
     (after stock already satisfied part of the demand) → Remove tab.

Output: Documentation/order_diff.xlsx
"""
from __future__ import annotations
import sys, re, subprocess
from pathlib import Path
from dataclasses import dataclass, field, replace
from collections import defaultdict
from datetime import date
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_cart_diff import (
    norm_ohms, norm_farads, norm_mpn, Demand, CartLine, _group_items,
    match_cart_to_demand, is_quarter_watt_resistor, round_up_10, _R_RE_BURIED, _R_RE,
)
from gen_analog_diff import (
    parse_kicad_cap_footprint, parse_mouser_cap_spec, audit_footprint,
    _excel_row, find_duplicates, find_effective_dups,
    HEADER_FILL, RED_FILL, GREEN_FILL, YELLOW_FILL, BLUE_FILL, AMBER_FILL,
    KIND_ORDER,
)

REPO       = Path(__file__).resolve().parent.parent
POS_DIR    = REPO / "Documentation" / "POs"
CART_XLS   = Path(r"C:\Users\AlAnd\Downloads\Cart_Dec14_0557PM.xls")
INV_XLSX   = POS_DIR / "Resistor inventory(1).xlsx"
OUT        = REPO / "Documentation" / "order_diff.xlsx"

REV_A_ANALOG_COMMIT     = "c21b3ad"
REV_A_FRONTPANEL_COMMIT = "c8cae28"

REV_A_ANALOG_SHEETS = [
    "KiCAD/arduino.kicad_sch",
    "KiCAD/balun.kicad_sch",
    "KiCAD/bias.kicad_sch",
    "KiCAD/buffer_keyer.kicad_sch",
    "KiCAD/driver.kicad_sch",
    "KiCAD/front_panel.kicad_sch",
    "KiCAD/interface.kicad_sch",
    "KiCAD/lpf_output.kicad_sch",
    "KiCAD/pa.kicad_sch",
    "KiCAD/vfo.kicad_sch",
]
REV_A_FRONTPANEL_SHEETS = [
    "KiCAD/frontpanel/frontpanel.kicad_sch",
]

CURRENT_ANALOG_NETLIST = REPO / "KiCAD" / "analog" / "analog.net"

OVERSTOCK_TOL = 10


# ── Rev A BOM extraction from git ─────────────────────────────────────────

def git_show(commit: str, path: str) -> str | None:
    r = subprocess.run(
        ["git", "show", f"{commit}:{path}"],
        capture_output=True, encoding="utf-8", errors="replace", cwd=str(REPO),
    )
    return r.stdout if r.returncode == 0 else None


def parse_kicad_sch(text: str) -> list[dict]:
    """Return list of {ref, value, footprint, dnp} from a .kicad_sch file.

    Scans top-level (symbol ...) instance blocks. Skips power / label symbols
    (Reference starting with '#' or 'PWR') and DNP / exclude_from_board items.
    """
    results = []
    i = 0
    while i < len(text):
        m = re.search(r"\n\t\(symbol\n", text[i:])
        if not m:
            break
        start = i + m.start() + 1
        depth = 0
        j = start
        while j < len(text):
            if text[j] == "(": depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    block = text[start:j+1]
                    ref  = re.search(r'\(property "Reference" "([^"]+)"', block)
                    val  = re.search(r'\(property "Value" "([^"]+)"', block)
                    fp   = re.search(r'\(property "Footprint" "([^"]+)"', block)
                    desc = re.search(r'\(property "Description" "([^"]*)"', block)
                    dnp  = "(dnp yes)" in block or "(exclude_from_board yes)" in block
                    if ref:
                        ref_name = ref.group(1)
                        if not ref_name.startswith("#") and not ref_name.startswith("PWR"):
                            results.append({
                                "ref":   ref_name,
                                "value": val.group(1) if val else "",
                                "footprint": fp.group(1) if fp else "",
                                "description": desc.group(1) if desc else "",
                                "dnp":   dnp,
                            })
                    i = j + 1
                    break
            j += 1
        else:
            break
    return results


def extract_rev_a_bom(commit: str, sheets: list[str], board_label: str) -> list[dict]:
    """Return list of {board, ref, value, footprint, description} for one
    historical board state."""
    items = []
    for sh in sheets:
        text = git_show(commit, sh)
        if text is None:
            continue
        for c in parse_kicad_sch(text):
            if c["dnp"]:
                continue
            items.append({
                "board": board_label,
                "ref":   c["ref"],
                "value": c["value"],
                "footprint": c["footprint"],
                "description": c["description"],
                "sheet": Path(sh).stem,
            })
    return items


# ── PO loaders ────────────────────────────────────────────────────────────

@dataclass
class POLine:
    source:    str   # "280659126.xls", "DK_PRODUCTS_100220431.csv", etc.
    mfr:       str
    mouser:    str   # Mouser or DK part #
    manufacturer: str
    desc:      str
    qty:       int


def load_mouser_po(path: Path) -> list[POLine]:
    df = pd.read_excel(path, engine="xlrd", header=None)
    out = []
    for i in range(1, len(df)):
        row = df.iloc[i].values
        try:
            qty = int(row[10])
        except Exception:
            continue
        mouser = str(row[6]) if pd.notna(row[6]) else ""
        mfr    = str(row[7]) if pd.notna(row[7]) else ""
        desc   = str(row[8]) if pd.notna(row[8]) else ""
        if not mfr:
            continue
        out.append(POLine(source=path.name, mfr=mfr, mouser=mouser,
                          manufacturer="", desc=desc, qty=qty))
    return out


def load_digikey_po(path: Path) -> list[POLine]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    # Column names seen: Index, DigiKey Part #, Manufacturer Part Number,
    # Manufacturer, Description, Customer Reference, Quantity, Backorder
    out = []
    for _, row in df.iterrows():
        mfr = row.get("Manufacturer Part Number", "")
        if pd.isna(mfr) or not str(mfr).strip():
            continue
        try:
            qty = int(row["Quantity"])
        except Exception:
            continue
        out.append(POLine(
            source=path.name,
            mfr=str(mfr).strip(),
            mouser=str(row.get("DigiKey Part #", "")).strip(),
            manufacturer=str(row.get("Manufacturer", "")).strip(),
            desc=str(row.get("Description", "")).strip(),
            qty=qty,
        ))
    return out


def load_all_pos() -> list[POLine]:
    lines = []
    for f in sorted(POS_DIR.iterdir()):
        if f.name.startswith("Cart_"):
            continue
        if f.suffix == ".xls":
            lines.extend(load_mouser_po(f))
        elif f.suffix == ".csv" and f.name.startswith("DK_"):
            lines.extend(load_digikey_po(f))
    return lines


# ── Resistor inventory loader ─────────────────────────────────────────────

def load_resistor_inventory() -> dict[float, int]:
    """Return {ohms: qty} from the inventory spreadsheet."""
    wb = load_workbook(INV_XLSX, data_only=True)
    ws = wb["Resistors"]
    stock = {}
    # Header at row 4, data from row 5
    for r in range(5, ws.max_row + 1):
        value = ws.cell(row=r, column=1).value
        ohms  = ws.cell(row=r, column=2).value
        qty   = ws.cell(row=r, column=3).value
        if ohms is None or qty is None:
            continue
        try:
            ohms_f = float(ohms)
            qty_i  = int(qty)
        except Exception:
            continue
        # If the value already exists (duplicate rows), sum
        stock[round(ohms_f, 6)] = stock.get(round(ohms_f, 6), 0) + qty_i
    return stock


# ── CartLine shim for PO lines so we can reuse the matcher ────────────────

def po_lines_as_cartlines(po_lines: list[POLine]) -> list[CartLine]:
    """Convert POLine entries into synthetic CartLine objects usable by
    match_cart_to_demand. Line numbers assigned sequentially; preserves
    source + Mfr PN + desc + qty."""
    out = []
    for i, p in enumerate(po_lines, start=1):
        c = CartLine(
            line=10000 + i,  # offset from real cart line nums
            mouser=p.mouser,
            mfr=p.mfr,
            manufacturer=p.manufacturer,
            desc=p.desc,
            qty=p.qty,
            mpn_raw=(p.mfr or "").upper().replace(" ", ""),
        )
        # Re-run the kind-hint classifier from load_cart. Easiest: inline
        # the same regex ladder.
        desc_lo = (p.desc or "").lower()
        if "trimmer resistor" in desc_lo:
            c.kind_hint = "RV"
            from gen_cart_diff import ohms_from_desc, ohms_from_mfr
            c.ohms = ohms_from_desc(p.desc) or ohms_from_mfr(p.mfr)
        elif "resistor" in desc_lo or re.search(r"\bohm\b", desc_lo):
            c.kind_hint = "R"
            from gen_cart_diff import ohms_from_desc, ohms_from_mfr
            c.ohms = ohms_from_desc(p.desc) or ohms_from_mfr(p.mfr)
            if "1w" in desc_lo: c.extras = "1w"
            elif "2w" in desc_lo: c.extras = "2w"
            elif "5w" in desc_lo: c.extras = "5w"
        elif ("capacitor" in desc_lo and
              any(k in desc_lo for k in ("mlcc","ceramic","electrolytic",
                                          "tantalum","film capacitor",
                                          "multilayer","aluminum"))):
            c.kind_hint = "C"
            from gen_cart_diff import cap_from_desc
            c.farads_pf = cap_from_desc(p.desc)
        elif "zener" in desc_lo or "schottky" in desc_lo or "rectifier" in desc_lo or "diode" in desc_lo:
            c.kind_hint = "D"; c.mpn_key = norm_mpn(p.mfr)
        elif "transistor" in desc_lo or "mosfet" in desc_lo or "bipolar" in desc_lo:
            c.kind_hint = "Q"; c.mpn_key = norm_mpn(p.mfr)
        elif "relay" in desc_lo:
            c.kind_hint = "K"; c.mpn_key = norm_mpn(p.mfr)
        elif ("op amp" in desc_lo or "operational" in desc_lo or "ldo" in desc_lo
              or "regulator" in desc_lo or "dac" in desc_lo or "logic" in desc_lo
              or "buffer" in desc_lo or "line driver" in desc_lo
              or "analog switch" in desc_lo or "voltage converter" in desc_lo
              or "receiver" in desc_lo or "monostable" in desc_lo):
            c.kind_hint = "U"; c.mpn_key = norm_mpn(p.mfr)
        elif "inductor" in desc_lo or "choke" in desc_lo:
            c.kind_hint = "L"; c.mpn_key = norm_mpn(p.mfr)
        elif "polyfuse" in desc_lo or "fuse" in desc_lo:
            c.kind_hint = "F"; c.mpn_key = norm_mpn(p.mfr)
        elif "switch" in desc_lo:
            c.kind_hint = "SW"; c.mpn_key = norm_mpn(p.mfr)
        elif "connector" in desc_lo or "terminal block" in desc_lo or "jack" in desc_lo:
            c.kind_hint = "J"; c.mpn_key = norm_mpn(p.mfr)
        else:
            c.kind_hint = "Other"; c.mpn_key = norm_mpn(p.mfr)
        out.append(c)
    return out


# ── Build demand groups from a flat BOM item list ─────────────────────────

def bom_to_demand_groups(items: list[dict]) -> dict:
    """Wrap gen_cart_diff._group_items so it works on our item list."""
    # _group_items wants items with keys: board, ref, value, footprint,
    # description. Already in that shape.
    return _group_items(items)


# ── Current Rev F analog BOM ──────────────────────────────────────────────

def load_current_analog_bom() -> list[dict]:
    from gen_cart_diff import parse_netlist, collect_dnp_refs, ref_to_sheet
    comps = parse_netlist(str(CURRENT_ANALOG_NETLIST))
    dnp = collect_dnp_refs("analog")
    sheet_map = ref_to_sheet("analog")
    out = []
    for c in comps:
        if c["ref"] in dnp or c["ref"].startswith("#"):
            continue
        out.append({
            "board": "analog",
            "ref":   c["ref"],
            "value": c["value"],
            "footprint": c["footprint"],
            "description": c["description"],
            "sheet": sheet_map.get(c["ref"], "?"),
        })
    return out


# ── Cart loader (reuses gen_cart_diff.load_cart with path override) ──────

def load_current_cart() -> list[CartLine]:
    import gen_cart_diff as gcd
    gcd.CART_XLS = CART_XLS
    return gcd.load_cart()


# ── Main computation ──────────────────────────────────────────────────────

def compute_stock_on_hand(po_lines, rev_a_items):
    """Match POs against Rev A consumption. Return:
       stock_remaining: list of CartLine with reduced qty (qty = what's left)
       consumed_log:    list of {po_line, rev_a_demand, qty_consumed, note}"""
    rev_a_demand = bom_to_demand_groups(rev_a_items)
    po_cart = po_lines_as_cartlines(po_lines)
    matches, add, remove, over = match_cart_to_demand(rev_a_demand, po_cart)
    # cart_remaining comes from inside match_cart_to_demand; re-derive:
    consumed = defaultdict(int)
    for m in matches:
        consumed[m["cart"].line] += m["qty_used"]
    stock = []
    for c in po_cart:
        left = c.qty - consumed.get(c.line, 0)
        if left > 0:
            stock.append(replace(c, qty=left))
    return stock, matches, add


# ── Spreadsheet writer ────────────────────────────────────────────────────

def _cap_voltage_from_value(value: str):
    if not value: return None
    m = re.search(r"\b(\d+(?:\.\d+)?)\s*V\b", value)
    return f"{m.group(1)}V" if m else None


def refs_display(d):
    by_board = defaultdict(list)
    for b, r in d.board_refs:
        by_board[b].append(r)
    parts = []
    for b in sorted(by_board):
        rs = sorted(by_board[b], key=lambda r: (r[:2],
                    int(re.search(r"(\d+)", r).group(1)) if re.search(r"(\d+)", r) else 0))
        parts.append(f"{b}:{','.join(rs)}")
    return "  |  ".join(parts)


def write_output(final_add, final_remove, final_matches, stock_remaining,
                 resistor_stock_used, rev_a_consumed, cart_file):
    wb = Workbook(); wb.remove(wb.active)

    # Overview
    ws = wb.create_sheet("Overview")
    ws["A1"] = "xmitter — Upcoming Mouser Order Diff"
    ws["A1"].font = Font(bold=True, size=16)
    ws["A2"] = f"Cart file : {cart_file.name}"
    ws["A3"] = f"Generated : {date.today().isoformat()}"
    ws["A3"].font = Font(italic=True, color="555555")
    ws["A5"] = "Stock accounting:"
    ws["A5"].font = Font(bold=True)
    ws["A6"] = "  • Caps / active components: stock = PO total - Rev A analog - Rev A frontpanel consumption"
    ws["A7"] = f"    (Rev A analog @ commit {REV_A_ANALOG_COMMIT}, Rev A frontpanel @ commit {REV_A_FRONTPANEL_COMMIT})"
    ws["A8"] = "  • Resistors: stock taken directly from Resistor inventory(1).xlsx"
    ws["A10"] = "Tabs:"
    ws["A10"].font = Font(bold=True)
    ws["A11"] = "  • Add               — Rev F analog demand still unmet after stock + cart"
    ws["A12"] = "  • Remove            — cart lines not needed (demand already satisfied by stock)"
    ws["A13"] = "  • Stock_Remaining   — purchase-order parts believed still on hand after Rev A"
    ws["A14"] = "  • Rev_A_Consumed    — what each PO line was consumed by on Rev A"
    ws["A15"] = "  • Resistor_Stock    — authoritative resistor inventory (inventory3 spreadsheet)"
    ws.column_dimensions["A"].width = 100

    # Add tab
    ws = wb.create_sheet("Add")
    headers = ["In stock", "Kind", "Value / MPN", "Voltage",
               "Analog qty short", "Order qty (10× for 1/4W)",
               "Footprint", "Analog refs", "Covered by stock", "Notes"]
    ws.append(headers)
    for c in ws[1]: c.font = Font(bold=True); c.fill = HEADER_FILL
    for d, short, note, from_stock in sorted(final_add,
            key=lambda t: (KIND_ORDER.get(t[0].kind, 50), t[0].value or "")):
        qty10 = round_up_10(short) if is_quarter_watt_resistor(d) else short
        voltage = _cap_voltage_from_value(d.value) if d.kind == "C" else ""
        ws.append(["", d.kind, d.value, voltage or "", short, qty10,
                   d.footprint, refs_display(d), from_stock, note])
        ws.cell(row=ws.max_row, column=2).fill = RED_FILL

    # Remove tab
    ws = wb.create_sheet("Remove")
    headers = ["Done", "Mouser Line #", "XLS row", "Mouser #", "Mfr #",
               "Manufacturer", "Description", "Cart qty",
               "Still needed", "Allowed", "Action", "Reason"]
    ws.append(headers)
    for c in ws[1]: c.font = Font(bold=True); c.fill = HEADER_FILL
    for entry in sorted(final_remove, key=lambda e: e["cart"].line):
        c = entry["cart"]
        ws.append(["", c.line, _excel_row(c.line), c.mouser, c.mfr,
                   c.manufacturer, c.desc, c.qty,
                   entry["still_needed"], entry["allowed"],
                   entry["action"], entry["reason"]])
        color = {"REMOVE": RED_FILL, "REDUCE": YELLOW_FILL,
                 "REMOVE (for ss_pa)": BLUE_FILL, "REMOVE (for lpf)": BLUE_FILL,
                 "REMOVE (eff-dup)": YELLOW_FILL,
                 "KEEP (for other board)": BLUE_FILL,
                 "REMOVE (covered by stock)": GREEN_FILL}
        for k, v in color.items():
            if entry["action"].startswith(k):
                ws.cell(row=ws.max_row, column=11).fill = v
                break

    # Stock_Remaining tab
    ws = wb.create_sheet("Stock_Remaining")
    headers = ["Source", "Mfr #", "Mouser/DK #", "Description",
               "Qty remaining", "Kind hint"]
    ws.append(headers)
    for c in ws[1]: c.font = Font(bold=True); c.fill = HEADER_FILL
    for c in sorted(stock_remaining, key=lambda c: (c.mfr or "")):
        ws.append(["(derived)", c.mfr, c.mouser, c.desc[:70] if c.desc else "",
                   c.qty, c.kind_hint])

    # Rev_A_Consumed tab (what each PO line was matched to on Rev A)
    ws = wb.create_sheet("Rev_A_Consumed")
    headers = ["PO Mfr #", "PO Desc", "PO qty", "Qty consumed",
               "Rev A ref / value / footprint", "Note"]
    ws.append(headers)
    for c in ws[1]: c.font = Font(bold=True); c.fill = HEADER_FILL
    for m in sorted(rev_a_consumed, key=lambda m: m["cart"].mfr or ""):
        d = m["demand"]; c = m["cart"]
        ws.append([c.mfr, c.desc[:60] if c.desc else "", c.qty,
                   m["qty_used"],
                   f"{d.kind} {d.value} ({d.footprint})",
                   m["note"]])
        if m["note"]:
            ws.cell(row=ws.max_row, column=6).fill = YELLOW_FILL

    # Resistor_Stock tab
    ws = wb.create_sheet("Resistor_Stock")
    headers = ["Ohms", "Qty on hand", "Used by Rev F analog", "Still available"]
    ws.append(headers)
    for c in ws[1]: c.font = Font(bold=True); c.fill = HEADER_FILL
    for ohms in sorted(resistor_stock_used):
        on_hand, used = resistor_stock_used[ohms]
        remaining = on_hand - used
        ws.append([ohms, on_hand, used, remaining])
        if remaining < 0:
            ws.cell(row=ws.max_row, column=4).fill = RED_FILL
        elif remaining < 5:
            ws.cell(row=ws.max_row, column=4).fill = YELLOW_FILL
        else:
            ws.cell(row=ws.max_row, column=4).fill = GREEN_FILL

    # Column widths
    widths = {
        "Overview":         [100],
        "Add":              [8, 6, 22, 9, 15, 22, 50, 50, 15, 55],
        "Remove":           [6, 10, 8, 22, 24, 20, 55, 9, 12, 9, 25, 65],
        "Stock_Remaining":  [10, 24, 24, 55, 12, 10],
        "Rev_A_Consumed":   [24, 55, 8, 10, 45, 40],
        "Resistor_Stock":   [12, 12, 22, 15],
    }
    for sn, ws_widths in widths.items():
        if sn not in wb.sheetnames: continue
        ws = wb[sn]
        for col, w in enumerate(ws_widths, start=1):
            ws.column_dimensions[chr(ord("A") + col - 1)].width = w

    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    return OUT


# ── Driver ────────────────────────────────────────────────────────────────

def main():
    print("Step 1: extract Rev A BOMs from git ...")
    rev_a_analog = extract_rev_a_bom(REV_A_ANALOG_COMMIT, REV_A_ANALOG_SHEETS, "revA-analog")
    rev_a_fp     = extract_rev_a_bom(REV_A_FRONTPANEL_COMMIT, REV_A_FRONTPANEL_SHEETS, "revA-frontpanel")
    print(f"  Rev A analog     : {len(rev_a_analog)} components (non-DNP)")
    print(f"  Rev A frontpanel : {len(rev_a_fp)} components (non-DNP)")
    rev_a_all = rev_a_analog + rev_a_fp

    print("Step 2: load POs ...")
    po_lines = load_all_pos()
    print(f"  {len(po_lines)} PO line items across all orders")

    print("Step 3: match POs vs Rev A consumption ...")
    stock_remaining, rev_a_consumed, rev_a_uncovered = compute_stock_on_hand(
        po_lines, rev_a_all)
    print(f"  stock-on-hand lines : {len(stock_remaining)}")
    print(f"  consumed matches    : {len(rev_a_consumed)}")
    print(f"  Rev A demand not found in POs : {len(rev_a_uncovered)}")

    print("Step 4: load resistor inventory ...")
    r_stock = load_resistor_inventory()
    total_r = sum(r_stock.values())
    print(f"  {len(r_stock)} distinct resistor values, {total_r} pieces total")

    print("Step 5: load current cart + Rev F analog BOM ...")
    cart = load_current_cart()
    print(f"  {len(cart)} cart lines")
    rev_f_items = load_current_analog_bom()
    rev_f_demand = bom_to_demand_groups(rev_f_items)
    print(f"  Rev F analog: {len(rev_f_items)} components, {len(rev_f_demand)} demand groups")

    print("Step 6: compute diff ...")

    # Apply resistor-inventory stock to Rev F resistor demand FIRST (before matcher).
    # Track which demand groups were partially or fully satisfied by inventory.
    # Uses 1% fuzzy match so 49.9R demand picks up 50R inventory, etc.
    r_stock_remaining = dict(r_stock)   # mutable copy — decrement as consumed
    resistor_stock_used = {}   # ohms -> (on_hand, used)
    resistor_covered = {}      # id(d) -> qty covered by inventory stock
    resistor_covered_from = {} # id(d) -> ohms value actually consumed from

    def find_inventory_match(target_ohms):
        """Return (ohms_key, remaining_qty) for best fuzzy-match in stock.
        Prefer an exact match; otherwise within 1%, prefer closest."""
        if target_ohms in r_stock_remaining and r_stock_remaining[target_ohms] > 0:
            return target_ohms, r_stock_remaining[target_ohms]
        best = None
        best_err = 0.01
        for ohms, qty in r_stock_remaining.items():
            if qty <= 0: continue
            err = abs(ohms - target_ohms) / max(target_ohms, 1e-9)
            if err < best_err:
                best_err = err; best = (ohms, qty)
        return best if best else (None, 0)

    for key, d in rev_f_demand.items():
        if d.kind != "R" or d.ohms is None: continue
        inv_ohms, on_hand = find_inventory_match(d.ohms)
        used = min(d.qty, on_hand) if inv_ohms is not None else 0
        resistor_covered[id(d)] = used
        if used > 0 and inv_ohms is not None:
            resistor_covered_from[id(d)] = inv_ohms
            r_stock_remaining[inv_ohms] -= used
            # Record under the demand's own ohms AND the inventory's ohms
            prev = resistor_stock_used.get(inv_ohms, (r_stock.get(inv_ohms, 0), 0))
            resistor_stock_used[inv_ohms] = (prev[0], prev[1] + used)
        else:
            resistor_stock_used[round(d.ohms, 6)] = (0, 0)  # no stock; record for Add tab clarity
    # Fill in rows for inventory values Rev F didn't touch
    for ohms, qty in r_stock.items():
        if ohms not in resistor_stock_used:
            resistor_stock_used[ohms] = (qty, 0)

    # Build virtual cart: real cart + stock_remaining (for caps/actives)
    # Demand remaining after resistor-stock reduction:
    reduced_demand = {}
    for key, d in rev_f_demand.items():
        resistor_pre_covered = resistor_covered.get(id(d), 0)
        if resistor_pre_covered >= d.qty:
            continue   # fully satisfied by resistor inventory
        # Clone demand with reduced qty
        d2 = Demand(
            kind=d.kind, value=d.value, footprint=d.footprint,
            desc=d.desc, ohms=d.ohms, farads_pf=d.farads_pf, extras=d.extras,
        )
        d2.board_refs = d.board_refs[resistor_pre_covered:]   # list slice ≠ precise but we only care about qty
        reduced_demand[key] = d2

    # Combine stock + cart into a single matcher pool. Stock lines are
    # labeled so we can distinguish them later.
    combined_cart = []
    # Renumber stock lines to a different range (offset by 20000 to not collide)
    for i, c in enumerate(stock_remaining, start=1):
        c2 = replace(c, line=20000 + i, mouser=f"(STOCK) {c.mouser}")
        combined_cart.append(c2)
    combined_cart.extend(cart)

    matches, add_rows, _, overstock_rows = match_cart_to_demand(reduced_demand, combined_cart)

    # Build Add output: short qty + "covered by stock" hint
    stock_coverage = defaultdict(int)
    cart_coverage  = defaultdict(int)
    for m in matches:
        if m["cart"].line >= 20000:
            stock_coverage[id(m["demand"])] += m["qty_used"]
        else:
            cart_coverage[id(m["demand"])] += m["qty_used"]

    final_add = []
    for d, short, note in add_rows:
        if d.kind == "TP": continue
        # Full qty (including resistor inventory coverage) must be shown in context
        orig_d = None
        for key, od in rev_f_demand.items():
            if (od.kind, od.value, od.footprint) == (d.kind, d.value, d.footprint):
                orig_d = od; break
        r_covered = resistor_covered.get(id(orig_d), 0) if orig_d else 0
        s_covered = stock_coverage.get(id(d), 0)
        cov_note = []
        if r_covered: cov_note.append(f"{r_covered} from resistor inventory")
        if s_covered: cov_note.append(f"{s_covered} from PO stock")
        from_stock = ", ".join(cov_note) if cov_note else ""
        final_add.append((orig_d or d, short, note, from_stock))

    # Build Remove output
    cart_remaining_qty = {c.line: c.qty for c in cart}
    for m in matches:
        if m["cart"].line < 20000:
            cart_remaining_qty[m["cart"].line] -= m["qty_used"]

    final_remove = []
    for c in cart:
        left = cart_remaining_qty.get(c.line, c.qty)
        used = c.qty - left
        if left <= OVERSTOCK_TOL and used > 0:
            continue  # within tolerance, don't flag
        if used > 0:
            # Partial use — allowed up to used + tolerance
            allowed = used + OVERSTOCK_TOL
            if c.qty > allowed:
                final_remove.append({
                    "cart": c,
                    "still_needed": used,
                    "allowed": allowed,
                    "action": "REDUCE",
                    "reason": (f"Analog uses {used} (incl. stock), allowed up "
                               f"to {allowed} (+{OVERSTOCK_TOL} price-break). "
                               f"Reduce by {c.qty - allowed}."),
                })
            continue
        # Fully unused by analog. Check if covered-by-stock or truly unneeded.
        # Simple rule for now: if the part matched ANY stock line that was then
        # used by Rev F → "covered by stock"; otherwise "not needed".
        matching_stock = [m for m in matches if m["cart"].line >= 20000
                          and m["qty_used"] > 0
                          and (
                              (m["cart"].kind_hint == c.kind_hint == "R"
                               and m["cart"].ohms is not None and c.ohms is not None
                               and abs(m["cart"].ohms - c.ohms) / max(c.ohms, 1e-9) < 0.01)
                              or (m["cart"].kind_hint == c.kind_hint == "C"
                                  and m["cart"].farads_pf is not None and c.farads_pf is not None
                                  and abs(m["cart"].farads_pf - c.farads_pf) / max(c.farads_pf, 1e-9) < 0.03)
                              or (m["cart"].mpn_key and m["cart"].mpn_key == c.mpn_key)
                          )]
        if matching_stock:
            final_remove.append({
                "cart": c, "still_needed": 0, "allowed": 0,
                "action": "REMOVE (covered by stock)",
                "reason": (f"This part is already on hand (from "
                           f"{matching_stock[0]['cart'].mouser}). "
                           "Remove from cart — no new order needed."),
            })
        else:
            final_remove.append({
                "cart": c, "still_needed": 0, "allowed": 0,
                "action": "REMOVE",
                "reason": "No Rev F analog demand; not covered by stock either.",
            })

    print(f"  Add rows             : {len(final_add)}")
    print(f"  Remove rows          : {len(final_remove)}")
    print(f"  Matched (cart+stock) : {len(matches)}")

    out = write_output(final_add, final_remove, matches, stock_remaining,
                       resistor_stock_used, rev_a_consumed, CART_XLS)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
