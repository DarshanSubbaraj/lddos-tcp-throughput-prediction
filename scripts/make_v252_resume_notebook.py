from pathlib import Path
import json

root = Path(__file__).resolve().parents[1]
folder = root / "notebooks" / "v2_5"
base = json.loads((folder / "LDDoS_pipeline_v2_5_1_real.ipynb").read_text(encoding="utf-8"))

def lines(text):
    return text.splitlines(True)

# Keep notebook writefile cells identical to the tested standalone sources.
files = {"preprocess.py": 3, "models.py": 4, "train.py": 5, "test_pipeline.py": 6}
for filename, index in files.items():
    body = (folder / filename).read_text(encoding="utf-8")
    base["cells"][index]["source"] = lines(f"%%writefile {filename}\n{body}")

setup = '''from google.colab import drive
drive.mount("/content/gdrive")
from pathlib import Path
import os, sys, json, subprocess, shlex, shutil
from datetime import datetime, timezone
ROOT = Path("/content/gdrive/MyDrive/LLDoS")
DATA = ROOT / "real_data"
STAGE_FILES = [DATA / f"ns3_stage{s}.csv" for s in (1, 2, 3)]
MANIFEST = DATA / "v6_run_matrix_DRAFT.csv"

# To resume, paste the exact existing experiment folder. Leave blank for a new experiment.
RESUME_EXPERIMENT = ""
if RESUME_EXPERIMENT:
    EXP = Path(RESUME_EXPERIMENT)
    if not EXP.is_dir():
        raise FileNotFoundError(EXP)
    print("Resuming experiment:", EXP)
else:
    experiment_id = datetime.now(timezone.utc).strftime("real_v252_%Y%m%dT%H%M%S_%fZ")
    EXP = ROOT / "experiments" / experiment_id
    EXP.mkdir(parents=True, exist_ok=False)
    print("New experiment:", EXP)

SEEDS = [0, 1, 2, 3, 4]
EPOCHS, PATIENCE = 30, 10
MODELS_TO_RUN = ["cnn", "lstm", "bilstm", "tcn", "cnn_bilstm", "tcn_bilstm", "tcn_bilstm_attention"]
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"

def run_script(name, *args):
    cmd = [sys.executable, "-u", name, *map(str, args)]
    print(shlex.join(cmd), flush=True)
    environment = os.environ.copy()
    environment["PYTHONUNBUFFERED"] = "1"
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, bufsize=1, env=environment)
    for line in process.stdout:
        print(line, end="", flush=True)
    return_code = process.wait()
    if return_code:
        raise RuntimeError(f"{name} failed with exit code {return_code}; see traceback above")
'''

preprocess = '''COMMON = ["--csv", *STAGE_FILES, "--manifest", MANIFEST]
jobs = [
    ("main", []),
    ("s1_to_s2", ["--split_mode", "stage", "--train_stages", 1, "--test_stages", 2]),
    ("s12_to_s3", ["--split_mode", "stage", "--train_stages", 1, 2, "--test_stages", 3]),
    ("nothr", ["--split_manifest", EXP / "prep_main" / "run_splits.csv",
               "--features", "cwnd_bytes", "rtt_ms", "rttvar_ms", "retransmits_delta"]),
]
for protocol, extra in jobs:
    destination = EXP / f"prep_{protocol}"
    needed = ("dataset.npz", "meta.json", "run_splits.csv")
    if all((destination / name).is_file() for name in needed):
        print("SKIP existing prepared protocol:", protocol)
    else:
        run_script("preprocess.py", *COMMON, "--out", destination, *extra)
'''

training = '''for script in ("preprocess.py", "models.py", "train.py", "test_pipeline.py"):
    shutil.copy2(script, EXP / script)
(EXP / "environment_pip_freeze.txt").write_text(
    subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True))

for protocol in ("main", "s1_to_s2", "s12_to_s3", "nothr"):
    print(f"\\n{'=' * 70}\\nTRAINING PROTOCOL: {protocol}\\n{'=' * 70}", flush=True)
    run_script("train.py", "--data", EXP / f"prep_{protocol}",
               "--out", EXP / f"results_{protocol}", "--resume",
               "--models", *MODELS_TO_RUN, "--epochs", EPOCHS,
               "--patience", PATIENCE, "--seeds", *SEEDS)
'''

leakcheck = '''import pandas as pd
import numpy as np
leak_dir = EXP / "results_leakcheck"
leak_results = leak_dir / "results_long.csv"
if leak_results.is_file():
    leak_table = pd.read_csv(leak_results)
    completed_leak = leak_table[
        (leak_table["model"] == "tcn_bilstm_attention_SHUFFLED") &
        (leak_table["group"] == "ALL_WINDOWS")
    ]
    if len(completed_leak) != 1:
        raise RuntimeError("Existing leak-check folder is incomplete or ambiguous; inspect it before retrying")
    leak_r2 = float(completed_leak.iloc[0]["R2"])
    print(f"REUSE completed shuffled-label diagnostic: test R2={leak_r2:.6f}")
    if not np.isfinite(leak_r2) or leak_r2 >= 0.05:
        raise RuntimeError("Positive shuffled-label signal requires investigation")
else:
    if leak_dir.exists() and any(leak_dir.iterdir()):
        raise RuntimeError("Existing leak-check folder is incomplete; preserve and inspect it")
    run_script("train.py", "--data", EXP / "prep_main", "--out", leak_dir,
               "--models", "tcn_bilstm_attention", "--epochs", 5, "--leak_only")
'''

base["cells"][1]["source"] = lines(setup)
base["cells"][10]["source"] = lines(preprocess)
base["cells"][14]["source"] = lines(leakcheck)
base["cells"][16]["source"] = lines(training)
base["cells"][0]["source"] = lines("""# TCP receiver-goodput forecasting — real ns-3 pipeline v2.5.2

This release adds line-buffered progress and safe restart after an interrupted training process.
Completed model/seed artifacts are checked and skipped; dataset, architecture, hyperparameters and
seed list must match the original run. See the v2.5.1 notebook text for the scientific protocol.
""") + base["cells"][0]["source"]

generic = folder / "LDDoS_pipeline_v2_5_2_real.ipynb"
generic.write_text(json.dumps(base, indent=1, ensure_ascii=False), encoding="utf-8")

current = json.loads(json.dumps(base))
current["cells"][1]["source"] = [
    line.replace('RESUME_EXPERIMENT = ""',
                 'RESUME_EXPERIMENT = "/content/gdrive/MyDrive/LLDoS/experiments/real_v25_20261020T102127_684927Z"')
    for line in current["cells"][1]["source"]
]
specific = folder / "LDDoS_pipeline_v2_5_2_resume_current.ipynb"
specific.write_text(json.dumps(current, indent=1, ensure_ascii=False), encoding="utf-8")
print(generic)
print(specific)
