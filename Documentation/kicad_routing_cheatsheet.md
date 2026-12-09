# KiCad 10 PCB Routing Cheatsheet

Compact shortcut reference for hand-routing the xmitter analog board.
Habit worth building: hit `B` after every substantive routing change,
and glance at DRC every ~10 traces. Catching a clearance mistake
immediately is way faster than untangling it later.

## Routing

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ X                    │ Start routing a single track (from selected pad or cursor)   │
│ 6                    │ Route differential pair (rarely needed here)                 │
│ Esc or double-click  │ Finish current trace                                         │
│ /                    │ Toggle 45°/90° trace angle mode while routing                │
│ Enter                │ Finalize current trace to cursor position                    │
│ Backspace            │ Remove last placed segment while routing                     │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## Layers & vias

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ V                    │ Drop a via at cursor and switch to next layer (mid-trace)    │
│ Ctrl+/               │ Toggle active layer without dropping a via                   │
│ Page Up               │ Switch active layer to F.Cu (front copper)                  │
│ Page Down             │ Switch active layer to B.Cu (back copper)                   │
│ + / −                │ Cycle to next/previous copper layer (works with >2 layers)   │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

PgUp / PgDn work anytime — not just while routing.  For mouse-only
flipping, the layer swatches in the top toolbar (left side of the
canvas) act as one-click shortcuts for each enabled copper layer.

## Track width & router mode

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ W                    │ Increase track width to next preset                          │
│ Shift+W              │ Decrease track width to previous preset                      │
│ Ctrl+Shift+H         │ Toggle "highlight collisions" router mode                    │
│ Ctrl+Shift+B         │ Toggle "shove" (push and shove) router mode                  │
│ Ctrl+Shift+W         │ Toggle "walk around" router mode                             │
│ Shift+Space          │ Cycle router modes (highlight → shove → walk around)         │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## Edit & select

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ E                    │ Edit properties of selected item                             │
│ M                    │ Move (selection follows cursor until click)                  │
│ G                    │ Drag (keeps trace connections while moving)                  │
│ R                    │ Rotate selection                                             │
│ F                    │ Flip footprint to other side                                 │
│ Delete               │ Delete selected                                              │
│ Ctrl+Z / Ctrl+Y      │ Undo / Redo                                                  │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## Zones (ground pour)

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ B                    │ Refill all zones                                             │
│ Ctrl+B               │ Refill only the selected zone                                │
│ Ctrl+Shift+B         │ Unfill all zones (shows outlines only, faster to edit)       │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

### "B doesn't fill my pour" — troubleshooting

Failure symptoms usually mean one of these five things.  Walk them in
order; each takes ten seconds to check.

1. **No zone exists yet.**  `B` refills what's already there — it does
   not draw a new pour.  If you're on a freshly-started board and
   haven't drawn a GND pour outline, `B` is a silent no-op.  Fix:
   right toolbar → "Add filled zone" (solid-square icon) → click to
   draw an outline just inside the board edge → first click pops the
   Zone Properties dialog, set **Net = GND**, Layer = F.Cu (repeat
   for B.Cu), OK → double-click to close the polygon.  Then `B`.

2. **Zone exists but has no net assigned.**  If the Zone Properties
   dialog was dismissed with Net = `<no net>` or blank, KiCad refuses
   to fill because it doesn't know what net to attach the pour to.
   Fix: click the zone outline (or its edge) → `E` → set Net to GND
   in the "Net" field → OK → `B`.

3. **Zone is a keepout / rule area, not a fillable zone.**  Keepouts
   are drawn with the same "Add filled zone" tool but the "Keepout"
   checkbox in the properties dialog was checked and "Allow copper
   pour" was unchecked.  They will never fill — that's the point.
   Fix: if you meant a real pour, `E` on the zone → uncheck Keepout →
   OK → `B`.  Or delete and redraw as a normal zone.

