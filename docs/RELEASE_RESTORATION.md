# Release restoration

The previous distributed P1 omitted seven source-level fixes (five were reverted by the second IPS stage; two were absent from the first). Reintegrating the guarded source bytes changes 31 bytes of P1; all other 23 ROMs, including the corrected P2 selector, are unchanged. The current patcher automatically applies WHPR_Update.ips to the exact older bundle and accepts a corrected bundle without applying it twice.

Corrected P1 CRC32 1c179c73, SHA-1 0c60aa6a477567903a8ee5aaac3483377d5791f5; NEO SHA-256 b13404f33d57010e0d5f7d99f53cfa37c36cc6ca87c6451ba76bd007968162d9. The two routes were reconstructed from the genuine stock WHP archive and compared byte for byte. MAME 0.276 software audit passed. Timer comparison: six values (0,30,70,99,100,255) before and after; valid settings unchanged; out-of-range values clamp to 99. All 11 selector trials passed including both players and lost-edge fixtures. New exhaustive anti-loop behaviour, full source rebuild, Windows UAC, final Geolith confirmation and physical hardware remain pending. See [README](../README.md) for the seven changes and ROM maps. The earlier reports record earlier binary revisions and must not be represented as fresh tests.

Distribution note: the full IPS ZIP was removed from main at the owner's request. Obtain it separately. The patcher, XML and small corrective IPS remain available.
