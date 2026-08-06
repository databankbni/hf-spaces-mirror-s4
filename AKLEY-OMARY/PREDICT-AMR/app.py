import pickle
import pandas as pd
import numpy as np
import gradio as gr
import os

# ==============================================================================
# LOAD MODELS & REFERENCE DATA
# ==============================================================================
print("Loading Predictive Models...")

# 1. Load Local SPIDAAR Models
with open("Predictive_MDR_Model.pkl", "rb") as f:
    mdr_model = pickle.load(f)
with open("Predictive_MRSA_Model.pkl", "rb") as f:
    mrsa_model = pickle.load(f)
with open("Predictive_3GC-R_Model.pkl", "rb") as f:
    gcr_model = pickle.load(f)

# 2. Load Global ATLAS Models & Feature List
with open("Predictive_ATLAS_MDR_Model.pkl", "rb") as f:
    atlas_mdr_model = pickle.load(f)
with open("Predictive_ATLAS_MRSA_Model.pkl", "rb") as f:
    atlas_mrsa_model = pickle.load(f)
with open("Predictive_ATLAS_3GC-R_Model.pkl", "rb") as f:
    atlas_gcr_model = pickle.load(f)
with open("atlas_model_features.pkl", "rb") as f:
    atlas_features = pickle.load(f)

print("Loading Epidemiological & WHO Reference Data...")

# 3. Load Antibiograms
try:
    spidaar_antibiogram = pd.read_csv("antibiogram_overall.csv")
    spidaar_pathogens = sorted(list(spidaar_antibiogram['Pathogen'].unique()))
except Exception as e:
    print("Failed to load SPIDAAR antibiogram:", e)
    spidaar_pathogens = ["Escherichia Coli", "Klebsiella Pneumoniae", "Staphylococcus Aureus", "Pseudomonas Aeruginosa"]

try:
    atlas_antibiogram = pd.read_csv("atlas_antibiogram.csv")
    atlas_countries = sorted(list(atlas_antibiogram['Country'].unique()))
    atlas_pathogens = sorted(list(atlas_antibiogram['Pathogen'].unique()))
except Exception as e:
    print("Failed to load ATLAS antibiogram:", e)
    atlas_countries = ["United States", "Germany", "Kenya", "Ghana", "Uganda", "Malawi"]
    atlas_pathogens = ["Escherichia coli", "Klebsiella pneumoniae", "Staphylococcus aureus", "Pseudomonas aeruginosa"]

# Combine pathogen lists for Tab 2
all_pathogens = sorted(list(set(spidaar_pathogens + atlas_pathogens)))

# Load WHO AWaRe 2025 Classification
try:
    aware_df = pd.read_csv("who_aware_2025.csv")
    aware_lookup = dict(zip(aware_df['Antibiotic'].str.lower(), aware_df['Category']))
except Exception as e:
    print("Failed to load WHO AWaRe database:", e)
    aware_lookup = {}

def get_aware_badge(antibiotic_name):
    """Returns an HTML badge with WHO AWaRe classification and colour."""
    cat = aware_lookup.get(antibiotic_name.lower(), None)
    colors = {"Access": "#10b981", "Watch": "#f59e0b", "Reserve": "#ef4444"}
    if cat:
        col = colors.get(cat, "#6b7280")
        return (f'<span style="background:{col}20; color:{col}; border:1px solid {col}; '
                f'border-radius:4px; padding:2px 8px; font-size:13px; font-weight:600; '
                f'margin-left:8px;">WHO AWaRe: {cat}</span>')
    return ""

