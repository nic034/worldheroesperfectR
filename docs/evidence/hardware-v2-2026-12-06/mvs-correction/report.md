# WHPR hardware-contract bench

Status: **PASS**

Scope: synthetic sensor controls only

Physical AES/MVS, NeoSD, BackBit and MiSTer: **NOT RUN**.

The synthetic controls validate sensors; they do not execute or qualify WHPR.

Bus and bank contracts begin at frame 500. Native CPU exceptions are retained from observer registration, including the startup interval.
Bank identity uses seven sampled words per window per frame; this is not full-ROM integrity or between-frame coverage.
Native bus-error vector 2 is monitored but has no injected CPU control in this suite; it is **NOT EXERCISED**.

| Profile | Case | Run/control verdict | Raw observation | Evidence |
|---|---|---|---|---|
| neogeo:euro | baseline | PASS | PASS | neogeo-euro-baseline-01 |
| neogeo:euro | watchdog_gap | PASS | INCOMPLETE | neogeo-euro-watchdog_gap-01 |
| neogeo:euro | reset | PASS | INCOMPLETE | neogeo-euro-reset-01 |

## Evidence and limits

Each run preserves raw JSONL observations, the MAME log, CPU context, coverage and source hashes.
PASS requires complete tracing, measured activity and the scenario's own assertions.
INCOMPLETE and NOT_OBSERVED never count as a successful qualification.
REVIEW means an indicator needs examination; it is not proof of a physical fault.
No automatic retry hides an intermittent failure. Every repetition remains in this report.
