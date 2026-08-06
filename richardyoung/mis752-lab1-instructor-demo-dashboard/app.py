# MIS 752 Lab 1 -- Cohort Dashboard (the third way).
#
# Same lab1_cohort.csv as the Cohort Finder and the De-ID Scanner, but a different
# philosophy: release STATISTICS, not records. No row-level data ever leaves the
# vault -- the visitor only ever sees aggregates. Pure pandas + Gradio + matplotlib,
# no GPU, no API keys, no LLM. Runs in Colab and on a free HuggingFace Space.
import os

import pandas as pd
import gradio as gr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CSV = "lab1_cohort.csv"
GREEN = "#12b76a"


def banner(text, color):
    return ("<div style='background:%s;color:white;padding:12px 16px;border-radius:10px;"
            "font-size:16px;font-weight:700'>%s</div>" % (color, text))


def load_cohort(path=CSV):
    if not os.path.exists(path):
        raise FileNotFoundError(
            path + " not found. In Colab: run the Export cell first. "
            "In a Space: upload lab1_cohort.csv next to app.py.")
    df = pd.read_csv(path)
    lo = (df["age"] // 10) * 10
    df["AGE_BAND"] = lo.astype(str) + "-" + (lo + 9).astype(str)
    df["ZIP3"] = df["zip"].astype(str).str.replace("[^0-9]", "", regex=True).str.zfill(5).str[:3]
    return df


def build_app(df):
    df = df.reset_index(drop=True)

    def summarize(min_age, min_cond):
        hits = df[(df["age"] >= int(min_age)) & (df["n_conditions"] >= int(min_cond))]
        n = len(hits)
        if n == 0:
            empty = pd.DataFrame({"stat": ["patients"], "value": [0]})
            return (banner("0 matching patients - loosen the filters.", "#f79009"),
                    empty, None, None)

        stats = pd.DataFrame({
            "stat": ["patients", "average age", "% female", "average conditions",
                     "total billed", "average billed", "distinct ZIP3 regions"],
            "value": [n, round(float(hits["age"].mean()), 1),
                      str(round(100 * float((hits["gender"].str.upper().str.startswith("F")).mean()), 1)) + "%",
                      round(float(hits["n_conditions"].mean()), 1),
                      "$%s" % f"{hits['total_billed'].sum():,.0f}",
                      "$%s" % f"{hits['total_billed'].mean():,.0f}",
                      hits["ZIP3"].nunique()],
        })

        by_band = hits["AGE_BAND"].value_counts().sort_index()
        fig1, ax1 = plt.subplots(figsize=(5.5, 2.8))
        ax1.bar(by_band.index, by_band.values, color="#3e4784")
        ax1.set_title("Patients by age band")
        ax1.tick_params(axis="x", rotation=45)
        fig1.tight_layout()

        by_zip = hits["ZIP3"].value_counts().head(10)
        fig2, ax2 = plt.subplots(figsize=(5.5, 2.8))
        ax2.bar(by_zip.index, by_zip.values, color="#12b76a")
        ax2.set_title("Top 10 ZIP3 regions")
        ax2.tick_params(axis="x", rotation=45)
        fig2.tight_layout()

        msg = banner("%d matching patients - shown as aggregates only" % n, GREEN)
        return msg, stats, fig1, fig2

    with gr.Blocks(title="MIS 752 Lab 1 - Cohort Dashboard") as demo:
        gr.Markdown("# Cohort Dashboard: release statistics, not records\n"
                    "**MIS 752 Lab 1** - same data as the Cohort Finder and De-ID Scanner, "
                    "a third way to share it: visitors see ONLY aggregates, never a single "
                    "record. All data is synthetic (Synthea).")
        with gr.Row():
            min_age = gr.Slider(0, 100, value=65, step=1, label="Minimum age")
            min_cond = gr.Slider(0, 15, value=1, step=1, label="Minimum number of conditions")
        out_banner = gr.HTML()
        out_stats = gr.Dataframe(label="Cohort summary", interactive=False)
        with gr.Row():
            plot_age = gr.Plot(label="Age bands")
            plot_zip = gr.Plot(label="ZIP3 regions")
        gr.Markdown("> **Why this matters:** aggregation is itself a de-identification strategy "
                    "- the census approach. No row-level quasi-identifiers leave the vault, so "
                    "there is no record to re-identify. The trade-off: you can describe the "
                    "population, but you can never look up one person.")
        for c in (min_age, min_cond):
            c.change(summarize, [min_age, min_cond], [out_banner, out_stats, plot_age, plot_zip])
        demo.load(summarize, [min_age, min_cond], [out_banner, out_stats, plot_age, plot_zip])
    return demo


if __name__ == "__main__":
    demo = build_app(load_cohort())
    demo.launch()
