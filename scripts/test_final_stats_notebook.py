"""Static and synthetic regression checks for the final statistics notebook."""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "v2_5" / "LDDoS_final_statistical_analysis.ipynb"
nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))

for index, cell in enumerate(nb["cells"]):
    if cell["cell_type"] == "code":
        compile("".join(cell["source"]), f"cell-{index}", "exec")

namespace = {
    "np": np,
    "pd": pd,
    "stats": stats,
    "N_BOOT": 2000,
    "N_PERM": 5000,
    "RNG_SEED": 20261020,
    "ANALYSIS_STATUS": "exploratory",
    "ALPHA": 0.05,
    "PRIMARY_MODEL": "tcn_bilstm",
    "PRIMARY_PERIOD": "TREATMENT",
    "PRIMARY_METRIC": "MAE",
}
exec("".join(nb["cells"][6]["source"]), namespace)
exec("".join(nb["cells"][9]["source"]).split("ablation_test,")[0], namespace)

adjusted = namespace["holm_adjust"]([0.01, 0.04, 0.03]) if "holm_adjust" in namespace else None
if adjusted is None:
    # holm_adjust is in the audit-helper cell; load it without executing protocol I/O.
    helper_source = "".join(nb["cells"][3]["source"])
    start = helper_source.index("def holm_adjust")
    end = helper_source.index("\n\ndef verify_inventory")
    exec(helper_source[start:end], namespace)
    adjusted = namespace["holm_adjust"]([0.01, 0.04, 0.03])
np.testing.assert_allclose(adjusted, [0.03, 0.06, 0.06])

rows = []
for i in range(24):
    rows += [
        {"cond": f"c{i:02d}", "model": "tcn_bilstm", "period": "TREATMENT", "MAE": 2.0 + i / 100, "RMSE": 3.0},
        {"cond": f"c{i:02d}", "model": "ridge", "period": "TREATMENT", "MAE": 3.0 + i / 100, "RMSE": 4.0},
    ]
frame = pd.DataFrame(rows)
result = namespace["paired_comparison"](frame, "mock", "tcn_bilstm", "ridge")
assert result["n_conditions"] == 24
assert abs(result["delta_candidate_minus_reference"] + 1.0) < 1e-12
assert result["delta_ci_hi"] < 0
assert result["p_signflip"] < 0.01

full = frame.loc[frame.model.eq("tcn_bilstm")].copy()
ablated = full.copy()
ablated["MAE"] += 0.5
ablation, pairs = namespace["cross_frame_ablation"](full, ablated)
assert len(pairs) == 24
assert abs(float(ablation.loc[0, "delta_without_minus_full"]) - 0.5) < 1e-12
assert bool(ablation.loc[0, "ci_excludes_zero"]) if "ci_excludes_zero" in ablation else True

print("PASS: notebook JSON, code syntax, Holm correction, paired inference, and ablation logic")
