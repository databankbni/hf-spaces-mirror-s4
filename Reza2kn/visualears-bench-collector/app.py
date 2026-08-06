import os, io, csv, json
from collections import defaultdict
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, JSONResponse
from huggingface_hub import HfApi, hf_hub_download
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import gradio as gr

DATASET = "Reza2kn/visualears-bench-results"
CSVNAME = "results.csv"
TOKEN = os.environ.get("HF_TOKEN")
api = HfApi(token=TOKEN)

FIELDS = ["ts", "device_label", "model", "model_mb", "ort", "platform", "cores",
          "deviceMemoryGB", "simd", "threads", "webgpu", "gpu", "provider",
          "tierLabel", "loadMs", "medianMs", "p90Ms", "rtf", "runs", "error", "ua"]

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def load_rows():
    try:
        p = hf_hub_download(DATASET, CSVNAME, repo_type="dataset", token=TOKEN, force_download=True)
        with open(p, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def save_rows(rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=FIELDS); w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in FIELDS})
    api.upload_file(path_or_fileobj=buf.getvalue().encode("utf-8"), path_in_repo=CSVNAME,
                    repo_id=DATASET, repo_type="dataset", token=TOKEN, commit_message="append bench result")


def flatten(obj):
    d = obj.get("device", {}) or {}
    base = {"ts": obj.get("ts"), "device_label": obj.get("device_label"), "model": obj.get("model"),
            "model_mb": obj.get("model_mb"), "ort": obj.get("ort"), "platform": d.get("platform"),
            "cores": d.get("hardwareConcurrency"), "deviceMemoryGB": d.get("deviceMemoryGB"),
            "simd": d.get("simd"), "threads": d.get("threads"), "webgpu": d.get("webgpu"),
            "gpu": json.dumps(d.get("gpu", {}), ensure_ascii=False)[:160], "ua": (d.get("ua") or "")[:220]}
    out = []
    for r in (obj.get("results") or [{}]):
        row = dict(base)
        row.update({"provider": r.get("provider"), "tierLabel": r.get("tierLabel"),
                    "loadMs": r.get("loadMs"), "medianMs": r.get("medianMs"), "p90Ms": r.get("p90Ms"),
                    "rtf": r.get("rtf"), "runs": r.get("runs"), "error": r.get("error", "")})
        out.append(row)
    return out


@app.post("/collect")
async def collect(req: Request):
    try:
        obj = await req.json()
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"bad json: {e}"}, status_code=400)
    rows = load_rows() + flatten(obj)
    save_rows(rows)
    return JSONResponse({"ok": True, "total_rows": len(rows)})


@app.get("/results.csv")
def csvfile():
    rows = load_rows(); buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=FIELDS); w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in FIELDS})
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


# ---------- analysis ----------
def _num(v):
    try:
        return float(v)
    except Exception:
        return None


def _device_name(r):
    lbl = (r.get("device_label") or "").strip()
    if lbl and lbl != "_pipeline_test":
        return lbl
    ua = r.get("ua", "") or ""
    os_ = ("iPhone" if "iPhone" in ua else "iPad" if "iPad" in ua else "Android" if "Android" in ua
           else "Mac" if "Mac" in ua else "Windows" if "Windows" in ua else "Linux" if "Linux" in ua else "?")
    return f"{os_}·{r.get('cores','?')}c"


def _chip(r):
    try:
        g = json.loads(r.get("gpu") or "{}")
        return (g.get("description") or g.get("architecture") or g.get("vendor") or "—")[:20]
    except Exception:
        return "—"


def _tier_color(t):
    return "#10b981" if "WebGPU" in t else "#f59e0b" if "SIMD" in t else "#ef4444" if "compat" in t else "#9ca3af"


def aggregate():
    """Mean over the repeated runs per (device, model, tier)."""
    groups = defaultdict(list)
    for r in load_rows():
        if (r.get("device_label") or "") == "_pipeline_test":
            continue
        if _num(r.get("rtf")) is None or _num(r.get("rtf")) <= 0:
            continue
        key = (_device_name(r), _chip(r), r.get("model", ""), (r.get("tierLabel") or r.get("provider") or ""))
        groups[key].append(r)
    out = []
    for (dev, chip, model, tier), rs in groups.items():
        def mean(f):
            vs = [_num(x.get(f)) for x in rs if _num(x.get(f)) is not None]
            return sum(vs) / len(vs) if vs else None
        out.append({"device": dev, "chip": chip, "model": model, "tier": tier,
                    "rtf": mean("rtf"), "decode": mean("medianMs"), "load": mean("loadMs"),
                    "runs": len(rs), "cores": rs[0].get("cores"),
                    "simd": rs[0].get("simd"), "threads": rs[0].get("threads"), "webgpu": rs[0].get("webgpu")})
    out.sort(key=lambda x: (x["rtf"] or -1), reverse=True)
    return out


