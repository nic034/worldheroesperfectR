# MiSTer field follow-up R3 — December 30, 2026

**Development checkpoint; release gate closed.** Base main
`87fe3c031daaf4ef8c251becf054a0ba283ff340`. R3 uses the owner's existing
C32 image and MAME 0.276. No original game data or media is included in this
checkpoint. Scope: the 15 report items, 14 left after the first saw HUD fix.
The field report is JP AES Standard on MiSTer, solo versus CPU. Many of the
following deterministic replay tests use two players, not that exact run.

## Individual status

| ID | Issue | Verified R3 result / work still required |
|---|---|---|
| 1 | Red R title | No palette modification; hue values are shared but visible proportions differ. Need approved expected reference before changing. |
| 2 | Text panel right margin | Positive reproduction. Fix chooses an existing opaque black interior tile in the two trailing columns, for eight rows in each combat bank. 91 paired transition captures, 14 changed only inside x304..319/y152..215; margin black. Normal quote control: 2 pairs, 1 changed only in margin. |
| 3 | Metal Mesh scrolling | Positive reproduction, fix requests the existing native layer upload even when camera is static. Position updates 419/419, 379/379, 298/298 after vs 0/419, 104/379, 0/298 before. Vertical motion unchanged. Raster peak needs review, see below. |
| 4 | Metal Mesh seam | Hardware column coverage 320 unique positions on all 1,099 frames before and after. Scroll-phase mismatch after expected translation falls from about 43% to 2% in sampled sky windows. Exact reported seam on physical MiSTer not qualified. |
| 5 | CPU stays down | R2 isolated fixed P1 helper restores bounded recovery. Directed AES/MVS CPU recovery twice then loses on third fall; human controls unchanged. Natural probability and full campaign remain open. |
| 6 | Saw Japanese HUD over bar | R1/R2 focused candidate correction retained; new pans no invalid VRAM resumes. |
| 7 | Saw special/left pan | Pans pass 8px threshold; 71/1,198 missed updates with MVS Shark Upper remains (before and after); aerial kick 0. Rejected pacing experiment 56 misses but max IRQ delay increased 20 cycles. |
| 8 | Versus transition after dialogue | Solo directed 16->16->19 route: 3 fights, 2 wins, 2 transitions, 0 exceptions, 0 resets. Accelerated final fall is a fixture. White flash itself not reproduced/qualified as a bug; actual full transition and hardware needed. |
| 9 | Wall spikes | 19 pan max 3–5px on four profiles; stage 17 max 6–8px. Reported trap-specific floor issue remains to reproduce exactly. |
| 10 | Dragon voice during laser reaction | Positive queue corruption reproduction. Suppression limited to repeated C0 while another sound command is pending. Correct A3/AA counts and reaction durations retained in paired tests. Real listening and hardware check remain. |
| 11 | Laser + Shark flicker/cadence | MVS neutral two-player Shark Upper and Aerial Shark Kick each 0/1,198 missed. Guarded JP AES and EUR MVS replay each 1/1,198 missed; 5 A3 beam dispatches coincide with state 104 (Shark Upper) per run, all have one game update. All 10 A3 and 10 AA dispatches have a YM key-on in each profile. Exact flicker on physical hardware remains open. |
| 12 | Oil + Shark | MVS neutral Shark Upper 8/1,198 missed, aerial 0. Unresolved. |
| 13 | Ring with/without mines | Stage 17 peak repaired 12->7px on AES Standard in R2; other stage 17 profiles max <=8px; 1B max 5px in all four pans. Exact field ring alignments require verification. |
| 14 | Jungle high jump | Three directed phase starts, four profiles each, <=8px and unchanged maximum ACK-to-floor-write cycles. Kidd jump replay 9->4px, 1,099 frames, no change to character states or positions. Top 24 rows pixel-identical before/after, blue stripe not reproduced. |
| 15 | Zeus dash alignment | 1,099 frames: same P1/P2 coordinates, state, camera, <=3px floor error and unchanged IRQ peak. One changed screenshot row in the floor only; no proof of interlace-like defect resolution. |

