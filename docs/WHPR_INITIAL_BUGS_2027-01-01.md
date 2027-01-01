# Original MiSTer field issues — R18 status, 1 January 2027

This is a status of the 15 issues reported on December 30, retaining their
original numbering. The reported setup was MiSTer, Japanese AES, Standard,
solo Death Match. Most directed observations below were made in MAME 0.276,
not on that hardware. The current published game payload is the December 28 palette guard plus
the isolated R17 victory dialogue margin and R18 bounded CPU recovery corrections, with C32 SHA-256
`d9b06588724d0aed6d3e413506c8f61c11972648f4f6cf311eab4d42df6c317b`. The R16 timing experiments are not included.
[R17 evidence](MISTER_FIELD_R17_2027-01-01.md) · [R18 evidence](MISTER_FIELD_R18_2027-01-01.md).

| ID | Original field issue | Best observed result / current disposition |
|---|---|---|
| 1 | Red R title visual difference | Compared colors: same three RGB values, different dark-red proportions. No reference proving wrong artwork; no change. Open. |
| 2 | Torn right edge of victory dialogue | Private R3 margin fix: fourteen changed DM comparison captures confined to the right margin (x304–319, y152–215); Normal control also restricted to margin. R17 independent correction accepted: 1,100 paired Normal/DM captures, 27 changed only in right margin; four exact combat traces. Included in current payload. |
| 3 | Metal Mesh scrolling only on jumps | Private R3 refreshed native layer on static-camera frames; three windows changed from 0/419, 104/379, 0/298 to 419/419, 379/379, 298/298 updates. Stage 1C strict IRQ comparison failed in one combined replay. Not shipped. |
| 4 | Metal Mesh seam | Private R3 sampled sky mismatch fell from about 43% to 2%; all 320 positions covered. Exact physical seam not qualified. Partial. |
| 5 | CPU stays down until countdown | R18 isolated bounded recovery: two recoveries then third-fall loss and next match in directed AES/MVS scenarios; human controls unchanged. Included in current kit. Natural probability/campaign and physical acceptance not qualified. |
| 6 | Native Japanese status over Saw DM life bar | Private R1 guard: 2,180 conflicting writes to zero; 2,500/2,500 HUD-complete combat frames, four focused pan profiles pass. R17 isolated replay rejects it: MVS skipped raster samples 163→187, AES missed frames 7→8. Not released. Earlier current kit already fixes the Oil life-bar status text. |
| 7 | Saw background jump while using Kidd Shark or moving left | Private Y1 saw MVS special case: 25/1,198 missed updates vs S1 41/1,198; no doubles, 5 px floor peak. R16 variants fail the 2-miss strict target; no new program code published. |
| 8 | Versus and next match transition | Directed 16→16→19 route: three fights, two transitions, zero observed exceptions/resets; exact reported flash not confirmed. Open. |
| 9 | Wall Spike floor | Directed stage 19 pans 3–5 px; trap-specific and first-hand report still require exact reproduction. Open. |
| 10 | Dragon wrong voice on electric hit | Private R3 narrow repeated-C0 suppression eliminated three malformed Dragon dispatches (and four Jack dispatches); same A3/AA counts and reaction durations. Listening/hardware test pending; not shipped. |
| 11 | Laser flicker or slowdown with Kidd Shark | Directed MVS neutral special replays 0/1,198 missed, guarded AES/MVS 1/1,198, five beam dispatches coincide with state 104 per profile. Exact hardware flicker remains open. |
| 12 | Oil flicker or slowdown with Shark | R3 MVS neutral Shark Upper 8/1,198 missed; aerial special zero. Still open. |
| 13 | Ring with/without mines floor | Private R2 stage 17 JP AES Standard 12→7 px, remaining three pan profiles ≤8 px; R3 stage 1B four pans ≤5 px. Particular field sequences and strict phase/campaign checks pending. Not shipped. |
| 14 | Mines high-jump blue stripe/flicker | Prior published palette guard removes confirmed AES background palette collision (46/46 Geolith palette cases and 8/8 targeted MAME cases). Private R3 Jungle Kidd jump 9→4 px; twelve directed phase cases pass; exact blue stripe not reproduced. Partial, no new R16 code. |
| 15 | Zeus dash alignment/interlace-like artifact | R3 paired 1,099 frames: character positions/states/camera identical, floor ≤3 px; no proof of original field artifact or fix. Open. |

Except for the independently qualified R17 quote and R18 CPU recovery corrections, private focused candidate results do not
establish strict release PASS. R3 had one peak-latency regression; R15
strict four-case gate was 0/4. R16 tested five new candidates, none passing
the first case against the historical cadence target and reference gameplay.
The new SCB3 address restore audit, VBlank one-read/boundary audit and
per-frame sprite PC/region reconciliation are included in main; accepted
data-level and diagnostic tooling is kept separate from program changes.
Physical MiSTer and NeoSD acceptance remains open.

The current published kit already includes earlier independently qualified
palette animation, warm-reset sound, MVS save suppression/AES save retention,
Zeus navigation, and prior released transition/ending protections; these
do not establish the closure of the December 30 list.

Evidence: [initial report](MISTER_FIELD_REPORT_2026-12-30.md),
[R2](MISTER_FIELD_FOLLOWUP_2026-12-30.md),
[R3](MISTER_FIELD_R3_2026-12-30.md),
[R15](MISTER_FIELD_R15_2027-01-01.md),
[R16](MISTER_FIELD_R16_2027-01-01.md),
[palette guard](GEOLITH_DM_PALETTE_2026-12-28.md). Historical private
checkpoint ZIPs contain numeric records and source-only experiment
reproduction instructions; no game ROM is included in this repository refresh.