HEADERS = ["Device", "Chip / GPU", "Model", "Runtime tier", "RTF × (mean)",
           "decode ms", "runs", "cores", "SIMD", "threads", "WebGPU"]


def build_table():
    agg = aggregate()
    rows = []
    for a in agg:
        dot = "🟢" if "WebGPU" in a["tier"] else "🟡" if "SIMD" in a["tier"] else "🔴" if "compat" in a["tier"] else "⚪"
        rtf = a["rtf"]
        rows.append([a["device"], a["chip"], a["model"], f"{dot} {a['tier']}",
                     (f"{rtf:.0f}×" + (" ✅" if rtf >= 1 else "")) if rtf else "—",
                     f"{a['decode']:.0f}" if a["decode"] else "—", a["runs"],
                     str(a["cores"] or "—"),
                     "✅" if str(a["simd"]) == "True" else "—",
                     "✅" if str(a["threads"]) == "True" else "—",
                     "✅" if str(a["webgpu"]) == "True" else "—"])
    n_dev = len({a["device"] for a in agg})
    best = f"{agg[0]['rtf']:.0f}×" if agg else "—"
    summary = (f"### {n_dev} devices · {len(agg)} device×model×runtime combos · best mean RTF **{best}**  \n"
               f"_Means over repeated runs. Higher RTF = faster than real-time. 🟢 WebGPU · 🟡 WASM-SIMD · 🔴 WASM-compat (toaster)._")
    return summary, rows


def make_plot():
    agg = [a for a in aggregate() if a["rtf"]]
    fig, ax = plt.subplots(figsize=(9, max(3, 0.34 * len(agg) + 1)))
    if not agg:
        ax.text(0.5, 0.5, "no results yet — run the benchmark on a device", ha="center", va="center")
        ax.axis("off"); return fig
    agg = sorted(agg, key=lambda a: a["rtf"])
    labels = [f"{a['device']} · {a['model']}" for a in agg]
    vals = [a["rtf"] for a in agg]
    colors = [_tier_color(a["tier"]) for a in agg]
    y = range(len(agg))
    ax.barh(list(y), vals, color=colors, height=0.72)
    ax.set_yticks(list(y)); ax.set_yticklabels(labels, fontsize=8)
    ax.set_xscale("log")
    ax.set_xlabel("Real-time factor  (× faster than real-time, log scale)")
    ax.axvline(1, color="#111", ls="--", lw=1)
    ax.text(1.05, len(agg) - 0.4, "1× = real-time", fontsize=8, color="#111")
    for i, v in enumerate(vals):
        ax.text(v * 1.05, i, f"{v:.0f}×", va="center", fontsize=7)
    ax.legend(handles=[Patch(color="#10b981", label="WebGPU"),
                       Patch(color="#f59e0b", label="WASM-SIMD"),
                       Patch(color="#ef4444", label="WASM-compat (toaster)")],
              fontsize=8, loc="lower right")
    ax.set_title("VisualEars on-device Persian ASR — real-time factor by device & runtime", fontsize=11)
    ax.margins(x=0.12)
    fig.tight_layout()
    return fig


def refresh_all():
    s, t = build_table()
    return s, t, make_plot()


CSS = ".gradio-container{max-width:1180px !important}"

with gr.Blocks(theme=gr.themes.Soft(primary_hue="emerald"), title="VisualEars Bench", css=CSS) as demo:
    gr.Markdown("# 🎙️ VisualEars — Cross-Device On-Device ASR Benchmark\n"
                "Real-time factor of the on-device **Shenava** Persian ASR models across every device — "
                "down to no-WebGPU / no-SIMD “toaster” hardware. Devices auto-name themselves and results "
                "auto-arrive from [the benchmark page](https://reza2kn-visualears-asr-bench.static.hf.space).")
    summary = gr.Markdown()
    plot = gr.Plot(label="Real-time factor by device & runtime")
    table = gr.Dataframe(headers=HEADERS, interactive=False, wrap=True, row_count=(1, "dynamic"))
    gr.Button("🔄 Refresh", variant="primary").click(refresh_all, outputs=[summary, table, plot])
    demo.load(refresh_all, outputs=[summary, table, plot])

app = gr.mount_gradio_app(app, demo, path="/")