## C32 verification and code changes

Header, all non-program regions, partition sizes and exact image hashes are
checked by the local code-only reproducer. R2 CPU candidate SHA256
`c92edea718b8a98e2342d92e6f921b4dfa539925972a7d54e948af0f20689566`.

R3 quote only `8241292939ce8fdb2f961ebd3d62b25a5102a681e6a8a1449f8a8f903b02484c`.
R3 quote/mesh/Jungle (without audio hook)
`3c87c7b014d3e5079b08627a43ce0d2a085984b6354dca9358f5adeebe498e71`.
R3 including restricted electric cue guard
`22ab2366974ca4577b0764af697a409c05d57e59413327c276288a70d82f73dc`.
The corresponding MAME software list verification returned one good set.
This is not a full source/IPS or official patcher rebuild; cross-assembler
and complete original asset input availability still constrain integration.

The quote edit changes 96 bytes in six combat banks. The native mesh flags
are refreshed via existing dirty bit 1, preserving the existing writer.
The Jungle change guards two existing range endpoints and allows BC98 and C08C
only, without broadening the unsafe BCF0 case. Source helper allocation is
in the fixed P1 reserved tail. R3 audio path deduplicates C0 at the script
entry only in laser bank 7. It does not replace audio samples.

## Independent tests

* 265 build unit scenarios: 263 pass, 2 skips.
* 10 field-observer, 11 cadence-phase and 2 combat-result unit scenarios: all pass. Strict matrix now treats
  missing max timing, changed reload or higher peak ACK-to-floor-write
  latency as incomplete/regression; no silent pass for one clean sample.
* Matrix before/after each 1,021 active combat frames. All eight arenas,
  JP AES and EUR MVS, Standard & Turbo. Floor, invalid VRAM resume,
  palette protection, reset, table boundaries, and measured interrupt
  peak. 32 combined-candidate scenarios: 31 pass, 1 regression due to
  stage 1C EUR MVS Standard peak 488->586 cycles, no floor error.
  Stage 1C max floor displacement 0 across four profiles. The first post-fix peak at 2F9BB4 is in the existing unmodified no-fast-forward routine. At phase start 2280 the peak reverses (586 at 2F9BB0 before, 488 at FA14 after); this supports a shift in the observed IRQ PC distribution. Phase start 2360 gives 646->634 cycles. Across these three starts the measured envelope improves from 646 to 634 cycles; the individual 2300 comparison still fails the strict gate. Full R3 exact candidate repeats all 32 with 31 PASS and 1 REGRESSION in the strict per-replay comparison, all floor maxima <=8px. See evidence/matrix-exact.json.
* Jungle 12 phase scenarios: 12 pass (2 alternate phase sets use the
  isolated byte-exact classifier; default phase uses R3 final).
* Kidd jump and Zeus dash screen comparisons: 1,099 pairs each; one
  pair changed in each, confined to y192..195 and y184 respectively.
* Laser positive reaction: Dragon 3 malformed dispatches -> 0;
  Jack 4 -> 0; invalid prefix sequence 6/8 -> 0. A3/AA preserved
  exactly, reaction frame counts unchanged. Dragon Standard AES/MVS and
  Turbo AES also pass; no standalone C0 or dangling prefix.
* Extended 1,198-frame MVS neutral special matrix: 6 matched cases;
  misses unchanged 71/8/0 for Shark Upper in 16/19/1A; all 0 for Aerial.
  0 double updates; no missing video IRQs. A phase trace on saw shows
  48/71 misses at VBlank wait, median partial IRQ cost 14,918 vs 9,100
  cycles for missed vs updated frames. Not total interrupt CPU occupancy.

## Release gate

No merge, push, official IPS refresh or final C32 release. Saw/Oil
slowdowns, strict stage 1C timing comparison, exact field visual and transition reproductions,
solo CPU campaign and full source/other format build are still required.
MAME results do not prove physical MiSTer or NeoSD correctness. Keep the
last published release untouched.
