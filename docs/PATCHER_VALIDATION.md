# Stock-ROM patcher validation history

For the current patcher, compatible bundle hashes and stock-ROM checks with `WHPR_IPS.ips`, see [release restoration](RELEASE_RESTORATION.md). Download the [complete IPS kit](../patches/WHPR_IPS.zip). See the [installation guide](../patches/README.md).

## Initial stock-ROM patcher tests

The release GUI and CLI now accept WHP.zip exclusively and write whpdm.zip, neogeo.xml and WHPR.neo to OUT beside the script. Two internal patch stages are used. The final-stage 29-byte P1 update and existing eight-byte P2 MODE SELECT correction preserve the previously delivered final ROM exactly.

A comparison of every verified prior stage output with the final set passed; all 24 ROMs and the NEO file are byte-identical. The NEO manufacturer field starts at offset 77, which is required to reproduce the delivered header. Eleven tests passed on Linux using an explicitly labeled fixture; the original stock archive was listed in the owner's library but raw access was denied, so no fresh stock-ROM end-to-end test was performed at that stage. Permission denial was simulated, not tested under Windows UAC. GUI and CLI share the same patch function. The full pack includes game-derived IPS data and is delivered privately, not added to this public repository.

## Follow-up stock-ROM verification

The exact owner-supplied stock WHP.zip (SHA-256 `31bb8485e4827cfb2f8cef37408fb2ddfa81e3241d30358020affa3be0d419d2`) has now been tested from a different working directory. All 24 intermediate and 24 final components passed verification, all final ROM members and XML match the release byte for byte, the generated NEO SHA-256 is `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`, and MAME 0.276 reports the software set is good. Native Windows UAC remains untested.
