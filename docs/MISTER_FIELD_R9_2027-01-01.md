# R9 — stage isolation and strict gates
Development only, not a release. Exact main: 87fe3c031daaf4ef8c251becf054a0ba283ff340.
MAME 0.276; source-only checkpoint, no game binaries distributed. R3 input
SHA256 22ab2366974ca4577b0764af697a409c05d57e59413327c276288a70d82f73dc.
Same locally authorized inputs and replay settings as R8. All experiments
preserve the NEO header and non-program regions byte for byte.

## Four outstanding issues
1. Ring 17 AES: peak 10px before, M4 12px; frames above 8px 2 -> 5.
   IRQ peak unchanged 646 cycles; unmeasured samples 512 -> 513.
   Isolating M2's high-return fix did not work. Reject M4.
2. Oil 19 AES: L2/L3 pan peak 5px versus R3 3px. N1/N2 target
   observed saved-D0 and fresh-address contexts, but both retain 5px.
   S1 restores the original stage 19/1B installer and saw keeps L2.
   Four directed pans pass strict comparison against R3 (not against
   fastest experimental candidate): AES turbo 16, MVS standard 16,
   AES standard 19, MVS turbo 19. Oil AES 3px, oil MVS 5px.
   IRQ peaks: saw AES 1042->762, MVS 1036->762; oil AES 1042->1042,
   MVS 790->790. No new measured floor or VRAM resume error.
3. Cadence remains insufficient. Neutral Kidd-upper, 1198 counted frames:
   R3 8/7/71/8; L2 3/6/41/7; S1 3/7/41/8; strict target 0/3/2/2,
   in AES saw/oil, MVS saw/oil order. S1 loses one frame vs L2 on both
   oil runs; saw gains retained. The strict gate is 0/4, also MVS saw
   has more unmeasured groups than its geometry reference.
4. MVS saw gameplay trace: L3 failed equivalence with L2 in R8.
   S1 matches L2 state/attack/damage sequences on all four replays.
   This qualifies the sampled sequence only, not all gameplay.

## Bench
The optional --raster-context switch now makes the independent R8 VRAMMOD
context analysis mandatory in combat replays when selected; requires --raster.
All 4 S1 combat runs pass the context audit; all 66 ROM-free unit tests pass.
The 4 directed pans pass their reference check but the aggregate gate rejects
S1. No physical NeoSD/MiSTer/Geolith testing in R9. No merge, IPS update or
definitive C32. Further work must preserve geometry, coverage, replay
equivalence, and reach the independent cadence target on all cases.
