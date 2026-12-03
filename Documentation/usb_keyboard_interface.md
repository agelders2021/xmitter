# USB Keyboard Interface (CH9350L)

Dedicated USB-host subsystem on the analog board. A chassis-mounted
USB-A female jack accepts any standard USB keyboard; the CH9350L
enumerates it, decodes HID, and delivers keystrokes to the Metro ESP32-S3
over a plain UART. Metro's own native USB-C port stays free for
programming / debug.

Datasheet: WCH CH9350L v2.3 (English). Local copy, if archived, lives at
`Documentation/CH9350DS.pdf` (currently in Downloads folder).

## Block diagram (simpler than initially drafted)

The datasheet reveals four simplifications vs. my first sketch:

1. **No external crystal needed.** The chip has a built-in oscillator.
   `xOSC` (pin 6) is an external-clock *enable*, active LOW. Leave it
   floating -- the internal clock runs. Y100 and the two load caps
   deleted from the BOM.
2. **Only one USB port used.** Lower-computer mode exposes two
   USB-host ports (DP/DM and HP/HM). We only need one for a keyboard.
   HP/HM (pins 29, 30) stay floating.
3. **All config pins default to the right state** via internal pull-ups.
   S0/S1 default = state 0/1 (standard HID). BAUD0/BAUD1 default =
   115200 baud. SEL default = lower-computer mode. All can be left
   floating; external pull-ups to VDD33 are optional robustness.
4. **No regulator sub-circuit.** VDD33 is the chip's internal LDO
   output; just needs a 3.3 uF cap to GND. No separate 3.3 V rail
   routing.

```
                                            +5V rail (from Metro / +5V on board)
                                              |
                                              +-- FB1 (ferrite) -- F1 (polyfuse 500 mA)
                                                                          |
                                                                  (VBUS to USB-A jack)
                                              |                           |
                                              +-- C100 (0.1 uF)         C102 10 uF + C103 100 nF
                                              |                           |
                                              v                           v
                                       U100 CH9350L                 J_USB_HOST (4-pin screw terminal)
                                       pin 41 VIN5                  pin 1: VBUS
                                       pin 42 VDD33 - C101 3.3 uF   pin 2: D-   ___ USBLC6-2SC6 ___ to U100 pin 32 (DM)
                                       pin 18 VSS   --- GND         pin 3: D+   ___ USBLC6-2SC6 ___ to U100 pin 31 (DP)
                                       pin 3  RST   --- GND         pin 4: GND
                                       pin 6  xOSC  floating        shield -> chassis GND (one end only)
                                       pin 4 S0 \
                                       pin 5 S1  \ all floating (internal pull-ups give defaults)
                                       pin 37 BAUD1 /
                                       pin 38 BAUD0 /
                                       pin 45 SEL  /   (or tie to VDD33 via 10 K for robustness)
                                       pin 28 TXD  ---> Metro D0 (= USB_KBD_UART_TX, Metro-side RX)
                                       pin 27 RXD  <--- Metro D1 (= USB_KBD_UART_RX, Metro-side TX)
                                       pin 48 LED0 ---> optional status LED via 1 K to VDD33
                                       pin 1  LED1 ---> optional port-1 activity LED via 1 K to VDD33
                                       pin 2  LED2 floating (port 2 unused)
                                       pin 26 TNOW floating (no 485 bus)
                                       pin 7  DEBUG floating
                                       pins 16, 17 XI, XO floating (reserved per datasheet)
                                       pins 21-24 IO1-IO4 floating (not used)
                                       pin 29 HP floating (port 2 unused)
                                       pin 30 HM floating (port 2 unused)
                                       NC pins (8, 9, 10, 11, 12, 13, 14, 15, 19, 20, 25,
                                                33, 34, 35, 36, 39, 40, 43, 44, 46, 47)
                                           all floating -- MUST be left unconnected
```

## BOM additions

Reference convention: 100-series so new refs stay clear of existing 1-99.

