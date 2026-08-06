"""
VLM Hallucination demo  (Qwen2.5-VL vs LLaVA, or single model) on COCO.
 
Reads precomputed results from sample_data.json (no model runs at runtime).
 
Images are committed to the repo under ./images/<image_id>.jpg and served
locally by Gradio (same-origin), so the app makes zero network requests at
startup. Use prepare_images.py once, locally, to populate ./images.
"""
 
import json
import re
from pathlib import Path
 
import gradio as gr
 
print("A: script start", flush=True)
 
HERE = Path(__file__).parent
DATA_PATH = HERE / "sample_data.json"
IMG_DIR = HERE / "images"
MAX_IMAGES = 60  # how many images to include in the demo gallery
 
with open(DATA_PATH, encoding="utf-8") as f:
    DATA = json.load(f)
DATA = DATA[:MAX_IMAGES]
 
print(f"B: loaded {len(DATA)} records from sample_data.json", flush=True)
 
 
def image_path(item):
    """Path to the bundled image for this record, or None if it isn't present."""
    p = IMG_DIR / f"{item['image_id']}.jpg"
    return str(p) if p.exists() else None
 
 
ID_TO_ITEM = {item["image_id"]: item for item in DATA}
# Gallery + selection use only records whose image is bundled in the repo.
DEMO = [it for it in DATA if image_path(it)]
GALLERY = [(image_path(it), it["image_id"]) for it in DEMO]
 
print(f"C: {len(DEMO)}/{len(DATA)} images found in {IMG_DIR}", flush=True)
if not DEMO:
    print("WARNING: no images found — run prepare_images.py and commit ./images", flush=True)
 
MODE = "compare" if (DATA and "qwen" in DATA[0] and "llava" in DATA[0]) else "single"
MODEL_NAME = DATA[0].get("model", "Model") if MODE == "single" else None
 
STYLE = """
<style>
  .vlm-wrap { font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
              color: #1f2933; max-width: 920px; margin: 0 auto; }
  .vlm-id { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
            font-size: 12px; color: #868e96; margin: 4px 0 2px; }
  .vlm-gt-label { font-size: 12px; color: #495057; margin: 14px 0 6px; font-weight: 600;
                  letter-spacing: .02em; text-transform: uppercase; }
  .chip { display: inline-block; font-family: ui-monospace, Menlo, monospace; font-size: 12.5px;
          padding: 3px 9px; border-radius: 999px; margin: 0 6px 6px 0; border: 1px solid; }
  .chip.recalled { background: #ebfbee; border-color: #b2f2bb; color: #2b8a3e; }
  .chip.missed   { background: #f1f3f5; border-color: #dee2e6; color: #868e96; }
  .cards { display: flex; gap: 16px; margin-top: 12px; flex-wrap: wrap; }
  .card { flex: 1 1 360px; border: 1px solid #e9ecef; border-radius: 14px; padding: 18px 18px 16px;
          background: #fff; box-shadow: 0 1px 2px rgba(0,0,0,.04); }
  .card h3 { margin: 0 0 2px; font-size: 16px; }
  .card .sub { font-family: ui-monospace, Menlo, monospace; font-size: 11.5px;
               color: #adb5bd; margin-bottom: 12px; }
  .caption { font-size: 15px; line-height: 1.6; margin: 0 0 16px; max-height: 220px;
             overflow-y: auto; padding-right: 6px; white-space: pre-wrap; }
  mark.hallu { background: #ffe3e3; color: #c92a2a; font-weight: 600;
               padding: 0 3px; border-radius: 4px; text-decoration: underline wavy #fa5252; }
  .metrics { display: flex; gap: 10px; }
  .metric { flex: 1; text-align: center; background: #f8f9fa; border-radius: 10px; padding: 9px 4px; }
  .metric .v { font-family: ui-monospace, Menlo, monospace; font-size: 18px; font-weight: 600; }
  .metric .v.good { color: #2b8a3e; } .metric .v.bad { color: #c92a2a; }
  .metric .k { font-size: 10.5px; color: #868e96; text-transform: uppercase; letter-spacing: .03em;
               margin-top: 3px; }
  .verdict { margin-top: 16px; padding: 11px 14px; border-radius: 10px; font-size: 14px;
             background: #f1f3f5; color: #343a40; }
  .verdict b { color: #1f2933; }
</style>
"""
 
 
def highlight(caption, words):
    if not words:
        return caption
    for w in sorted(set(words), key=len, reverse=True):
        pat = re.compile(r"\b(" + re.escape(w) + r")\b", re.IGNORECASE)
        caption = pat.sub(r"<mark class='hallu'>\1</mark>", caption)
    return caption
 
 
def metric_block(m):
    chairs, chairi, recall = m["chairs"], m["chairi"], m["recall"]
    cls = "bad" if chairs else "good"
    return f"""
      <div class="metrics">
        <div class="metric"><div class="v {cls}">{chairs}</div><div class="k">CHAIRs</div></div>
        <div class="metric"><div class="v">{chairi:.2f}</div><div class="k">CHAIRi</div></div>
        <div class="metric"><div class="v">{recall*100:.0f}%</div><div class="k">Recall</div></div>
      </div>"""
 
 
