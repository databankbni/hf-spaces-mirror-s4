"""
app.py
------
Entry point for the AI MLOps Architecture Designer — a Hugging Face Space
built with Gradio (CPU Basic tier compatible, no Docker/FastAPI required
to run the tool itself).

ARCHITECTURE:
    - rules/                decides WHAT the infrastructure looks like and
                            scores it (ArchitectureGraph, service catalog,
                            Kubernetes context, Architecture Score).
    - advisor/               the AI reasoning layer (ArchitectureAdvisor).
                            Structured, narrative ArchitectureAdvice via a
                            free Hugging Face Inference API model (or a
                            deterministic mock when no token is configured).
                            Never produces YAML — only reasoning.
    - generator/targets/      deployment-target-specific generation (Docker
                            Compose, Kubernetes, Cloud Run; Azure Container
                            Apps and AWS ECS still stubs), behind one common
                            interface, looked up via a registry. Exactly ONE
                            target generator runs per request.
    - generator/ (other)      target-agnostic artifacts: Mermaid diagram,
                            GitHub Actions (adapted per deployment target),
                            Security/Monitoring/Cost reports (built from
                            deterministic rules + the existing
                            ArchitectureAdvice — no extra LLM calls), ZIP
                            packaging.
    - utils/blueprint.py     the shared `Blueprint` object every layer
                            populates one part of.
    - app.py (this file)     UI only. `BlueprintController` orchestrates the
                            full pipeline — it never builds content itself.

Pipeline order:
    User Input -> InfraConfig -> rules (ArchitectureGraph) ->
    ArchitectureAdvisor (LLM reasoning) -> Blueprint ->
    [selected DeploymentTargetGenerator] + Mermaid / GitHub Actions /
    Security / Monitoring / Cost / Architecture Score -> ZIP packaging

FEATURE STATUS:
    Docker Compose target          ✅
    Kubernetes target              ✅
    Cloud Run target                ✅
    Azure Container Apps target     ⏳ stub
    AWS ECS target                  ⏳ stub
    GitHub Actions (target-aware)   ✅
    Security / Monitoring / Cost    ✅ (from rules + existing ArchitectureAdvice)
    Architecture Score              ✅
    ZIP packaging & download        ✅

Generators not yet implemented raise NotImplementedError, which the
controller catches per-artifact so the UI always shows real content for
whatever IS ready and a clear "not yet implemented" placeholder for what
isn't — rather than failing the whole run.
"""

from __future__ import annotations

import gradio as gr

from utils.config import InfraConfig
from utils.blueprint import Blueprint
from rules.deployment_rules import build_architecture_graph
from rules.scoring_rules import build_architecture_score
from advisor import ArchitectureAdvisor
from generator import (
    MermaidGenerator,
    GitHubActionsGenerator,
    SecurityReportGenerator,
    MonitoringReportGenerator,
    CostEstimateGenerator,
    ZipGenerator,
)
from generator.targets import get_target_generator

# ---------------------------------------------------------------------------
# Static choice lists for form dropdowns.
#
# DEPLOYMENT_TARGETS intentionally matches generator/targets/registry.py's
# registered target_ids exactly — each one maps to exactly one
# DeploymentTargetGenerator. Adding a target: register it in registry.py,
# then add its target_id string here.
# ---------------------------------------------------------------------------

APP_FRAMEWORKS = ["FastAPI", "Flask", "Django", "Node.js/Express", "Go (Gin)", "Other"]
CLOUD_PROVIDERS = ["Google Cloud Platform", "AWS", "Azure", "Multi-cloud"]
DEPLOYMENT_TARGETS = ["Docker Compose", "Kubernetes", "Cloud Run", "Azure Container Apps", "AWS ECS"]
DATABASES = ["Cloud SQL (PostgreSQL)", "RDS PostgreSQL", "Azure Database for PostgreSQL", "MySQL", "None"]
VECTOR_DATABASES = ["Qdrant", "Pinecone", "Weaviate", "pgvector", "None"]
CACHES = ["Redis", "Memcached", "None"]
CICD_TOOLS = ["GitHub Actions", "GitLab CI", "Jenkins", "Cloud Build", "None"]
MONITORING_STACKS = ["Prometheus + Grafana", "Cloud-native (Stackdriver/CloudWatch/Azure Monitor)", "Datadog", "None"]
AUTH_METHODS = ["None", "OAuth2 / OIDC", "API Key", "JWT", "Cloud IAM"]
USER_LEVELS = ["<100/day", "100-1,000/day", "1,000-10,000/day", "10,000-100,000/day", "100,000+/day"]
BUDGET_LEVELS = ["<$100/mo", "$100-$500/mo", "$500-$2,000/mo", "$2,000-$10,000/mo", "$10,000+/mo"]