- **U100 CH9350L**   : LQFP-48, 7x7 mm, 0.5 mm pitch. Symbol added to
                       `xmitter.kicad_sym`. Footprint:
                       `Package_QFP:LQFP-48_7x7mm_P0.5mm` (stock).
- **C100**           : 100 nF 50 V X7R, 0805  (VIN5 decoupling, pin 41)
- **C101**           : 3.3 uF 10 V X7R, 0805 or 1206 (VDD33, pin 42;
                       per datasheet "not less than 3.3 uF")
- **C102**           : 10 uF 10 V X7R, 1210    (VBUS bulk near J_USB_HOST)
- **C103**           : 100 nF 50 V X7R, 0805   (VBUS local decoupling)
- **D100 USBLC6-2SC6** : SOT-23-6, in KiCad stock as
                       `Power_Protection:USBLC6-2SC6`. Protects D+/D-/VBUS.
- **FB1**            : Ferrite bead, 0805, ~600 ohm @ 100 MHz, BLM18PG601 or
                       equivalent, on VBUS rail
- **F1**             : Polyfuse 500 mA hold, 0805 or 1206 (overcurrent
                       on VBUS)
- **J_USB_HOST**     : 4-pin screw terminal, Phoenix MKDS-1,5-4 P5.00 mm
                       (same series as other screw terminals on this board)

Optional:
- **R100**           : 10 K 0805, VDD33 -> SEL pin (robustness; chip has
                       internal pull-up but an external R makes the mode
                       unambiguous)
- **LED_STATUS, LED_ACT** : small LEDs with ~1 K 0805 current-limit
                       resistors from LED0 / LED1 to VDD33 (optional)

## Panel-side cable

Between on-board screw terminal and chassis USB-A female jack:

- 4 conductors, 22-24 AWG stranded, length under ~30 cm
- D+ and D- twisted together for the length of the run
- Shield grounded at the chassis-jack end only
- Lands in screw terminal in order VBUS / D- / D+ / GND, matching the
  USB-A jack's physical pinout (pin 1 = VBUS, pin 2 = D-, pin 3 = D+,
  pin 4 = GND on a standard USB-A receptacle)

Chassis USB-A jack options (in order of hobby-friendliness):
- Adafruit PID 4826 (USB-A panel-mount with pre-attached pigtail) -- easiest
- Amphenol UE27 series bulkhead USB-A with solder-cup terminals
- Generic Amazon/AliExpress "USB-A panel mount with 30 cm pigtail"

## Net plan

New global labels to be added:

- `USB_KBD_D_P`      : D+ between J_USB_HOST, D100, and U100 pin 31
- `USB_KBD_D_N`      : D- between J_USB_HOST, D100, and U100 pin 32
- `USB_KBD_VBUS`     : +5 V to J_USB_HOST pin 1 (after FB1 and F1)
- `USB_KBD_VDD33`    : local 3.3 V from U100 pin 42 (internal LDO out)
- `USB_KBD_UART_TX`  : U100 pin 28 (TXD)  -> Metro D0 (Metro RX)
- `USB_KBD_UART_RX`  : U100 pin 27 (RXD)  <- Metro D1 (Metro TX)
- Reuses existing `+5V` and `GND`

## Metro pin assignments

- Metro D0 (Arduino RX)  <- `USB_KBD_UART_TX`   (CH9350 TXD, pin 28)
- Metro D1 (Arduino TX)  -> `USB_KBD_UART_RX`   (CH9350 RXD, pin 27)

The debug console on the Metro ESP32-S3 goes through its SEPARATE debug
USB-C connector (via the on-board USB-UART bridge), NOT through D0/D1.
So D0/D1 are free for user UART, and the pin matrix in ESP32-S3 can
map any UART peripheral (UART1 or UART2) to those GPIOs.

## UART framing (from datasheet section 4)

CH9350L sends framed packets for keyboard events. Standard HID keyboard
report arrives in state 2/3/4 as:

    0x57 0xAB 0x01 <8 bytes USB HID keyboard report>