4. **Display setting is showing outlines only.**  If `B` completes
   silently and you still see just hatched borders, the display mode
   is set to "outline only."  Fix: right-side Appearance panel →
   Objects tab → "Zones" section → set the display mode to
   **Filled**.  (Alternate quick fix: press `Ctrl+Shift+B` to unfill
   everything, then `B` again — sometimes forces a redraw.)

5. **The shortcut got re-bound or is going to the wrong window.**
   Uncommon but possible after a KiCad reinstall or preference reset.
   Fix: `Preferences → Preferences → Hotkeys → PCB Editor` → search
   for "Fill" → confirm `B` is bound to `Fill All Zones`.  If the
   PCB canvas doesn't have focus, `B` may be eaten by whatever panel
   does — click once on the canvas first, then `B`.

If none of those describe the failure, from the menu use
**Edit → Fill All Zones** instead of the shortcut.  That path always
runs regardless of hotkey / focus state, so it's the ground-truth
test.  If the menu action does nothing either, the problem is that
there are no fillable zones in the file — go back to point 1 or 2.

## View & navigation

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ F1 / F2              │ Zoom in / out                                                │
│ Home                 │ Zoom to fit board                                            │
│ Space                │ Reset relative origin at cursor (for measuring)              │
│ Alt+3                │ Toggle ratsnest ("airwires") visibility                      │
│ Ctrl+F5              │ Toggle 3D viewer                                             │
│ ` (backtick)         │ Refresh screen                                               │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## Measurement & info

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ Ctrl+Shift+M         │ Measure tool (click two points, get distance/angle)          │
│ ?                    │ Show all shortcuts for the current tool                      │
│ Hover on trace       │ Status bar shows: net name, class, layer, length             │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## DRC & save

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ Ctrl+S               │ Save                                                         │
│ Tools menu → DRC     │ Run Design Rules Check                                       │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## Grid & display

┌──────────────────────┬──────────────────────────────────────────────────────────────┐
│ Key                  │ Action                                                       │
├──────────────────────┼──────────────────────────────────────────────────────────────┤
│ 1 / 2 / 3            │ Switch between preset grid sizes                             │
│ Ctrl+Home            │ Recenter view at origin                                      │
└──────────────────────┴──────────────────────────────────────────────────────────────┘

## Cursor tricks

- Hold `Shift` to temporarily disable grid snap while moving
- 45°/90° constraint is automatic during routing; hold `Ctrl` in some
  editing modes to constrain motion to those angles

## Handy workflow

1. Set active layer in the layers panel (F.Cu / B.Cu).
2. Hover over a pad, press `X` — router snaps to that pad and follows
   the ratsnest airwire.
3. Click to place corners; `/` if you need a segment at a non-45° angle.
4. `V` mid-trace to drop a via and jump to the other side.
5. Click the destination pad to end.
6. `B` to refill the GND pour.
7. Repeat.

## Step-by-step: routing a single trace

The forgetful-user walkthrough.  Assumes PCB editor is open with a net
you want to connect (airwire visible between two pads).

1. **Set the active copper layer.**  Click the layer name in the
   right-side **Appearance** panel (F.Cu for top, B.Cu for bottom).
   The active layer shows as a highlighted swatch; new segments land
   on that layer.
2. **Start the router.**  Hover the cursor over a pad on the net, then
   press `X`.  A trace stub appears attached to the cursor, color-
   matched to the active layer.
3. **Lay segments.**  Left-click to anchor each corner.  The trace
   follows the cursor between clicks.  Default corner mode is 45°
   (horizontal, vertical, or 45° diagonal) — press `/` to cycle to
   90° or free-angle if needed.
4. **Dodge obstacles.**  If you push into another trace or pad, the
   router behavior depends on mode:
   - *Highlight collisions* (default): the stub turns red and stops;
     reposition.
   - *Shove*: existing traces get pushed aside to make room.
   - *Walk around*: router auto-detours around the obstacle.
   Switch modes mid-route with `Shift+Space`.
5. **Finish the trace.**  Click the destination pad, or double-click
   anywhere to stop at that point.  `Esc` aborts without saving the
   current trace.

## Placing a via (switching layers mid-trace)

Vias are placed implicitly, as a side effect of changing layers while
actively routing.

1. Start a trace (`X`) on, say, F.Cu.
2. Route until you want to switch sides.
3. Press `V`.  A via appears at the current cursor position and the
   trace continues on the opposite layer (B.Cu in this case).  The
   active layer swatch in the Appearance panel flips.
4. Continue clicking to lay segments on the new layer.
5. Finish with a click on the destination pad.

Via size comes from the current netclass.  To cycle presets mid-route,
press `'` (apostrophe).  Each netclass has its own via diameter/drill
set in Board Setup → Net Classes.