# Fallback content for artifacts whose generator isn't implemented yet, or
# for the pre-generation initial UI state.
_NOT_YET = {
    "advice": "### 🧠 AI Insights\n\nNo advisory output for this run.\n",
    "narrative": "_Click 🎙 Explain This Architecture, or generate a blueprint, for a plain-English explanation._",
    "score": "### 🏆 Architecture Score\n\nNo score computed for this run.\n",
    "deployment": "# No deployment artifact generated for this run.\n",
    "actions": "# github-actions.yml — not yet implemented.\n",
    "security": "### Security Report\n\nNot yet implemented.\n",
    "monitoring": "### Monitoring Recommendations\n\nNot yet implemented.\n",
    "cost": "### Cost Estimate\n\nNot yet implemented. *(Will be a rough estimate, not a quote.)*\n",
}

_INITIAL_MERMAID = "graph TD\n    A[Click Generate Blueprint] --> B[Your architecture diagram appears here]\n"
_INITIAL_DEPLOYMENT_LABEL = "📦 Deployment Artifact"

CUSTOM_CSS = """
.gradio-container { max-width: 1400px !important; margin: auto; }
#app-title { text-align: center; margin-bottom: 0.25rem; }
#app-subtitle { text-align: center; opacity: 0.7; margin-bottom: 1.5rem; }
#generate-btn { font-weight: 600; font-size: 1.05rem; }
#status-box textarea { font-family: monospace; }

/* Scrollbars have no Gradio theme variable at all (not a component the
   theme system covers) — this is the one place standard CSS is actually
   required, scoped to just this app's container rather than globally,
   using the standard `scrollbar-color` property (Firefox/Chromium) plus
   its WebKit pseudo-element equivalent for older Chrome/Safari. */
.gradio-container { scrollbar-color: #3a3f4f #14161c; }
.gradio-container ::-webkit-scrollbar { width: 10px; height: 10px; }
.gradio-container ::-webkit-scrollbar-track { background: #14161c; }
.gradio-container ::-webkit-scrollbar-thumb { background-color: #3a3f4f; border-radius: 6px; }
"""

