import wandb
import json

wandb.login()

api = wandb.Api()
project = "pepijn1999kooijmans-open-universiteit/shirt-folding"

TARGET_RUNS = [
    "ablation2-4_100k_q",
    "ablation2-5_0",
    "ablation2-1_100k_q",
    "ablation2-2_100k",
    "ablation2-3_100k_q_it",
    "ablation1-7_2",
    "ablation1-5_9",
    "ablation1_3_17_q",
    "ablation1_2_2",
    "ablation1_1_2",
    "ablation1-4",
]

runs = api.runs(project)
print(f"Found {len(runs)} total runs in project\n")

all_data = {}
for run in runs:
    if run.name not in TARGET_RUNS:
        continue
    print(f"Pulling: {run.name} ({run.id})...")
    try:
        df = run.history(samples=2000, pandas=True)
    except Exception as e:
        print(f"  Error: {e}")
        continue

    loss_keys = [c for c in df.columns if "loss" in c.lower()]
    if not loss_keys:
        print(f"  No loss keys. Available: {df.columns.tolist()}")
        continue

    lk = loss_keys[0]
    print(f"  Using key: {lk}")
    points = []
    for _, row in df.iterrows():
        v = row.get(lk)
        if v is not None and str(v) != "nan":
            points.append({"step": int(row["_step"]), "loss": float(v)})

    all_data[run.name] = {"id": run.id, "name": run.name, "points": points}
    print(f"  Got {len(points)} points")

found = set(all_data.keys())
missing = [r for r in TARGET_RUNS if r not in found]
if missing:
    print(f"\nWARNING: Could not find runs: {missing}")

out = "loss_curves.json"
with open(out, "w") as f:
    json.dump(all_data, f, indent=2)

print(f"\nDone! Saved {len(all_data)} runs to {out}")
print(f"\nNow paste the contents of {out} into the RAW_DATA variable in:")
print(f"  app/src/content/embeds/folding/loss-curves.html")