def model_card(name, m):
    cap = highlight(m["caption"], m.get("hallucinated_words", []))
    n = len(m.get("hallucinated_words", []))
    sub = "no hallucinated objects" if n == 0 else f"{n} hallucinated object" + ("s" if n > 1 else "")
    return f"""
      <div class="card">
        <h3>{name}</h3>
        <div class="sub">{sub}</div>
        <p class="caption">{cap}</p>
        {metric_block(m)}
      </div>"""
 
 
def render_cards(image_id):
    item = ID_TO_ITEM[image_id]
    gt = item.get("ground_truth_objects", [])
    captions = ([item[m]["caption"] for m in ("qwen", "llava")]
                if MODE == "compare" else [item["caption"]])
 
    mentioned = set()
    for cap in captions:
        for o in gt:
            if re.search(r"\b" + re.escape(o.split()[-1]) + r"s?\b", cap, re.IGNORECASE):
                mentioned.add(o)
    gt_chips = "".join(
        f"<span class='chip {'recalled' if o in mentioned else 'missed'}'>{o}</span>" for o in gt
    )
    gt_section = (
        f"<div class='vlm-gt-label'>Ground-truth objects (green = mentioned, grey = missed)</div>"
        f"<div>{gt_chips}</div>" if gt else ""
    )
 
    if MODE == "compare":
        q, l = item["qwen"], item["llava"]
        if q["chairs"] < l["chairs"] or (q["chairs"] == l["chairs"] and q["chairi"] < l["chairi"]):
            verdict = "<b>Qwen2.5-VL</b> hallucinated less on this image."
        elif l["chairs"] < q["chairs"] or l["chairi"] < q["chairi"]:
            verdict = "<b>LLaVA</b> hallucinated less on this image."
        else:
            verdict = "Both models hallucinated equally on this image."
        cards = model_card("Qwen2.5-VL", q) + model_card("LLaVA", l)
        verdict_html = f'<div class="verdict">{verdict}</div>'
    else:
        cards = model_card(MODEL_NAME, item)
        verdict_html = ""
 
    return f"""{STYLE}
    <div class="vlm-wrap">
      <div class="vlm-id">{item['image_id']}</div>
      {gt_section}
      <div class="cards">{cards}</div>
      {verdict_html}
    </div>"""
 
 
def overall():
    n = len(DATA)
    rows = ""
    if MODE == "compare":
        def avg(model, key):
            return sum(it[model][key] for it in DATA) / n
        for model, label in (("qwen", "Qwen2.5-VL"), ("llava", "LLaVA")):
            rows += f"""<div class="card"><h3>{label}</h3>
              <div class="sub">averaged over {n} images</div>
              {metric_block({"chairs": round(avg(model,'chairs'),2), "chairi": avg(model,'chairi'), "recall": avg(model,'recall')})}</div>"""
    else:
        def avg(key):
            return sum(it[key] for it in DATA) / n
        rows = f"""<div class="card"><h3>{MODEL_NAME}</h3>
          <div class="sub">averaged over {n} images</div>
          {metric_block({"chairs": round(avg('chairs'),2), "chairi": avg('chairi'), "recall": avg('recall')})}</div>"""
    note = ("Lower CHAIRs / CHAIRi = less hallucination; higher Recall = more complete. "
            "Averages over the shown images.")
    return f"""{STYLE}<div class="vlm-wrap"><div class="cards">{rows}</div>
      <div class="verdict">{note}</div></div>"""
 
 
if MODE == "compare":
    _title = "VLM Hallucination Comparison — Qwen2.5-VL vs LLaVA on COCO"
    _intro = ("Pick a COCO image to compare each model's caption. "
              "Highlighted words are objects the model named that aren't in the image (hallucinations).")
    _tab2 = "Overall comparison"
else:
    _title = f"{MODEL_NAME} Hallucination Viewer on COCO"
    _intro = ("Pick a COCO image to see the model's caption. "
              "Highlighted words are objects the model named that aren't in the image (hallucinations).")
    _tab2 = "Overall metrics"
 
with gr.Blocks(title=_title) as demo:
    gr.Markdown(f"## {_title}")
    gr.Markdown(_intro)
    with gr.Tab("Explore"):
        gr.Markdown("Click a photo to see the results for that image.")
        _first = DEMO[0] if DEMO else DATA[0]
        gallery = gr.Gallery(value=GALLERY, columns=5, height=240, allow_preview=False,
                             object_fit="cover", label="COCO images")
        image = gr.Image(value=image_path(_first), label="Selected image", height=320)
        panel = gr.HTML(render_cards(_first["image_id"]))
 
        def on_select(evt: gr.SelectData):
            item = DEMO[evt.index]
            return image_path(item), render_cards(item["image_id"])
 
        gallery.select(on_select, outputs=[image, panel])
    with gr.Tab(_tab2):
        gr.HTML(overall())
 
print("D: blocks built, launching", flush=True)
 
if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        allowed_paths=[str(IMG_DIR)],
    )
 