DARK_THEME = gr.themes.Base(
    primary_hue="indigo",
    secondary_hue="slate",
    neutral_hue="slate",
).set(
    # Core surfaces (previously the only variables set — left as-is).
    body_background_fill="#0b0d12",
    body_background_fill_dark="#0b0d12",
    block_background_fill="#14161c",
    block_background_fill_dark="#14161c",
    block_border_color="#262a35",
    block_border_color_dark="#262a35",
    input_background_fill="#1b1e27",
    input_background_fill_dark="#1b1e27",
    body_text_color="#e6e8ee",
    body_text_color_dark="#e6e8ee",
    # --- Added: covers the dropdown POPUP and every other surface that
    # was previously falling back to Gradio's un-overridden (light)
    # defaults. Dropdown option lists render as a floating panel, styled
    # by background_fill_primary/panel_background_fill — NOT by
    # block_background_fill or input_background_fill, which only style
    # the closed input box. That gap was the root cause of the bug.
    background_fill_primary="#14161c",
    background_fill_primary_dark="#14161c",
    background_fill_secondary="#1b1e27",
    background_fill_secondary_dark="#1b1e27",
    panel_background_fill="#14161c",
    panel_background_fill_dark="#14161c",
    panel_border_color="#262a35",
    panel_border_color_dark="#262a35",
    border_color_primary="#262a35",
    border_color_primary_dark="#262a35",
    border_color_accent="#6366f1",
    border_color_accent_dark="#6366f1",
    body_text_color_subdued="#9aa1b1",
    body_text_color_subdued_dark="#9aa1b1",
    # Dropdown/option-list items specifically use the checkbox-label
    # token family in Gradio's design system (shared with radio/checkbox
    # groups) — this covers default/hover/selected states for options.
    checkbox_label_background_fill="#1b1e27",
    checkbox_label_background_fill_dark="#1b1e27",
    checkbox_label_background_fill_hover="#262a35",
    checkbox_label_background_fill_hover_dark="#262a35",
    checkbox_label_background_fill_selected="#3730a3",
    checkbox_label_background_fill_selected_dark="#3730a3",
    checkbox_label_text_color="#e6e8ee",
    checkbox_label_text_color_dark="#e6e8ee",
    checkbox_label_text_color_selected="#ffffff",
    checkbox_label_text_color_selected_dark="#ffffff",
    checkbox_label_border_color="#262a35",
    checkbox_label_border_color_dark="#262a35",
    # Code blocks (Mermaid/YAML previews), Markdown tables (Cost Estimate).
    code_background_fill="#0f1117",
    code_background_fill_dark="#0f1117",
    table_even_background_fill="#14161c",
    table_even_background_fill_dark="#14161c",
    table_odd_background_fill="#1b1e27",
    table_odd_background_fill_dark="#1b1e27",
    table_text_color="#e6e8ee",
    table_text_color_dark="#e6e8ee",
    table_border_color="#262a35",
    table_border_color_dark="#262a35",
    # Secondary buttons (used by the Download ZIP file component).
    button_secondary_background_fill="#1b1e27",
    button_secondary_background_fill_dark="#1b1e27",
    button_secondary_background_fill_hover="#262a35",
    button_secondary_background_fill_hover_dark="#262a35",
    button_secondary_text_color="#e6e8ee",
    button_secondary_text_color_dark="#e6e8ee",
    button_secondary_border_color="#262a35",
    button_secondary_border_color_dark="#262a35",
    # Input hover/focus (dropdown box + textboxes while interacting).
    input_border_color="#262a35",
    input_border_color_dark="#262a35",
    input_background_fill_hover="#20232e",
    input_background_fill_hover_dark="#20232e",
    input_background_fill_focus="#20232e",
    input_background_fill_focus_dark="#20232e",
    # Labels/titles above each component, and links inside report Markdown.
    block_label_background_fill="#1b1e27",
    block_label_background_fill_dark="#1b1e27",
    block_label_text_color="#9aa1b1",
    block_label_text_color_dark="#9aa1b1",
    block_title_text_color="#e6e8ee",
    block_title_text_color_dark="#e6e8ee",
    color_accent_soft="#3730a3",
    color_accent_soft_dark="#3730a3",
    link_text_color="#818cf8",
    link_text_color_dark="#818cf8",
)