# ==============================================================================
# TAB 1 — DUAL-ENGINE EMPIRIC RISK STRATIFICATION
# ==============================================================================
def predict_clinical_risk(engine, country, age, gender, ward, specimen, los,
                          prior_surgery, prior_antibiotics, had_device, diabetes, hiv):
    
    # --- ENGINE 1: LOCAL SPIDAAR CLINICAL MODEL ---
    if "SPIDAAR" in engine:
        patient_features = {col: [0] for col in mdr_model.feature_names_in_}
        new_patient = pd.DataFrame(patient_features)

        new_patient['age_numeric'] = age
        new_patient['los_filled'] = los
        new_patient['prior_surgery'] = 1 if prior_surgery == "Yes" else 0
        new_patient['prior_antibiotics'] = 1 if prior_antibiotics == "Yes" else 0
        new_patient['had_device'] = 1 if had_device == "Yes" else 0
        new_patient['diabetes'] = 1 if diabetes == "Yes" else 0
        new_patient['hiv'] = 1 if hiv == "Yes" else 0
        
        # Wards mapping
        if f'gender_{gender}' in new_patient.columns: new_patient[f'gender_{gender}'] = 1
        if f'ward_name_{ward}' in new_patient.columns: new_patient[f'ward_name_{ward}'] = 1
        if f'specimen_type_{specimen}' in new_patient.columns: new_patient[f'specimen_type_{specimen}'] = 1

        prob_mdr  = mdr_model.predict_proba(new_patient)[0][1] * 100
        prob_mrsa = mrsa_model.predict_proba(new_patient)[0][1] * 100
        prob_gcr  = gcr_model.predict_proba(new_patient)[0][1] * 100
        
        engine_label = "Local Clinical Engine (SPIDAAR Cohort - East & West Africa)"
        ref_text = "PREDICT-AMR SPIDAAR Clinical Database (Kenya, Ghana, Uganda, Malawi)"
        
    # --- ENGINE 2: GLOBAL ATLAS SURVEILLANCE MODEL ---
    else:
        patient_features = {col: [0] for col in atlas_features}
        new_patient = pd.DataFrame(patient_features)
        
        new_patient['Year'] = 2024
        
        # Map Country dummy
        if f'Country_{country}' in new_patient.columns:
            new_patient[f'Country_{country}'] = 1
            
        # Map Gender dummy
        if f'gender_clean_{gender}' in new_patient.columns:
            new_patient[f'gender_clean_{gender}'] = 1
            
        # Map Age Group dummy
        if age <= 17:
            age_group = "0 - 17"
        elif age <= 30:
            age_group = "18 - 30"
        elif age <= 60:
            age_group = "31 - 60"
        else:
            age_group = "61+"
            
        if f'age_group_clean_{age_group}' in new_patient.columns:
            new_patient[f'age_group_clean_{age_group}'] = 1
            
        # Map Ward dummy
        if f'ward_clean_{ward}' in new_patient.columns:
            new_patient[f'ward_clean_{ward}'] = 1
            
        # Map Specimen dummy
        if f'specimen_clean_{specimen}' in new_patient.columns:
            new_patient[f'specimen_clean_{specimen}'] = 1
            
        prob_mdr  = atlas_mdr_model.predict_proba(new_patient)[0][1] * 100
        prob_mrsa = atlas_mrsa_model.predict_proba(new_patient)[0][1] * 100
        prob_gcr  = atlas_gcr_model.predict_proba(new_patient)[0][1] * 100
        
        engine_label = f"Global Surveillance Engine (ATLAS Cohort - {country})"
        ref_text = f"ATLAS Global Antimicrobial Resistance Surveillance Database (N={country})"

    # --- GENERATE RISK CARDS ---
    def risk_card(prob, title, desc):
        if prob > 60:   color, label = "#ef4444", "HIGH RISK"
        elif prob > 30: color, label = "#f59e0b", "MODERATE RISK"
        else:           color, label = "#10b981", "LOW RISK"
        return f"""
        <div style="border-left:6px solid {color}; border-radius:12px; padding:20px;
                    margin-bottom:15px; box-shadow:0 4px 10px rgba(0,0,0,0.05); background:#ffffff;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <h3 style="color:{color}; margin:0; font-size:18px; font-weight:700;">{label} — {title}</h3>
                <span style="font-size:24px; font-weight:800; color:{color};">{prob:.1f}%</span>
            </div>
            <p style="font-size:14px; margin:8px 0 0 0; color:#4b5563; line-height:1.5;">{desc}</p>
        </div>"""

    mdr_desc  = "Probability of infection with an organism resistant to ≥3 antimicrobial classes. Requires contact precautions."
    mrsa_desc = "Probability of Methicillin-Resistant Staphylococcus aureus infection. Add glycopeptide coverage if high."
    gcr_desc  = "Probability of 3rd-generation cephalosporin resistance (ESBL phenotype). Avoid standard cephalosporins."

    html = f"""
    <div style="margin-bottom: 20px;">
        <span style="background:rgba(15,36,96,0.1); font-size:12px; font-weight:700; 
                     padding:4px 10px; border-radius:12px; text-transform:uppercase; letter-spacing:0.5px;">
            Active Engine: {engine_label}
        </span>
    </div>
    """
    html += risk_card(prob_mdr,  "Multi-Drug Resistance (MDR)", mdr_desc)
    html += risk_card(prob_mrsa, "MRSA", mrsa_desc)
    html += risk_card(prob_gcr,  "3rd-Gen Cephalosporin Resistance (3GC-R)", gcr_desc)

    # --- CLINICAL DIRECTIVES ---
    directives = []

    if prob_mdr > 60:
        directives.append("<strong>[ALERT — HIGH MDR RISK]</strong> Initiate empiric broad-spectrum therapy with a Carbapenem or a Carbapenem-sparing agent. Enforce isolation precautions.")
    if prob_mrsa > 50:
        directives.append("<strong>[ALERT — HIGH MRSA RISK]</strong> Standard beta-lactams are highly likely to fail. Add <strong>Vancomycin</strong> or <strong>Linezolid</strong> empirically.")
    if prob_gcr > 50:
        directives.append("<strong>[ALERT — HIGH 3GC-R RISK]</strong> Ceftriaxone or Ceftazidime should be avoided. Use Piperacillin-Tazobactam or Meropenem instead.")

    # Empiric drug selection with WHO AWaRe badge
    if prob_mrsa > 45:
        drug, drug_key = "Vancomycin", "Vancomycin"
        rationale = "Targeted Gram-positive coverage covering MRSA drivers."
    elif prob_gcr > 50 or prob_mdr > 50:
        drug, drug_key = "Meropenem or Piperacillin-Tazobactam", "Meropenem"
        rationale = "Broad Gram-negative coverage bypassing ESBL/3GC-R mechanisms."
    
    threshold = 50
    if prob_mdr > threshold:
        directives.append(f"<span style='color:#dc2626; font-size:12px; font-weight:800; padding-right:8px;'>[ALERT &mdash; HIGH MDR RISK]</span> <span style='font-size:14px;'>{mdr_desc}</span>")
    if prob_mrsa > threshold:
        directives.append(f"<span style='color:#dc2626; font-size:12px; font-weight:800; padding-right:8px;'>[ALERT &mdash; HIGH MRSA RISK]</span> <span style='font-size:14px;'>{mrsa_desc}</span>")
    if prob_gcr > threshold:
        directives.append(f"<span style='color:#dc2626; font-size:12px; font-weight:800; padding-right:8px;'>[ALERT &mdash; HIGH 3GC-R RISK]</span> <span style='font-size:14px;'>{gcr_desc}</span>")
        
    if prob_mdr <= 40 and prob_mrsa <= 40 and prob_gcr <= 40:
        directives.append(f"<span style='color:#10b981; font-size:12px; font-weight:800; padding-right:8px;'>[LOW RISK PROFILE]</span> <span style='font-size:14px;'>Standard empiric therapy protocols may be followed.</span>")
        
    directives.append(f"<span style='color:#3b82f6; font-size:12px; font-weight:800; padding-right:8px;'>[EMPIRIC THERAPY RECOMMENDATION]</span> <span style='font-size:14px;'>Prioritize <span style='font-weight:700;'>Meropenem</span> or <span style='font-weight:700;'>Piperacillin-Tazobactam</span></span> <span style='background:#f59e0b; color:white; padding:2px 6px; border-radius:4px; font-size:11px; font-weight:700; margin-left:6px;'>WHO AWaRe: Watch</span><br><span style='font-size:12px; display:block; margin-top:4px; opacity:0.8;'>Rationale: Broad Gram-negative coverage bypassing ESBL/3GC-R mechanisms.</span>")
    directives.append(f"<span style='font-size:11px; opacity:0.6;'>Reference: WHO AWaRe Classification 2025; {ref_text}</span>")

    items = "".join(f"<li style='margin-bottom:12px;'>{d}</li>" for d in directives)
    html += f"""
    <div style="border:2px solid #3b82f6; border-radius:12px;
                padding:20px 25px; margin-top:20px; background:rgba(59,130,246,0.05);">
        <h3 style="margin:0 0 15px 0; font-size:18px; font-weight:800;
                   border-bottom:2px solid rgba(59,130,246,0.2); padding-bottom:10px; text-transform:uppercase;">
            Clinical Decision Support Directives
        </h3>
        <ul style="text-align:left; margin:0; padding-left:20px; line-height:1.8; font-size:14px;">
            {items}
        </ul>
    </div>"""
    return html

