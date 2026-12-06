# WHPR hardware-contract bench

Status: **FAIL**

Scope: synthetic sensor controls only

Physical AES/MVS, NeoSD, BackBit and MiSTer: **NOT RUN**.

The synthetic controls validate sensors; they do not execute or qualify WHPR.

Bus and bank contracts begin at frame 500. Native CPU exceptions are retained from observer registration, including the startup interval.
Bank identity uses seven sampled words per window per frame; this is not full-ROM integrity or between-frame coverage.
Native bus-error vector 2 is monitored but has no injected CPU control in this suite; it is **NOT EXERCISED**.

| Profile | Case | Run/control verdict | Raw observation | Evidence |
|---|---|---|---|---|
| aes:unibios40 | baseline | PASS | PASS | aes-unibios40-baseline-01 |
| aes:unibios40 | port_alias | PASS | FAIL | aes-unibios40-port_alias-01 |
| aes:unibios40 | bank_byte | PASS | FAIL | aes-unibios40-bank_byte-01 |
| aes:unibios40 | bank_range | PASS | FAIL | aes-unibios40-bank_range-01 |
| aes:unibios40 | bank_irq | PASS | FAIL | aes-unibios40-bank_irq-01 |
| aes:unibios40 | bank_window | PASS | FAIL | aes-unibios40-bank_window-01 |
| aes:unibios40 | fixed_window | PASS | FAIL | aes-unibios40-fixed_window-01 |
| aes:unibios40 | vram_byte | PASS | FAIL | aes-unibios40-vram_byte-01 |
| aes:unibios40 | watchdog_gap | PASS | FAIL | aes-unibios40-watchdog_gap-01 |
| aes:unibios40 | reset | PASS | FAIL | aes-unibios40-reset-01 |
| aes:unibios40 | cpu_address | PASS | FAIL | aes-unibios40-cpu_address-01 |
| aes:unibios40 | cpu_illegal | PASS | FAIL | aes-unibios40-cpu_illegal-01 |
| aes:unibios40 | cpu_divide | PASS | FAIL | aes-unibios40-cpu_divide-01 |
| aes:unibios40 | cpu_chk | PASS | FAIL | aes-unibios40-cpu_chk-01 |
| aes:unibios40 | cpu_trapv | PASS | FAIL | aes-unibios40-cpu_trapv-01 |
| aes:unibios40 | cpu_privilege | PASS | FAIL | aes-unibios40-cpu_privilege-01 |
| aes:unibios40 | cpu_trace | PASS | REVIEW | aes-unibios40-cpu_trace-01 |
| aes:unibios40 | cpu_line_a | PASS | REVIEW | aes-unibios40-cpu_line_a-01 |
| aes:unibios40 | cpu_line_f | PASS | REVIEW | aes-unibios40-cpu_line_f-01 |
| aes:unibios40 | cpu_illegal_startup | PASS | FAIL | aes-unibios40-cpu_illegal_startup-01 |
| aes:unibios40 | vector_reads | PASS | PASS | aes-unibios40-vector_reads-01 |
| aes:unibios40 | trap15 | PASS | PASS | aes-unibios40-trap15-01 |
| neogeo:euro | baseline | PASS | PASS | neogeo-euro-baseline-01 |
| neogeo:euro | port_alias | PASS | FAIL | neogeo-euro-port_alias-01 |
| neogeo:euro | bank_byte | PASS | FAIL | neogeo-euro-bank_byte-01 |
| neogeo:euro | bank_range | PASS | FAIL | neogeo-euro-bank_range-01 |
| neogeo:euro | bank_irq | PASS | FAIL | neogeo-euro-bank_irq-01 |
| neogeo:euro | bank_window | PASS | FAIL | neogeo-euro-bank_window-01 |
| neogeo:euro | fixed_window | PASS | FAIL | neogeo-euro-fixed_window-01 |
| neogeo:euro | vram_byte | PASS | FAIL | neogeo-euro-vram_byte-01 |
| neogeo:euro | watchdog_gap | FAIL | INCOMPLETE | neogeo-euro-watchdog_gap-01 |
| neogeo:euro | reset | FAIL | INCOMPLETE | neogeo-euro-reset-01 |
| neogeo:euro | cpu_address | PASS | FAIL | neogeo-euro-cpu_address-01 |
| neogeo:euro | cpu_illegal | PASS | FAIL | neogeo-euro-cpu_illegal-01 |
| neogeo:euro | cpu_divide | PASS | FAIL | neogeo-euro-cpu_divide-01 |
| neogeo:euro | cpu_chk | PASS | FAIL | neogeo-euro-cpu_chk-01 |
| neogeo:euro | cpu_trapv | PASS | FAIL | neogeo-euro-cpu_trapv-01 |
| neogeo:euro | cpu_privilege | PASS | FAIL | neogeo-euro-cpu_privilege-01 |
| neogeo:euro | cpu_trace | PASS | REVIEW | neogeo-euro-cpu_trace-01 |
| neogeo:euro | cpu_line_a | PASS | REVIEW | neogeo-euro-cpu_line_a-01 |
| neogeo:euro | cpu_line_f | PASS | REVIEW | neogeo-euro-cpu_line_f-01 |
| neogeo:euro | cpu_illegal_startup | PASS | FAIL | neogeo-euro-cpu_illegal_startup-01 |
| neogeo:euro | vector_reads | PASS | PASS | neogeo-euro-vector_reads-01 |
| neogeo:euro | trap15 | PASS | PASS | neogeo-euro-trap15-01 |

## Evidence and limits

Each run preserves raw JSONL observations, the MAME log, CPU context, coverage and source hashes.
PASS requires complete tracing, measured activity and the scenario's own assertions.
INCOMPLETE and NOT_OBSERVED never count as a successful qualification.
REVIEW means an indicator needs examination; it is not proof of a physical fault.
No automatic retry hides an intermittent failure. Every repetition remains in this report.