class BlueprintController:
    """
    Orchestrates a full blueprint generation run.

    This class does ONE thing: build an InfraConfig from raw form values,
    call each generator in turn (including exactly one deployment-target
    generator, looked up by config.deployment_target), collect results
    into a `Blueprint`, package it into a ZIP, and hand back whatever the
    UI needs to render. It contains no content-generation logic of its
    own — every YAML/Markdown/Mermaid string originates in `generator/`,
    informed by decisions from `rules/`.

    Generators that aren't implemented yet raise NotImplementedError,
    which is caught per-artifact (not for the whole run) so a partially
    built pipeline still produces a useful preview of what IS ready.
    """

    def __init__(self) -> None:
        self._advisor = ArchitectureAdvisor()
        self._mermaid_gen = MermaidGenerator()
        self._actions_gen = GitHubActionsGenerator()
        self._security_gen = SecurityReportGenerator()
        self._monitoring_gen = MonitoringReportGenerator()
        self._cost_gen = CostEstimateGenerator()
        self._zip_gen = ZipGenerator()

    @staticmethod
    def _build_config(form_values: tuple) -> InfraConfig:
        return InfraConfig(
            app_framework=form_values[0],
            cloud_provider=form_values[1],
            deployment_target=form_values[2],
            database=form_values[3],
            vector_db=form_values[4],
            cache=form_values[5],
            cicd=form_values[6],
            monitoring=form_values[7],
            auth=form_values[8],
            num_users=form_values[9],
            budget=form_values[10],
            high_availability=(form_values[11] == "Yes"),
            project_name=form_values[12],
        )

    def _build_blueprint(self, config: InfraConfig) -> tuple[Blueprint, list[str]]:
        """
        Run the full pipeline against `config`:

            rules (ArchitectureGraph) -> ArchitectureAdvisor ->
            [selected deployment-target generator] -> other generators ->
            Architecture Score

        Collects successes into a Blueprint and the names of any not-yet-
        implemented generators so the status message can report them honestly.
        """
        blueprint = Blueprint()
        pending: list[str] = []

        # 1. Deterministic decision layer: what's active and how it connects.
        graph = build_architecture_graph(config)

        # 2. AI reasoning layer: WHY those choices fit, plus recommendations.
        #    advise() already has an internal fallback and should not raise,
        #    but this stays defensive in case a future client implementation
        #    doesn't honor that contract.
        try:
            blueprint.advice = self._advisor.advise(config, graph)
            if blueprint.advice.source == "mock":
                pending.append("AI Insights (offline example reasoning — connect a Hugging Face API token for live AI)")
            elif blueprint.advice.source == "fallback":
                pending.append("AI Insights (AI reasoning temporarily unavailable — showing baseline guidance instead)")
        except Exception:
            blueprint.advice = None
            pending.append("AI Insights (advisor error)")

        # 3. Deployment-target-specific generation — exactly ONE generator
        #    runs here, whichever target the user selected.
        blueprint.deployment_target_id = config.deployment_target
        target_gen = get_target_generator(config.deployment_target)
        if target_gen is None:
            pending.append(f"Deployment target '{config.deployment_target}' has no registered generator")
        else:
            blueprint.deployment_tab_label = target_gen.tab_label
            try:
                blueprint.deployment_artifact = target_gen.generate(config)
            except NotImplementedError:
                pending.append(f"{target_gen.display_name} generator (not yet implemented)")

        # 4. Other target-agnostic deterministic rendering.
        blueprint.mermaid = self._mermaid_gen.generate(config)  # fully implemented, deterministic

        try:
            blueprint.github_actions = self._actions_gen.generate(config)
        except NotImplementedError:
            pending.append("GitHub Actions")

        # Security/Monitoring/Cost reports consume the ArchitectureAdvice
        # built in step 2 above — no additional LLM call is made for them.
        try:
            blueprint.security_report = self._security_gen.generate(config, blueprint.advice)
        except NotImplementedError:
            pending.append("Security Report")

        try:
            blueprint.monitoring_report = self._monitoring_gen.generate(config, blueprint.advice)
        except NotImplementedError:
            pending.append("Monitoring Report")

        try:
            blueprint.cost_estimate = self._cost_gen.generate(config, blueprint.advice)
        except NotImplementedError:
            pending.append("Cost Estimate")

        # 5. Deterministic Architecture Score, blended with advisor confidence.
        try:
            blueprint.score = build_architecture_score(config, blueprint.advice)
        except Exception:
            blueprint.score = None
            pending.append("Architecture Score")

        return blueprint, pending

    def explain(self, cached: tuple | None, *form_values) -> str:
        """
        Power the "🎙 Explain This Architecture" button.

        If the current form matches the config from the last successful
        Generate click (`cached`), reuses that exact ArchitectureAdvice —
        the same object already shown in the AI Insights tab — so this
        narrative can never say something different from that tab for the
        same configuration. This matters specifically with a live LLM
        (HF_API_TOKEN set): calling the model twice for an identical
        config is not guaranteed to return identical wording, which would
        otherwise make the two panels look contradictory for no reason.

        Only recomputes (a genuinely new advisor call) when there's no
        cached advice yet, or the form has changed since the last
        Generate click — i.e. only when the current screen truly hasn't
        been explained yet.
        """
        try:
            config = self._build_config(form_values)

            if cached is not None:
                cached_config, cached_advice = cached
                if cached_config == config and cached_advice is not None:
                    return cached_advice.to_narrative(config)

            graph = build_architecture_graph(config)
            advice = self._advisor.advise(config, graph)
            return advice.to_narrative(config)
        except Exception as exc:  # noqa: BLE001 - top-level UI error boundary
            return f"❌ Couldn't generate an explanation: {exc}"

    def generate(self, *form_values, progress: gr.Progress = gr.Progress()) -> tuple:
        try:
            progress(0.05, desc="Validating configuration…")
            if not form_values[12] or not form_values[12].strip():
                gr.Warning("Project name was empty — using 'app' as the default.")

            config = self._build_config(form_values)

            progress(0.2, desc="Analyzing architecture with AI…")
            blueprint, pending = self._build_blueprint(config)

            progress(0.85, desc="Packaging ZIP…")
            # Package whatever was successfully generated into a ZIP,
            # regardless of whether some pieces are still pending.
            try:
                zip_path = self._zip_gen.generate(blueprint, config.project_name)
                download_update = gr.update(interactive=True, value=zip_path)
            except Exception:
                pending.append("ZIP packaging")
                download_update = gr.update(interactive=False, value=None)

            progress(1.0, desc="Done")

            if pending:
                status = "✅ Blueprint generated. Not yet implemented: " + ", ".join(pending)
            else:
                status = "✅ Full blueprint generated."

            deployment_label = blueprint.deployment_tab_label or _INITIAL_DEPLOYMENT_LABEL
            deployment_content = blueprint.deployment_preview or _NOT_YET["deployment"]

            # Reuses the SAME blueprint.advice just computed above — no
            # second advisor/LLM call — so the Explain narrative can never
            # drift out of sync with what Generate just produced. The
            # standalone "Explain This Architecture" button still exists
            # for recomputing from the form without a full regenerate.
            narrative = blueprint.advice.to_narrative(config) if blueprint.advice else _NOT_YET["narrative"]

            # Cached alongside (config, advice) so the Explain button can
            # reuse this exact advice for as long as the form matches —
            # see BlueprintController.explain().
            cache_state = (config, blueprint.advice)

            return (
                status,
                narrative,
                blueprint.score.to_markdown() if blueprint.score else _NOT_YET["score"],
                blueprint.advice.to_markdown() if blueprint.advice else _NOT_YET["advice"],
                blueprint.mermaid,
                gr.update(value=deployment_content, label=deployment_label, language=blueprint.deployment_preview_language),
                blueprint.github_actions or _NOT_YET["actions"],
                blueprint.security_report or _NOT_YET["security"],
                blueprint.monitoring_report or _NOT_YET["monitoring"],
                blueprint.cost_estimate or _NOT_YET["cost"],
                config.as_markdown(),
                download_update,
                cache_state,
            )
        except Exception as exc:  # noqa: BLE001 - top-level UI error boundary
            error_msg = f"❌ Error during generation: {exc}"
            return (
                error_msg,
                _NOT_YET["narrative"],
                _NOT_YET["score"],
                _NOT_YET["advice"],
                _INITIAL_MERMAID,
                gr.update(value=_NOT_YET["deployment"], label=_INITIAL_DEPLOYMENT_LABEL, language="yaml"),
                _NOT_YET["actions"],
                _NOT_YET["security"],
                _NOT_YET["monitoring"],
                _NOT_YET["cost"],
                "_No configuration collected due to error above._",
                gr.update(interactive=False, value=None),
                None,
            )