# ==============================================================================
# TAB 2 — GLOBAL-LOCAL HYBRID ANTIBIOGRAM EXPLORER
# ==============================================================================
def explore_hybrid_antibiogram(country, pathogen, empiric_class):
    # Standardize pathogen name for matching
    p_std = pathogen.lower().strip()
    
    # 1. Fetch SPIDAAR Local Cohort Data (Only if country is an African cohort country)
    spidaar_row = None
    is_cohort_country = country in ["Kenya", "Ghana", "Uganda", "Malawi"]
    
    if is_cohort_country:
        try:
            # Find matching pathogen in SPIDAAR
            for p in spidaar_antibiogram['Pathogen']:
                if p.lower().strip() in p_std or p_std in p.lower().strip():
                    spidaar_row = spidaar_antibiogram[spidaar_antibiogram['Pathogen'] == p].iloc[0]
                    break
        except:
            pass

    # 2. Fetch ATLAS National Surveillance Data
    atlas_row = None
    try:
        # Find matching pathogen and country in ATLAS
        country_group = atlas_antibiogram[atlas_antibiogram['Country'] == country]
        for p in country_group['Pathogen']:
            if p.lower().strip() in p_std or p_std in p.lower().strip():
                atlas_row = country_group[country_group['Pathogen'] == p].iloc[0]
                break
    except Exception as e:
        print("Error fetching ATLAS data:", e)

    if atlas_row is None and spidaar_row is None:
        return f"<div style='padding:20px; color:#ef4444; font-weight:bold;'>Error: Pathogen <em>{pathogen}</em> not found in selected database.</div>"

    # Map antibiotic class to columns
    # SPIDAAR maps: 'mdr', 'mrsa', 'c3r'
    # ATLAS maps: 'MDR (Resistance %)', 'MRSA (Resistance %)', '3GC-R (Resistance %)'
    class_name = ""
    sp_val = np.nan
    at_val = np.nan

    if "3rd Gen" in empiric_class:
        class_name = "3rd-Gen Cephalosporin Resistance (3GC-R)"
        if spidaar_row is not None: sp_val = spidaar_row.get('3GC-R (Resistance %)', spidaar_row.get('c3r', np.nan) * 100)
        if atlas_row is not None: at_val = atlas_row.get('3GC-R (Resistance %)', np.nan)
    elif "Methicillin" in empiric_class:
        class_name = "Methicillin Resistance (MRSA)"
        if spidaar_row is not None: sp_val = spidaar_row.get('MRSA (Resistance %)', spidaar_row.get('mrsa', np.nan) * 100)
        if atlas_row is not None: at_val = atlas_row.get('MRSA (Resistance %)', np.nan)
    else:
        class_name = "Multi-Drug Resistance (MDR)"
        if spidaar_row is not None: sp_val = spidaar_row.get('MDR (Resistance %)', spidaar_row.get('mdr', np.nan) * 100)
        if atlas_row is not None: at_val = atlas_row.get('MDR (Resistance %)', np.nan)

    # Clean display values
    sp_str = f"{sp_val:.1f}%" if pd.notna(sp_val) else "N/A"
    at_str = f"{at_val:.1f}%" if pd.notna(at_val) else "N/A"
    
    # Determine reference rates for recommendation engine
    ref_rate = at_val if pd.notna(at_val) else sp_val
    
    # --- COLOR SCHEME ---
    def get_color(val):
        if pd.isna(val): return "#6b7280"
        if val > 50: return "#ef4444"
        if val > 20: return "#f59e0b"
        return "#10b981"

    # --- COMPARISON LAYOUT ---
    comparison_html = f"""
    <div style="margin-bottom: 25px;">
        <h3 style="margin:0 0 5px 0; font-size:15px; font-weight:700; text-transform:uppercase; letter-spacing:0.5px;">
            Comparative Resistance Antibiogram
        </h3>
        <p style="margin:0; font-size:13px; opacity:0.8;">
            Comparing Local Clinical Cohort (SPIDAAR) and National Surveillance (ATLAS) for <strong>{class_name}</strong> in <strong>{country}</strong>.
        </p>
    </div>
    
    <div style="display: flex; gap: 15px; flex-wrap: wrap;">
        <!-- Card 1: Local Clinical (SPIDAAR) -->
        <div style="flex: 1; min-width: 260px; border: 1px solid rgba(128,128,128,0.2); border-radius: 12px; padding: 20px;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.02); position:relative;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:12px; font-weight:700; padding:2px 8px; border-radius:10px; opacity:0.6;">SPIDAAR Cohort</span>
                <span style="font-size:24px; font-weight:800;">{sp_str}</span>
            </div>
            <h4 style="margin:5px 0; font-size:16px; font-weight:700;">Local Clinical Cohort</h4>
            <p style="margin:5px 0 0 0; font-size:12px; opacity:0.7; line-height:1.5;">
                Patient-level clinical isolate database from East & West Africa. Represents direct local hospital data.
            </p>
        </div>
    """
    
    # Global ATLAS Card
    comparison_html += f"""
        <!-- Card 2: National Database (ATLAS) -->
        <div style="flex: 1; min-width: 260px; border: 1px solid rgba(128,128,128,0.2); border-radius: 12px; padding: 20px;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.02); position:relative;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:12px; font-weight:700; padding:2px 8px; border-radius:10px; opacity:0.6;">ATLAS Surveillance</span>
                <span style="font-size:24px; font-weight:800;">{at_str}</span>
            </div>
            <h4 style="margin:5px 0; font-size:16px; font-weight:700;">{country} National Database</h4>
            <p style="margin:5px 0 0 0; font-size:12px; opacity:0.7; line-height:1.5;">
                Official global AMR surveillance database. Reflects broad national epidemiological trends (N={atlas_row['Isolates Count'] if atlas_row is not None else 0}).
            </p>
        </div>
    </div>"""

    # --- THERAPY RECOMMENDATION LOGIC ---
    badge_emp = get_aware_badge(empiric_class)
    points = []
    
    if ref_rate > 30:
        color, alert = "#dc2626", "High Resistance Predicted"
        points.append(f"<strong style='color:#dc2626;'>[WARNING]</strong> Resistance rates are critically high ({ref_rate:.1f}%). <strong>Avoid {empiric_class}</strong> as empiric therapy; clinical failure is highly likely.")
        points.append(f"<strong style='color:#3b82f6;'>[TARGETED ESCALATION]</strong> Switch to a Carbapenem (e.g., Meropenem{get_aware_badge('Meropenem')}) or a broad Beta-lactam/Inhibitor (e.g., Piperacillin-Tazobactam{get_aware_badge('Piperacillin-Tazobactam')}).")
        points.append(f"<strong style='color:#f59e0b;'>[LABORATORY INTERVENTIONS]</strong> Perform immediate ESBL/Carbapenemase phenotypic verification (e.g., disc diffusion with inhibitors).")
    elif ref_rate > 15:
        color, alert = "#f59e0b", "Moderate Resistance Predicted"
        points.append(f"<strong style='color:#f59e0b;'>[ALERT]</strong> Elevated resistance rates observed ({ref_rate:.1f}%). Use caution when continuing {empiric_class}.")
        points.append(f"<strong style='color:#3b82f6;'>[MONITORING]</strong> De-escalate only if patient stabilizes clinically and isolate is confirmed susceptible in vitro.")
    else:
        color = "#10b981"
        alert = "Susceptible Profile Predicted"
        points.append(f"<strong style='color:#10b981;'>[CLEARANCE]</strong> Resistance is low ({ref_rate:.1f}%). {empiric_class}{badge_emp} remains a highly viable, effective therapeutic option.")
        points.append(f"<strong style='color:#3b82f6;'>[STEWARDSHIP]</strong> Continue current therapy. Avoid unnecessary escalation to broad-spectrum agents to preserve efficacy.")

    points.append(f"<span style='opacity:0.7; font-size:12px;'>References: WHO AWaRe Antibiotic Classification 2025; SPIDAAR Cohort Antibiogram; ATLAS Global Surveillance Database.</span>")
    
    items = "".join(f"<li style='margin-bottom:10px;'>{p}</li>" for p in points)
    
    html = f"""
    <div style="margin-top:20px;">
    <div style="border-left:6px solid {color}; border-radius:12px; padding:25px;
                box-shadow: 0 10px 25px rgba(0,0,0,0.03); border:1px solid rgba(128,128,128,0.1);">
        <h3 style="color:{color}; margin:0 0 10px 0; font-size:18px; font-weight:800; text-transform:uppercase;">{alert}</h3>
        <hr style="border:0; height:1px; background:rgba(128,128,128,0.2); margin-bottom:15px;">
        <h4 style="margin:0 0 10px 0; font-size:14px; font-weight:700;">Evidence-Based Directives:</h4>
        <ul style="text-align:left; margin:0; padding-left:20px; line-height:1.7; font-size:13px;">
            {items}
        </ul>
    </div>"""

    return comparison_html + html


