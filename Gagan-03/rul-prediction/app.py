"""Interactive Gradio demo for the C-MAPSS RUL prediction model."""

from __future__ import annotations

from pathlib import Path

import gradio as gr

from src.demo import (
    FEATURE_COLS,
    RULPredictor,
    SensorInputError,
    diagnostic_plot,
    read_sensor_csv,
)


ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "best_bilstm_attn.pth"
SCALER_PATH = ROOT / "results" / "scaler_FD001.joblib"

EXAMPLES = {
    "Critical · Engine 24 · actual RUL 20": (ROOT / "examples" / "engine_024_critical.csv", 20),
    "Plan maintenance · Engine 32 · actual RUL 48": (ROOT / "examples" / "engine_032_planning.csv", 48),
    "Healthy · Engine 29 · actual RUL 90": (ROOT / "examples" / "engine_029_healthy.csv", 90),
}
DEFAULT_EXAMPLE = next(iter(EXAMPLES))

predictor = RULPredictor(MODEL_PATH, SCALER_PATH)


def _action_band(rul: float) -> tuple[str, str, str]:
    if rul <= 25:
        return "Critical", "#ef4444", "Maintenance should be prioritized."
    if rul <= 60:
        return "Plan", "#f59e0b", "Schedule inspection and maintenance."
    return "Healthy", "#10b981", "Continue routine monitoring."


def _source_path(example_name: str, upload_path: str | None) -> tuple[Path, int | None, str]:
    if upload_path:
        return Path(upload_path), None, "Uploaded sensor window"
    example_name = example_name or DEFAULT_EXAMPLE
    path, actual_rul = EXAMPLES[example_name]
    return path, actual_rul, example_name.split(" · actual")[0]


def preview_window(example_name: str, upload_path: str | None):
    try:
        path, _, _ = _source_path(example_name, upload_path)
        window = read_sensor_csv(path)
        return window[-8:].tolist()
    except (SensorInputError, KeyError) as exc:
        gr.Warning(str(exc))
        return []


def choose_example(example_name: str):
    """Switch back to a bundled example and clear any previous upload."""
    return preview_window(example_name, None), None


def analyze_engine(example_name: str, upload_path: str | None):
    try:
        path, actual_rul, source_label = _source_path(example_name, upload_path)
        window = read_sensor_csv(path)
        result = predictor.predict(window)
        band, color, recommendation = _action_band(result.predicted_rul)
        actual = (
            f'<div class="actual">NASA ground truth: <strong>{actual_rul} cycles</strong></div>'
            if actual_rul is not None
            else '<div class="actual">Ground truth is not available for uploaded data.</div>'
        )
        summary = f"""
        <div class="result-card" style="--status-color:{color}">
          <div class="eyebrow">{source_label}</div>
          <div class="result-main">
            <div><span class="rul-value">{result.predicted_rul:.1f}</span><span class="rul-unit"> cycles</span></div>
            <div class="status-pill">{band}</div>
          </div>
          <div class="recommendation">{recommendation}</div>
          {actual}
          <div class="latency">CPU inference: {result.latency_ms:.1f} ms · prediction clipped to the 125-cycle training cap</div>
        </div>
        """
        return summary, diagnostic_plot(result), window[-8:].tolist()
    except (SensorInputError, KeyError) as exc:
        message = f"<div class='error-card'><strong>Input error</strong><br>{exc}</div>"
        return message, None, []
    except Exception as exc:
        message = f"<div class='error-card'><strong>Prediction failed</strong><br>{exc}</div>"
        return message, None, []