In state 0/1 (the default), keyboard events arrive as:

    0x57 0xAB 0x88 <1 byte length> <1 byte labeling>
    <variable key data> <1 byte serial> <1 byte checksum>

Labeling byte bits 5-4 indicate keyboard vs mouse vs multimedia; bits
2-1 indicate HID vs BIOS protocol.

For a bare-keyboard-only firmware, the state-2/3/4 path is simpler
(fixed 11-byte frames). Pull S0 low (pin 4 to GND), leave S1 default
high, to enter state 2 for standard keyboard-only HID.

Baud: 115200 default (BAUD0, BAUD1 both default high). 8N1.

## Complete pin table (verified against WCH datasheet v2.3)

```
Pin   Name     Dir     Connection
---   ----     ---     ----------
 1    LED1     out     optional port-1 activity LED via 1K to VDD33
 2    LED2     out     floating (port 2 unused)
 3    RST      in      GND (no external reset)
 4    S0       in      floating (default high = state 0/1) OR GND for state 2
 5    S1       in      floating (default high)
 6    xOSC     in      floating (internal clock)
 7    DEBUG    out     floating
 8-15 NC       -       floating (MUST be left unconnected)
16    XI       -       floating (reserved)
17    XO       -       floating (reserved)
18    VSS/GND  pwr     GND
19,20 NC       -       floating
21-24 IO1-IO4  i/o     floating (status-sync unused)
25    NC       -       floating
26    TNOW     out     floating (no 485 bus)
27    RXD      in      Metro D1 (Metro TX side)
28    TXD      out     Metro D0 (Metro RX side)
29    HP       i/o     floating (port 2 D+ unused)
30    HM       i/o     floating (port 2 D- unused)
31    DP       i/o     USBLC6-2SC6 -> J_USB_HOST pin 3 (D+)
32    DM       i/o     USBLC6-2SC6 -> J_USB_HOST pin 2 (D-)
33-36 NC       -       floating
37    BAUD1    in      floating (default high)
38    BAUD0    in      floating (default high; both high = 115200 baud)
39,40 NC       -       floating
41    VIN5     pwr     +5V with C100 (100 nF) to GND
42    VDD33    pwr_out C101 (3.3 uF) to GND
43,44 NC       -       floating
45    SEL      in      floating or VDD33 via R100 (10K) pull-up
46,47 NC       -       floating
48    LED0     out     optional status LED via 1K to VDD33
```

## Firmware notes (phase-later)

CH9350L outputs keystrokes as a simple framed byte stream on its UART.
No native USB stack needed on the Metro side -- just a UART driver and
a frame parser.

Simplest config: configure CH9350 for state 2 (pull S0 pin 4 to GND).
Then every keyboard event is an 11-byte frame:
`0x57 0xAB 0x01 <8 HID bytes>`.

The 8 HID bytes are the USB HID boot-protocol keyboard report
(modifier byte + reserved + up to 6 keycode bytes being pressed).
Standard key-code tables (USB HID Usage Tables) apply.

ESP-IDF: use `uart_driver_install` on UART1 (mapped to GPIO44/43 which
are Metro D0/D1), 115200 8N1. Read 11-byte frames, verify SOF 0x57 0xAB,
decode. ~50 lines of C.

## Open-item checklist before fab

- [x] CH9350L symbol imported (added to xmitter.kicad_sym)
- [x] Pin numbers verified against datasheet v2.3 section 5
- [x] LQFP-48 footprint confirmed in KiCad stock
       (Package_QFP:LQFP-48_7x7mm_P0.5mm)
- [ ] Schematic block drawn in eeschema (either in arduino.kicad_sch
       or a new usb_host.kicad_sch sub-sheet)
- [ ] S0 pull-down to GND confirmed if using state 2 (keyboard-only)
- [ ] Panel cutout dimensions matched to chosen USB-A jack
- [ ] Polyfuse hold current chosen (500 mA is a safe default for USB 2.0)
- [ ] Decision: expose LED0/LED1 indicators or leave floating