# ==============================================================================
# GRADIO INTERFACE LAYOUT & STYLING
# ==============================================================================
css = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
body, .gradio-container { font-family: 'Inter', 'Segoe UI', sans-serif !important; }

.site-header {
    background: linear-gradient(135deg, #07163c 0%, #0f2460 50%, #1e5396 100%);
    padding: 40px 24px 32px;
    border-radius: 14px;
    text-align: center;
    margin-bottom: 12px;
    box-shadow: 0 8px 32px rgba(7,22,60,0.25);
}
.site-header h1 {
    margin-top: 15px;
    color: white !important;
}
.tabs > div > button {
    font-size: 18px !important;
    font-weight: 700 !important;
    padding: 15px 20px !important;
    color: #4b5563 !important;
    border-bottom: 3px solid transparent !important;
}
.tabs > div > button.selected {
    color: #2563eb !important;
    border-bottom: 3px solid #2563eb !important;
}
.panel {
    background: #ffffff !important;
}
.meta-badge {
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.2);
    color: white !important;
    padding: 4px 14px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.3px;
}

.custom-btn {
    transition: all 0.2s ease-in-out !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
    font-size: 15px !important;
    letter-spacing: 0.3px !important;
}
.custom-btn:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 20px rgba(30,127,196,0.3) !important;
}

