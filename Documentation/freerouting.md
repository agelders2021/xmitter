# FreeRouting workflow

External autorouter for finishing the long tail of housekeeping nets
(I²C, SPI, GPIO, shift-register chains, LEDs) after manual routing of
power, RF, and sensitive analog is complete.

## Install (one time)

Already installed on this machine:

- **Version**: FreeRouting 2.6
- **Path**: `C:\Users\AlAnd\AppData\Local\freerouting\freerouting.exe`
- **Downloaded from**: https://github.com/freerouting/freerouting/releases/latest
- **Java**: bundled in the Windows x64 installer; no separate JRE needed

For a fresh install on a new machine: grab the latest
`freerouting-<version>-windows-x64.msi` (or .exe) installer from the
GitHub releases page.

## Per-run workflow

### 1. Prepare the board in KiCad

Before exporting, do as much manual routing as possible for:

- Power rails (+13.8V HighCurrent, +5V / +12V / −12V / +3.3V Power)
- RF chain (Si5351 → DGFET → LPF → LM7171 PP)
- Fault-shutdown latch loops (LM393 + CD74HC4066 + startup RC)
- Any sensitive analog paths (V_REF, PA_BIAS, SOURCE_SENSE)
- Known critical geometry (decoupling cap vias, star points, stitching)

Leave for FreeRouting:

- Housekeeping digital nets (I²C, SPI, GPIO, shift-register chains)
- LED indicators
- Any net that doesn't have a specific layout constraint

Make sure all netclasses are correct — FreeRouting respects the
per-netclass track widths, via sizes, and clearances you've set.

### 2. Export DSN from KiCad

1. In PCB editor: **File → Export → Specctra DSN...**
2. Accept the default filename (`analog.dsn` next to the kicad_pcb).
3. Save.

Verify `KiCAD/analog/analog.dsn` exists.

### 3. Open DSN in FreeRouting

1. Launch `C:\Users\AlAnd\AppData\Local\freerouting\freerouting.exe`
   (Start menu shortcut usually works too).
2. "Open your design" → browse to the `.dsn` just exported → open.
3. FreeRouting loads the board (seconds to tens of seconds for large
   boards).

### 4. Configure layers — IMPORTANT for the 4-layer dual-plane stackup

The GND plane layer (In1.Cu on this board) must NOT be used for
signal routing.  FreeRouting doesn't know about your stackup intent,
so you have to tell it.

1. Menu: **Parameters → Autorouter Parameters** (or Rules →
   Autorouter, depending on exact FR 2.6 menu label).
2. Find the **Layers** panel.
3. **Mark In1.Cu as inactive** (uncheck "route on this layer" or
   equivalent).
4. Leave F.Cu, In2.Cu (ISig), B.Cu active.
5. Set preferred directions to encourage orderly routing:
   - F.Cu: horizontal
   - In2.Cu (ISig): vertical
   - B.Cu: horizontal (or "no preference")
6. Apply / OK.

Also verify via usage is set to through-vias (no blind/buried unless
you've specifically designed for them).

### 5. Run the autorouter

Scope options:

- **Whole board** (recommended first pass): routes every remaining
  unconnected net.  Progress indicator shows passes / vias placed /
  ripup iterations.  Takes 30 seconds to several minutes.
- **Single net**: right-click a specific net in the net list → route
  only that net.

Menu: **Autoroute → Run** (or the toolbar Play button).

Let the first run complete without interruption.

### 6. Export Specctra Session File

1. Menu: **File → Export Specctra Session File**.
2. Save as `analog.ses` next to the `.dsn`.

### 7. Import SES into KiCad

1. In KiCad PCB editor: **File → Import → Specctra Session...**
2. Point at `analog.ses`.
3. KiCad imports tracks and vias; existing manual routing is
   preserved; FreeRouting's additions appear on top.

### 8. Review and clean up

- Toggle layers in the Appearance panel to see what went where.
- Run DRC to catch anything FreeRouting slipped past the rules.
- Any ugly / inefficient routes: select, delete, re-route by hand.
- Check that RF keepout on In2.Cu was respected (no signal tracks
  should cross through the RF-area GND patch).

## Common gotchas

- **FreeRouting doesn't see keepouts on inner GND planes if you
  marked the layer inactive** (because the layer is "off" entirely).
  That's fine — nothing was going to route there anyway.
- **The keepout on In2.Cu DOES apply** because that layer is active
  for routing.  Verify by checking that no tracks cross the RF-area
  outline.
- **Net names get mangled slightly** on DSN round-trip (special
  characters, slashes).  Usually fine but worth a DRC sanity pass.
- **Via sizes may not match netclass defaults** exactly on import —
  FreeRouting uses its own via definitions.  If widths look off,
  select the via → Properties → Use Netclass Values.

## Project convention

- Save DSN and SES files to `KiCAD/analog/` (same dir as the kicad_pcb).
- `.dsn` and `.ses` are intermediate artifacts — they can be deleted
  after SES import.  Add to `.gitignore` if not already there.
- Commit the resulting routed `.kicad_pcb` separately from manual
  routing commits, with a descriptive message like "autorouted
  housekeeping nets via FreeRouting".
