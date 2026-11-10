"""Synthetic runtime checks for every final-results visualization cell."""
from pathlib import Path
import json
import math
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "v2_5" / "LDDoS_final_results_visualization.ipynb"
nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
for index, cell in enumerate(nb["cells"]):
    if cell["cell_type"] == "code":
        compile("".join(cell["source"]), f"cell-{index}", "exec")


with tempfile.TemporaryDirectory(dir=ROOT) as temp:
    root = Path(temp)
    stats_dir = root / "stats"
    stats_dir.mkdir()
    models = ["persistence", "ridge", "tcn", "tcn_bilstm", "tcn_bilstm_attention"]
    neural = ["tcn", "tcn_bilstm", "tcn_bilstm_attention"]
    conditions = [f"c{i}" for i in range(8)]

    summaries = []
    condition_rows = []
    for j, model in enumerate(models):
        value = 2.0 + 0.3 * j
        summaries.append({
            "model": model, "period": "TREATMENT", "n_runs": 80, "n_conditions": 8,
            "n_seeds": 5 if model in neural else 1,
            "MAE": value, "MAE_lo": value - .2, "MAE_hi": value + .2, "MAE_seed_sd": .05,
            "RMSE": value + 1, "RMSE_lo": value + .75, "RMSE_hi": value + 1.25,
            "RMSE_seed_sd": .07,
        })
        for k, cond in enumerate(conditions):
            condition_rows.append({
                "cond": cond, "model": model, "period": "TREATMENT",
                "MAE": value + .02 * k, "RMSE": value + 1 + .03 * k,
            })
    summary = pd.DataFrame(summaries)
    condition_frame = pd.DataFrame(condition_rows)

    protocols = {}
    names = ["Main held-out conditions", "Phase I → Phase II", "Phases I+II → Phase III", "No throughput history"]
    patterns = np.repeat(np.array(["none", "constant", "periodic", "aperiodic"]), 80)
    runs = np.repeat(np.array(["r-none", "r-constant", "r-periodic", "r-aperiodic"]), 80)
    treatment = np.tile(np.r_[np.zeros(20), np.ones(60)], 4)
    y = 35 + 12 * np.sin(np.arange(320) / 9)

    for pidx, name in enumerate(names):
        result = root / f"result-{pidx}"
        prepared = root / f"prep-{pidx}"
        result.mkdir(); prepared.mkdir()
        local_conditions = condition_frame.copy()
        if name == "No throughput history":
            local_conditions.loc[local_conditions.model.eq("tcn_bilstm"), "MAE"] += .5
        local_conditions.to_csv(result / "condition_errors.csv", index=False)
        for seed in range(5):
            for model in neural:
                pred = y + (seed - 2) * .08 + np.sin(np.arange(len(y)) / 13) * .3
                np.savez_compressed(result / f"predictions_{model}_s{seed}.npz", prediction=pred)
                pd.DataFrame({
                    "epoch": np.arange(1, 6), "train": np.linspace(.5, .2, 5),
                    "val": np.linspace(.55, .25, 5), "lr": [1e-3] * 5,
                }).to_csv(result / f"history_{model}_s{seed}.csv", index=False)
        np.savez_compressed(
            prepared / "dataset.npz", yraw_test=y, run_test=runs, pat_test=patterns,
            treatment_test=treatment,
        )
        protocols[name] = {
            "summary": summary.copy(), "conditions": local_conditions,
            "result": result, "prepared": prepared, "seeds": list(range(5)),
            "meta": {"stride": 10, "sample_dt_s": .05},
        }

    ablation = pd.DataFrame([{
        "delta_without_minus_full": .5, "delta_ci_lo": .3, "delta_ci_hi": .7
    }])
    ablation.to_csv(stats_dir / "throughput_history_ablation.csv", index=False)
    subgroup_rows = []
    levels = {
        "traffic_pattern": ["none", "constant", "periodic", "aperiodic"],
        "tcp_variant": ["TcpNewReno", "TcpCubic"],
        "min_rto_ms": [200, 500, 1000], "stage": [1, 2, 3],
    }
    for subgroup, values in levels.items():
        for i, value in enumerate(values):
            subgroup_rows.append({
                "protocol": "main", "period": "TREATMENT", "metric": "MAE",
                "subgroup": subgroup, "level": value, "model": "tcn_bilstm",
                "n_conditions": 3, "mean": 2.0 + .2 * i, "ci_lo": 1.8 + .2 * i,
                "ci_hi": 2.2 + .2 * i,
            })
    pd.DataFrame(subgroup_rows).to_csv(stats_dir / "subgroup_summary.csv", index=False)

    namespace = {
        "Path": Path, "json": json, "math": math, "np": np, "pd": pd,
        "mpl": mpl, "plt": plt, "Line2D": None, "protocols": protocols,
        "STATS": stats_dir, "PRIMARY_MODEL": "tcn_bilstm", "PERIOD": "TREATMENT",
        "FIG_FORMATS": ("pdf", "png"), "DPI": 100, "MAX_SCATTER_POINTS": 25000,
        "RANDOM_SEED": 20261020,
        "DISPLAY_NAMES": {
            "persistence": "Persistence", "ridge": "Ridge", "tcn": "TCN",
            "tcn_bilstm": "TCN–BiLSTM", "tcn_bilstm_attention": "TCN–BiLSTM–Attention",
        },
        "PATTERN_NAMES": {"none": "Benign", "constant": "Constant", "periodic": "Periodic", "aperiodic": "Aperiodic"},
        "PALETTE": {
            "persistence": "#999999", "ridge": "#555555", "tcn": "#e69f00",
            "tcn_bilstm": "#1f4e79", "tcn_bilstm_attention": "#b33b3b",
        },
        "display": lambda *_: None,
    }
    for index in [5, 7, 9, 11, 13, 15, 17]:
        exec("".join(nb["cells"][index]["source"]), namespace)
    assert len(namespace["figures"]) == 7
    assert len(namespace["selected_traces"]) == 4
    for fig in namespace["figures"].values():
        fig.canvas.draw()
        plt.close(fig)

print("PASS: all five principal and two supplementary visualization figures rendered")