.site-footer {
    text-align: center;
    padding: 25px;
    margin-top: 20px;
    font-size: 12px;
    opacity: 0.6;
    line-height: 1.8;
    border-top: 1px solid rgba(0,0,0,0.08);
}
"""

with gr.Blocks() as web_app:

    gr.HTML("""
    <div class="site-header">
    <h1>PREDICT-AMR Clinical AI System</h1>
    <p style="color: rgba(255,255,255,0.85);">AI-Powered Antimicrobial Resistance Prediction & Decision Support for Medical Teams</p>
    <div class="meta-row">
            <span class="meta-badge">1.01 Million Isolates</span>
            <span class="meta-badge">83 Countries</span>
            <span class="meta-badge">SPIDAAR Cohort</span>
            <span class="meta-badge">WHO AWaRe 2025</span>
            <span class="meta-badge">XGBoost &amp; Random Forest</span>
        </div>
    </div>
    """)

    with gr.Tabs():
        with gr.TabItem("MODULE 1: Empiric Risk Stratification"):
            gr.Markdown(
                "**Clinical Workflow:** Predict patient-specific resistance risk at admission, *prior* to culture results. "
                "Select either the **Local Clinical Model** (personalized with medical history) or the **Global Surveillance Model** (leveraging our 1.01 million-isolate database)."
            )
            with gr.Row():
                # Column 1: Engine Selection & Demographics
                with gr.Column(scale=1, variant="panel"):
                    gr.Markdown("### 1. Prediction Engine & Demographics")
                    engine_input = gr.Radio(
                        ["Local Clinical Model (SPIDAAR - East & West Africa)", 
                         "Global Surveillance Model (ATLAS - 83 Countries)"],
                        label="Active Prediction Engine",
                        value="Local Clinical Model (SPIDAAR - East & West Africa)"
                    )
                    country_input = gr.Dropdown(
                        choices=atlas_countries,
                        label="Patient Country (ATLAS Engine Only)",
                        value="Kenya",
                        visible=False  # Hidden by default, shown for ATLAS
                    )
                    age_input = gr.Slider(0, 100, step=1, label="Patient Age (Years)", value=45)
                    gender_input = gr.Radio(["Male", "Female", "Unknown"], label="Patient Gender", value="Male")

                # Column 2: Admission Details
                with gr.Column(scale=1, variant="panel"):
                    gr.Markdown("### 2. Admission Details")
                    ward_input = gr.Dropdown(
                        ["ICU", "Internal Medicine", "Surgery Wards", "Other Wards"],
                        label="Admission Ward", value="ICU"
                    )
                    specimen_input = gr.Dropdown(
                        ["Blood", "Urine", "Wound/Skin", "Tracheal Aspirate", "Pus", "Sputum", "Other"],
                        label="Specimen Culture Type", value="Blood"
                    )
                    los_input = gr.Slider(1, 100, step=1, label="Length of Stay (Days)", value=7)

                # Column 3: Clinical History (Disabled for ATLAS)
                with gr.Column(scale=1, variant="panel"):
                    gr.Markdown("### 3. Patient Clinical History (SPIDAAR Only)")
                    diabetes_input = gr.Radio(["Yes", "No"], label="History of Diabetes Mellitus", value="No")
                    hiv_input = gr.Radio(["Yes", "No"], label="HIV-Positive Status", value="No")
                    surgery_input = gr.Radio(["Yes", "No"], label="Prior Surgical Procedure", value="Yes")
                    antibiotics_input = gr.Radio(["Yes", "No"], label="Prior Antibiotic Exposure", value="Yes")
                    device_input = gr.Radio(["Yes", "No"], label="Invasive Device In Situ (e.g., Catheter/Ventilator)", value="No")

            # Dynamic Input Updates based on selected engine
            def update_ui_for_engine(selected_engine):
                is_spidaar = "SPIDAAR" in selected_engine
                return (
                    gr.update(visible=not is_spidaar),    # country dropdown visibility
                    gr.update(interactive=is_spidaar),   # diabetes interactivity
                    gr.update(interactive=is_spidaar),   # hiv interactivity
                    gr.update(interactive=is_spidaar),   # surgery interactivity
                    gr.update(interactive=is_spidaar),   # antibiotics interactivity
                    gr.update(interactive=is_spidaar),   # device interactivity
                    gr.update(interactive=is_spidaar)    # los interactivity
                )

            engine_input.change(
                fn=update_ui_for_engine,
                inputs=[engine_input],
                outputs=[country_input, diabetes_input, hiv_input, surgery_input, antibiotics_input, device_input, los_input]
            )

            predict_button = gr.Button("Execute Empiric Risk Stratification", variant="primary",
                                       size="lg", elem_classes="custom-btn")
            empiric_output = gr.HTML()

            predict_button.click(
                fn=predict_clinical_risk,
                inputs=[engine_input, country_input, age_input, gender_input, ward_input, specimen_input, los_input,
                        surgery_input, antibiotics_input, device_input, diabetes_input, hiv_input],
                outputs=empiric_output
            )

        with gr.TabItem("MODULE 2: Targeted Pathogen & Therapy Analysis"):
            gr.Markdown(
                "**Clinical Workflow:** Following positive culture and pathogen identification, query the surveillance databases. "
                "Compare local clinical rates (SPIDAAR) side-by-side with global national databases (ATLAS) to guide targeted prescription, cross-referenced with the **WHO AWaRe 2025** guidelines."
            )
            with gr.Row():
                with gr.Column(scale=1, variant="panel"):
                    gr.Markdown("### 1. Microbiological Identification")
                    country_dropdown = gr.Dropdown(
                        choices=atlas_countries, label="Select Reference Country / Region",
                        value="Kenya"
                    )
                    pathogen_dropdown = gr.Dropdown(
                        choices=all_pathogens, label="Identified Pathogen (Isolate)",
                        value="Escherichia coli"
                    )
                    antibiotic_dropdown = gr.Dropdown(
                        choices=[
                            "3rd Gen Cephalosporins (e.g., Ceftriaxone)",
                            "Beta-Lactams / Broad Spectrum (MDR Average)",
                            "Methicillin/Oxacillin (e.g., Flucloxacillin)"
                        ],
                        label="Target Antibiotic Class Under Consideration",
                        value="3rd Gen Cephalosporins (e.g., Ceftriaxone)"
                    )
                    guidance_button = gr.Button("Query Comparative Antibiogram", variant="primary",
                                                size="lg", elem_classes="custom-btn")

                with gr.Column(scale=2):
                    gr.Markdown("### 2. Comparative Surveillance & Clinical Guidance")
                    guidance_output = gr.HTML()

            guidance_button.click(
                fn=explore_hybrid_antibiogram,
                inputs=[country_dropdown, pathogen_dropdown, antibiotic_dropdown],
                outputs=guidance_output
            )

    gr.HTML("""
    <div class="site-footer">
        <strong>PREDICT-AMR Clinical AI System</strong><br>
        Developed by Akley, Alpha, and Fred
    </div>
    """)

if __name__ == "__main__":
    print("Starting the PREDICT-AMR Clinical Web Server...")
    web_app.launch(theme=gr.themes.Default(primary_hue="blue", secondary_hue="slate"), css=css)