def build_app() -> gr.Blocks:
    controller = BlueprintController()

    with gr.Blocks(title="AI MLOps Architecture Designer") as demo:
        # Force Gradio's dark mode on load, via Gradio's own documented
        # `?__theme=dark` URL mechanism (not a CSS hack — this is Gradio's
        # supported way to pin dark mode regardless of the visitor's OS/
        # browser preference). Without this, DARK_THEME's explicit
        # overrides above still render correctly, but any of the ~240
        # remaining theme variables we *didn't* explicitly override would
        # otherwise follow the browser's light/dark preference rather than
        # this app's own dark palette — which was the actual root cause of
        # the dropdown popup bug (it used one of those un-overridden
        # variables). This is a second, independent safety net on top of
        # the explicit overrides, not a replacement for them.
        demo.load(
            fn=None,
            js="""
            () => {
                const url = new URL(window.location);
                if (url.searchParams.get('__theme') !== 'dark') {
                    url.searchParams.set('__theme', 'dark');
                    window.location.href = url.href;
                }
            }
            """,
        )
        gr.Markdown("# 🏗️ AI MLOps Architecture Designer", elem_id="app-title")
        gr.Markdown(
            "Turn high-level infrastructure requirements into a complete, "
            "production-ready deployment blueprint.",
            elem_id="app-subtitle",
        )

        with gr.Row():
            # -----------------------------------------------------------
            # Left panel: configuration form
            # -----------------------------------------------------------
            with gr.Column(scale=1, min_width=320):
                gr.Markdown("### ⚙️ Configuration")

                app_framework = gr.Dropdown(APP_FRAMEWORKS, label="Application Framework", value="FastAPI")
                cloud_provider = gr.Dropdown(CLOUD_PROVIDERS, label="Cloud Provider", value="Google Cloud Platform")
                deployment_target = gr.Dropdown(DEPLOYMENT_TARGETS, label="Deployment Target", value="Cloud Run")
                database = gr.Dropdown(DATABASES, label="Database", value="Cloud SQL (PostgreSQL)")
                vector_db = gr.Dropdown(VECTOR_DATABASES, label="Vector Database", value="Qdrant")
                cache = gr.Dropdown(CACHES, label="Cache", value="Redis")
                cicd = gr.Dropdown(CICD_TOOLS, label="CI/CD", value="GitHub Actions")
                monitoring = gr.Dropdown(MONITORING_STACKS, label="Monitoring", value="Prometheus + Grafana")
                auth = gr.Dropdown(AUTH_METHODS, label="Authentication", value="OAuth2 / OIDC")
                num_users = gr.Dropdown(USER_LEVELS, label="Number of Users", value="1,000-10,000/day")
                budget = gr.Dropdown(BUDGET_LEVELS, label="Budget", value="$500-$2,000/mo")
                high_availability = gr.Radio(["Yes", "No"], label="High Availability", value="Yes")
                project_name = gr.Textbox(label="Project Name", value="my-ai-service")

                generate_btn = gr.Button("🚀 Generate Blueprint", variant="primary", elem_id="generate-btn")
                download_btn = gr.File(label="⬇️ Download ZIP", interactive=False)
                status_box = gr.Textbox(label="Status", interactive=False, elem_id="status-box", lines=2)

            # -----------------------------------------------------------
            # Right panel: preview tabs.
            #
            # Note there is ONE deployment-artifact tab, not one per
            # possible target — its label/content/language update per
            # generation run to reflect whichever target was selected.
            # -----------------------------------------------------------
            with gr.Column(scale=2):
                with gr.Tabs():
                    with gr.Tab("🧠 AI Insights"):
                        explain_btn = gr.Button("🎙 Explain This Architecture")
                        narrative_preview = gr.Markdown(value=_NOT_YET["narrative"])
                        advice_preview = gr.Markdown(value=_NOT_YET["advice"], height=500)
                    with gr.Tab("🏆 Architecture Score"):
                        score_preview = gr.Markdown(value=_NOT_YET["score"], height=500)
                    with gr.Tab("🧭 Architecture Diagram"):
                        mermaid_preview = gr.Code(label="architecture.mmd (copyable)", language=None, value=_INITIAL_MERMAID)
                    with gr.Tab("📦 Deployment Artifact"):
                        deployment_preview = gr.Code(label=_INITIAL_DEPLOYMENT_LABEL, language="yaml", value=_NOT_YET["deployment"])
                    with gr.Tab("🔁 GitHub Actions"):
                        actions_preview = gr.Code(label="github-actions.yml", language="yaml", value=_NOT_YET["actions"])
                    with gr.Tab("🔒 Security Report"):
                        security_preview = gr.Markdown(value=_NOT_YET["security"], height=500)
                    with gr.Tab("📊 Monitoring"):
                        monitoring_preview = gr.Markdown(value=_NOT_YET["monitoring"], height=500)
                    with gr.Tab("💰 Cost Estimate"):
                        cost_preview = gr.Markdown(value=_NOT_YET["cost"], height=500)

                gr.Markdown("### 📋 Selected Configuration")
                config_summary = gr.Markdown(value="_Fill out the form and click Generate Blueprint._")

        # -------------------------------------------------------------
        # Wiring
        # -------------------------------------------------------------
        form_inputs = [
            app_framework, cloud_provider, deployment_target, database, vector_db,
            cache, cicd, monitoring, auth, num_users, budget, high_availability,
            project_name,
        ]

        # Caches (config, advice) from the last successful Generate click,
        # scoped per-browser-session by Gradio (never shared across users)
        # — see BlueprintController.explain() for why this exists.
        last_advice_state = gr.State(value=None)

        generate_btn.click(
            fn=controller.generate,
            inputs=form_inputs,
            outputs=[
                status_box, narrative_preview, score_preview, advice_preview, mermaid_preview, deployment_preview,
                actions_preview, security_preview, monitoring_preview, cost_preview,
                config_summary, download_btn, last_advice_state,
            ],
        )

        explain_btn.click(
            fn=controller.explain,
            inputs=[last_advice_state, *form_inputs],
            outputs=[narrative_preview],
        )

    return demo


if __name__ == "__main__":
    from advisor import print_startup_banner

    print_startup_banner()

    app = build_app()
    # theme/css moved here to stay compatible with Gradio 6.0+ (HF Spaces
    # installs the latest gradio matching requirements.txt).
    app.launch(theme=DARK_THEME, css=CUSTOM_CSS)
