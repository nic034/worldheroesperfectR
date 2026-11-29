# Stock-ROM patcher update

The release GUI and CLI now accept WHP.zip exclusively and write whpdm.zip, neogeo.xml and WHPR.neo to OUT beside the script. Two internal patch stages are used. The final-stage 29-byte P1 update and existing eight-byte P2 MODE SELECT correction preserve the previously delivered final ROM exactly.

A comparison of every verified prior stage output with the final set passed; all 24 ROMs and the NEO file are byte-identical. The NEO manufacturer field starts at offset 77, which is required to reproduce the delivered header. Eleven tests passed on Linux using an explicitly labeled fixture; the original stock archive was listed in the owner's library but raw access was denied, so no fresh stock-ROM end-to-end test was performed. Permission denial was simulated, not tested under Windows UAC. GUI and CLI share the same patch function. The full pack includes game-derived IPS data and is delivered privately, not added to this public repository.