CSS = """
.gradio-container { max-width: 1180px !important; }
.hero { padding: 1.4rem 0 .5rem; }
.hero h1 { font-size: clamp(2rem, 5vw, 3.4rem); margin: 0; letter-spacing: -.04em; }
.hero p { color: #64748b; font-size: 1.05rem; max-width: 760px; }
.metric-strip { display: flex; gap: .65rem; flex-wrap: wrap; margin-top: 1rem; }
.metric-chip { border: 1px solid #e2e8f0; border-radius: 999px; padding: .4rem .75rem; font-size: .9rem; }
.result-card { border: 1px solid #e2e8f0; border-left: 6px solid var(--status-color); border-radius: 14px; padding: 1.1rem 1.25rem; background: rgba(255,255,255,.6); }
.eyebrow { color: #64748b; font-size: .78rem; text-transform: uppercase; letter-spacing: .08em; }
.result-main { display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
.rul-value { font-size: 3rem; line-height: 1.15; font-weight: 750; letter-spacing: -.05em; }
.rul-unit { color: #64748b; }
.status-pill { background: var(--status-color); color: white; border-radius: 999px; padding: .35rem .75rem; font-weight: 700; }
.recommendation { margin-top: .35rem; font-weight: 600; }
.actual { margin-top: .75rem; }
.latency { color: #64748b; font-size: .78rem; margin-top: .35rem; }
.error-card { border-left: 6px solid #ef4444; background: #fef2f2; border-radius: 12px; padding: 1rem; }
.footer-note { color: #64748b; font-size: .86rem; }
"""
THEME = gr.themes.Soft(primary_hue="orange", neutral_hue="slate")


def build_demo() -> gr.Blocks:
    with gr.Blocks(title="Turbofan RUL Prediction") as demo:
        gr.HTML("""
        <div class="hero">
          <h1>How long can this engine keep flying?</h1>
          <p>A BiLSTM with temporal attention estimates remaining useful life from the latest 50 cycles of NASA C-MAPSS turbofan sensor data.</p>
          <div class="metric-strip">
            <span class="metric-chip">FD001 test RMSE <strong>13.29</strong></span>
            <span class="metric-chip">14 selected sensors</span>
            <span class="metric-chip">PyTorch · CPU inference</span>
          </div>
        </div>
        """)

        with gr.Row(equal_height=False):
            with gr.Column(scale=4):
                gr.Markdown("### 1. Choose sensor data")
                example = gr.Dropdown(
                    choices=list(EXAMPLES),
                    value=DEFAULT_EXAMPLE,
                    label="Try a real FD001 test engine",
                )
                with gr.Accordion("Or upload your own CSV", open=False):
                    upload = gr.File(
                        label="50 rows × 14 raw sensor values",
                        file_types=[".csv"],
                        type="filepath",
                    )
                    gr.Markdown(
                        "Expected columns, in order: `" + ", ".join(FEATURE_COLS) + "`. "
                        "Use raw FD001 readings; the saved training scaler is applied automatically."
                    )
                run = gr.Button("Predict remaining life", variant="primary", size="lg")

                gr.Markdown("### Input preview · latest 8 cycles")
                preview = gr.Dataframe(
                    headers=FEATURE_COLS,
                    datatype="number",
                    row_count=8,
                    column_count=len(FEATURE_COLS),
                    interactive=False,
                    wrap=True,
                )

            with gr.Column(scale=6):
                gr.Markdown("### 2. Model result")
                result = gr.HTML("<div class='result-card'>Choose an engine and run the model.</div>")
                plot = gr.Plot(label="Sensor behavior and temporal attention")

        gr.Markdown(
            "**How to read this:** the upper chart shows the four sensors that vary most in the selected window. "
            "The lower chart is the model's learned attention over time; it is not SHAP feature importance. "
            "The action bands are an illustrative demo heuristic, not an aviation maintenance standard."
        )
        gr.HTML(
            '<div class="footer-note">Model: BiLSTM (64 hidden units) + temporal attention · '
            '<a href="https://github.com/Gagandeep-2003/rul-prediction-system" target="_blank">source code and methodology</a></div>'
        )

        example.change(choose_example, example, [preview, upload])
        upload.change(preview_window, [example, upload], preview)
        run.click(analyze_engine, [example, upload], [result, plot, preview])
        demo.load(preview_window, [example, upload], preview)
    return demo


demo = build_demo()

if __name__ == "__main__":
    demo.launch(theme=THEME, css=CSS)
