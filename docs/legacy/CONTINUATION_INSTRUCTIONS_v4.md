# Continuation instructions

Read `PROJECT_MEMORY.md` first. Work only inside this rebuild folder; preserve `sources/` and leave `C:\Darshan\SRIP\lddos_docker` untouched.

Rollback checkpoint: `checkpoints/v4-rto-pilot-quick-gate-20261018/`. Preserve it unchanged while
running the separate RTO-calibration experiments.

The current code is protocol v4. The next action is a fresh quick gate, not reuse of the old v3 batch. The v4 positive-control smoke already proved one CA_LOSS entry, RTO=2,000,000 us, and a 1.5-second zero-goodput interval. From PowerShell:

```powershell
cd "C:\Users\Darsh\.codex\.chatgpt-projects\g-p-6ad22a8db6688191a07f499ebc0f2687\lddos_rebuild"
.\ns3-pilot.ps1 -Plan -WslPython /home/darshan/lddos-ns3-venv/bin/python
.\ns3-pilot.ps1 -Quick -NewBatch -Ns3Root /home/darshan/ns-3.46.1 -WslPython /home/darshan/lddos-ns3-venv/bin/python
```

If the quick gate is accepted, inspect its `state.json`, then audit that batch. Do not call it scientifically final merely because arithmetic passes: check TCP-versus-UDP queue drops, retransmission patterns, CA_LOSS entries, attack delivery, and whether benign baselines are duplicated across treatments. Only after a clean quick gate:

```powershell
.\ns3-pilot.ps1 -WslPython /home/darshan/lddos-ns3-venv/bin/python
```

The v3 8 CSVs are historical diagnostics. They explain the earlier failure (effective 1,300-packet buffering, 536-byte MSS, missing interval UDP accounting, no timeout engagement), but are not for model training. Do not proceed to 40 runs until the v4 8-run gate is accepted and its accounting is audited.
