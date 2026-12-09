# Keepout / Rule-Area workflow for protected GND patches

Procedure for adding a localized GND pour on an inner signal layer AND
preventing routing from carving through it.  Written for the xmitter
analog board where In2.Cu (display alias `ISig`) is a signal layer and
we want a continuous GND reference specifically under the RF path
(Si5351 → DGFET → Chebyshev LPF → LM7171 PP).  Pattern generalizes to
any "I want GND here but nothing else" region on any board.

Three objects are involved and they must all be on the same layer:

1. A **filled zone** (net = GND) that provides the actual pour.
2. A **rule area** (keepout) with "No tracks" that blocks any signal
   from being routed into the region.
3. A **lock** on both so routine editing doesn't accidentally delete
   or resize them.

Omitting step 2 is the most common mistake: a GND zone on its own
doesn't stop you from routing a signal across it — the fill just
carves a channel around the signal trace, breaking the GND
continuity exactly where you wanted it intact.

## Step 1 — Draw the local GND zone

1. **Set active layer** to the inner signal layer where you want the
   pour.  On this board that's `ISig` (which is `In2.Cu` internally).
   Click the layer row in the right-side Appearance panel, or press
   `PgUp` / `PgDn` until its swatch is highlighted.
2. **Right toolbar → "Add filled zone"** (solid-square icon, about
   halfway down).
3. **Click your first corner** anywhere just outside the region you
   want to protect.  Zone Properties dialog opens:
   - Net: `GND` (type to filter, or scroll)
   - Layer: `ISig` (should be pre-selected)
   - Priority: leave at 0 (nothing else on this layer to conflict)
   - Clearance / min thickness / thermal gap: defaults
     (0.25 / 0.25 / 0.5 mm)
   - OK
4. **Click remaining corners** to outline the region.  For RF: enclose
   the Si5351 breakout, DGFET (Q2), Chebyshev LPF passives, LM7171 PP
   driver, and the interconnecting traces.
5. **Double-click** to close the polygon.
6. Press **`B`** to fill.  Solid GND copper should appear within the
   outline on ISig.

## Step 2 — Add the Rule Area (keepout) over the same region

1. **Right toolbar → "Add rule area"** (icon near the Add Zone icon;
   hover for tooltip "Add a rule area").
2. **Click your first corner**.  Rule Area Properties dialog opens:
   - **Layer**: tick `ISig` only (untick anything else)
   - **Keepout rules**:
     - ✅ No tracks — prevents any signal trace from being routed in
       this region
     - ⬜ No vias — leave UNchecked so GND stitching vias still work
       inside the pour
     - ⬜ No zones — leave UNchecked so your GND zone from Step 1 stays
     - ⬜ No pads / No footprints — leave UNchecked so any existing
       SMD/THT pads in the area continue working
   - Outline hatch display: default is fine
   - OK
3. **Trace the same polygon** as the GND zone.  Fast way: hover near
   each GND-zone corner — KiCad snaps the cursor to that vertex.
4. **Double-click** to close.

Visual result: the GND zone is a solid fill; the rule area overlays
it as a hatched/striped outline on the same layer.

## Step 3 — Lock both

1. **Box-select** both overlapping objects (click-and-drag a selection
   box around them).
2. In the Selection Filter panel (bottom of the Appearance panel),
   confirm **Zones** is ticked so both get selected.
3. **Right-click → Lock**.
4. Both now show a small padlock icon when hovered.  Neither can be
   moved, resized, or deleted until unlocked.

## Verify

- Try to route a signal trace through the keepout area on `ISig`.
  The router should refuse — cursor shows a "forbidden" symbol or the
  trace stub turns red and stops.
- Try the same on F.Cu or B.Cu.  Should work normally — the keepout
  is scoped to `ISig` only.
- Press `B` to be sure the GND zone is still filled after any poking
  around.

## If something's wrong

- **Router lets you draw through the keepout**: the Rule Area was
  created with no layer ticked, or with the wrong layer.  `E` on the
  rule area outline → Layers tab → tick only `ISig` → OK.  Retry.
- **GND zone isn't filling inside the keepout**: Rule Area has
  "No zones" checked.  `E` on the rule area → untick "No zones" → OK
  → `B`.
- **Stitching vias blocked inside the region**: Rule Area has
  "No vias" checked.  `E` → untick "No vias" → OK.
- **Can't delete either object**: still locked.  Click → right-click
  → Unlock, then delete.

## When else to use this pattern

- **Under RF front-end on receivers** (keeps analog GND quiet under
  LNA, mixer, etc.)
- **Under voltage references** (keeps VREF noise-free)
- **Under ADC input traces** (prevents digital noise from the signal
  layer coupling into sample paths)
- **Under precision instrumentation amps** (op-amp common-mode
  rejection depends on clean GND reference)
- **Under an MCU's crystal / oscillator footprint** (keeps clock
  jitter from coupling into power/signal planes)

Any time the rule "signals on this layer must not break the GND
reference here" applies, the GND-zone + keepout + lock combo is
the right tool.
