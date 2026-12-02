# Live III surface reference

Verified by eye on the device unless marked.

**Handshake and start-up** (Public port). Order matters; see [docs/lessons.md](../docs/lessons.md) section 4.
1. Heartbeat `F0 47 00 58 52 00 04 c1 c2 c3 c4 F7` (controller id 0x58; four challenge bytes), every 1 s until
   accepted, then every 3 s.
2. Reply `F0 47 7F 58 53 00 05 c1 c2 c3 c4 S F7`. S = 2 host just accepted, 1 still ours, 0 still bound to the
   previous host (reply echoes the previous host's challenge; about 9 s after MPC stops).
3. Only after S = 2 (or 1): replay the 15 SysEx messages of `probe/live3_init.txt` (725 bytes), 3 ms apart. Send again
   after a later S = 2, then resend all lights.
Sent while S = 0, the lights work but the Q-Links send absolute positions instead of steps.

**Pad and step lights:** `F0 47 7F 58 65 00 04 idx r g b F7`
- Pad N (1-16) is indices 4(N-1)..4(N-1)+3, in the order bottom-left, bottom-right, top-left, top-right.
- Step keys are 0x40-0x4F, left to right (0x40/44/48/4C are the beat positions).

**Button lights:** CC on the Private port. 1 dim, 3 bright; mode buttons 4 (others) and 5 (current).
- Transport lights use their own CC numbers: PLAY 0x56, STOP 0x55, REC 0x65, OVERDUB 0x54 (found from a stock capture, `probe/transport_capture.log`). Unit tested, not yet confirmed lit in an app.
- Light CC for a button when it differs from its note (stock capture): PLAY 0x56, STOP 0x55, REC 0x65, OVERDUB 0x54,
  notes 68-72 -> 96-100, 108 -> 110, 109 -> 111; MENU 123, SHIFT 49, +/- 54/55, CC 53 = tempo blink. Value 0 off.
- Pace pad SysEx at about 0.6 ms a message: unpaced bursts are dropped.
- MAIN: no known light.

**Inputs** (Public port with MPC stopped; MPC itself reads them on Private):
- Pads: channel 10 notes (bank A map 37 36 42 82 40 38 46 44 48 47 45 43 49 55 51 53, pad 1 bottom left) with poly
  aftertouch. Buttons and step keys: channel 1 notes (SEQ 1-16 = 92-107; Q-Link touch 84-87).
- Q-Links: CC 16-19. **Relative** after the handshake (1..3 clockwise, 0x7D..0x7F anticlockwise, no end stops);
  absolute 0..127 if the start-up was sent before the panel accepted the host.
- Wheel: CC 100, always relative.
- Drop Q-Link turns until the start-up has gone out after acceptance.

More: [how-it-works](../docs/how-it-works.md), [lessons](../docs/lessons.md).