If you need to drop a standalone via (not during routing), press `V`
in no-tool mode — it opens the "Add Via" tool and you click to place.

## Routing on the back side

The Metro ESP32-S3 (U16) is mounted on B.Cu with top-side components
riding above, so most of the housekeeping gets routed on B.Cu while
the PA/power/RF side lives on F.Cu.  Three habits to build:

1. **Watch the color.**  F.Cu is red/orange, B.Cu is blue/green (per
   default color scheme).  If your trace color doesn't match the side
   you intend, your active layer is wrong — stop, `Esc`, flip layer.
2. **Flip the active layer quickly.**  With no tool active: click the
   layer name in the Appearance panel.  While routing: press `V`
   (which also drops a via) or `PgUp`/`PgDn` to cycle layers without
   dropping a via.
3. **Use "Flip Board" to see B.Cu from the component side.**  Menu
   View → Flip Board (`Ctrl+F`) mirrors the view.  Useful when B.Cu
   routing has to avoid top-side pads/components you can't see
   otherwise.  Flip back when done so silk and board outline read
   correctly.

### Starting a trace on B.Cu

The same `X` hotkey works, but make sure B.Cu is the active layer
first — otherwise the trace starts on F.Cu and you'll have to via
through immediately.  Fastest sequence:

1. Click `B.Cu` in the Appearance panel (or `PgDn` from F.Cu).
2. Hover the starting pad → `X`.
3. Route as usual.  Segments land on B.Cu.

### Going between layers

Mid-trace: `V` (drops a via, switches to opposite layer).
Standalone (with no active trace): place a via with `V`, then start a
new trace on the opposite side.

### Pads on the opposite layer

Through-hole pads (socket headers, J-connectors, screw terminals,
diodes, etc.) are accessible from both sides — no via needed; just
route to the pad on whichever layer you're on.  SMD pads are
single-sided — route on the matching layer, or via over to it.

## GND stitching vias (dual-GND plane boards)

On this board the two inner layers are both GND planes (In1.Cu and
In2.Cu).  A signal via that goes from F.Cu to B.Cu passes BETWEEN
those two GND planes but doesn't connect them to each other.  The
signal's return current needs to hop from In1.Cu to In2.Cu, and it
can only do that at a point where the two planes are shorted together
— i.e. a GND via.

Without a nearby GND via, the return current detours to the closest
GND via wherever that is, making a long loop around the signal via.
That loop is an antenna, and on a transmitter board it's a direct
source of EMI and self-interference.

**Fix: drop a GND stitching via next to every signal via that crosses
F.Cu ↔ B.Cu.**

### How to place a GND stitching via

Prerequisite: both inner GND zones are filled (`B` to refill).

1. Finish your signal via.  Note its position.
2. With no tool active, press `V` → "Add Via" tool activates.
3. Click a point ~0.5–1 mm away from the signal via (inside the GND
   pour, which it already is).
4. The via drops at the cursor.  Because the drill passes through
   both GND zones, the via automatically takes net = GND (the zones
   claim any via inside their pour whose net is not otherwise set).
