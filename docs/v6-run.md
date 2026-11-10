# v6 execution path

The v6 experiment is an ns-3.46.1 simulation and is kept separate from the Docker
measurements. The copied matrices in `configs/` are the run-plan authority.

First inspect the feasibility gate without executing simulations:

```powershell
$env:PYTHONPATH = "src"
python .\scripts\run_ns3_v6.py --plan --g6
```

The gate contains 18 runs: three repetitions, three aggregate peak rates, and two
TCP variants, all at `T = minimum RTO`. It is the first executable v6 collection.

After the gate passes and ns-3.46.1 is available in WSL, run it with:

```powershell
.\ns3-v6.ps1 -Ns3Root /home/<user>/ns-3.46.1 -G6
```

The runner writes a separate batch under `data/ns3/v6-*`, resumes accepted runs,
records matrix hashes, and writes one raw TCP trace-event log per run. The event log
currently records ns-3 RTO trace updates and congestion-state transitions. Those are
not silently relabeled as direct RTO expirations; the analysis must continue to report
the distinction.

The full v6 matrix is intentionally blocked until the aperiodic scheduler is added to
the simulator. This prevents the 1,660-run collection from silently treating the
aperiodic twin as periodic traffic.