5. No net dialog needed, no manual assignment.  Press `Esc` to exit
   the via tool.

Verify: hover the new via → status bar should read `Net: GND`.  If
it shows a different net or `<no net>`, select the via → `E` → set
Net = GND → OK.

### When else to stitch

- **Around the board perimeter**, every ~10–15 mm, especially near
  connectors and board-edge cable entries.  Confines return currents
  inside the board instead of radiating.
- **Along the RF path** (Si5351 → DGFET → Chebyshev LPF → LM7171
  output).  Every ~5 mm along a sensitive signal is overkill for
  14 MHz but cheap insurance.
- **Around fast digital switching** (Metro shift-register outputs,
  SPI).  Stitches every ~1 cm give those edges clean return paths.
- **Next to every decoupling cap**.  The cap's GND pad ties into
  both planes via a short via — the cap can then supply transient
  current from the plane directly, with no trace inductance.

### Multi-via stitching pattern (visual)

```
signal via
  ●       ← trace comes in from F.Cu
  ●       ← GND stitch via, ~0.5–1 mm away
```

For high-current GND transitions (e.g. PA return currents), drop
2–4 GND vias in parallel at the transition.  Via array ~2 mm on a
side.  Lowers inductance proportionally to via count.

## Keepout / Rule Area — protect a GND patch from routing

When you want GND on an inner signal layer (e.g. ISig = In2.Cu on
this board) UNDER a specific region and nothing to cut through it.
Full write-up in `Documentation/keepout.md`; quick version here.

**Three objects, same layer:**

1. **Filled zone** (Net=GND, Layer=ISig) — provides the actual pour.
2. **Rule area** (Layer=ISig, No tracks ticked, No vias UNticked) —
   blocks any signal trace from being routed through.
3. **Lock** both so routine edits don't delete them.

**Workflow:**

1. Set active layer = ISig (or whichever).
2. Right toolbar → **Add filled zone** → click corners → Zone
   Properties: Net=GND, Layer=ISig, defaults OK → double-click to
   close → `B` to fill.
3. Right toolbar → **Add rule area** → click corners (same outline;
   corners snap to existing zone vertices) → Rule Properties: Layer=
   tick ISig only, tick **No tracks**, leave No vias UNticked →
   double-click to close.
4. Box-select both → right-click → **Lock**.

**Omit step 2 and the GND zone is useless**: signals routed across it
just carve clearance channels through the pour, breaking the GND
reference exactly where you wanted it intact.

**Use for:** RF front-ends, voltage references, ADC input paths,
precision in-amps, crystal / oscillator footprints — anywhere "no
signals allowed on this layer here, but keep GND continuous" matters.

## Practical routing order (this board)

Consensus heuristic: **critical nets first regardless of length, then
short/obvious connections, then long flexible runs last.**  The short-
obvious ones have no routing flexibility, so locking them in early stops
a long net from stealing the one channel they need.

Suggested pass order on the analog board:

1. **Power and GND strategy first.**  +13.8 V star-feed, then +5 V,
   +12 V, −12 V, +3.3 V.  Wide traces per netclass.  Draw F.Cu + B.Cu
   GND zones early so most of the 174 GND unconnects clear by pour,
   not by trace.
2. **Sensitive RF / analog next.**  Si5351 → DGFET → Chebyshev LPF →
   LM7171 PP output path.  Keep short, controlled, no vias in the RF
   path if avoidable.
3. **Fault-shutdown latch loops.**  LM393 + CD74HC4066 + startup RC —
   these have tight timing/noise constraints, route cleanly.
4. **Short, obvious housekeeping connections.**  Decoupling caps,
   pull-ups, bypass networks adjacent to their ICs — anything with a
   single sensible path.
5. **Long flexible runs last.**  I²C (SDA/SCL), SPI, GPIO housekeeping,
   shift-register chains, UART, LED indicators — these have the most
   slack and can snake around whatever's already placed.
