import gradio as gr

def calculate_impact(v, m, dt, A_cm2, sigma_flesh, sigma_bone, sigma_brick):
    # Convert Area from cm^2 to m^2
    A_m2 = A_cm2 / 10000.0
    
    # Avoid division by zero if inputs are dragged to absolute zero
    if dt <= 0 or A_m2 <= 0:
        return "### ⚠️ Error: Impact Duration and Area must be greater than zero."
        
    # 1. Calculate Force (N) = (m * v) / dt
    force = (m * v) / dt
    
    # 2. Calculate Stress (Pa) = F / A
    stress_pa = force / A_m2
    stress_mpa = stress_pa / 1_000_000.0
    
    # 3. Calculate Percentages
    p_flesh = (stress_mpa / sigma_flesh) * 100
    p_bone = (stress_mpa / sigma_bone) * 100
    b_brick = (stress_mpa / sigma_brick) * 100
    
    # Map out the states cleanly
    flesh_status = "🔴 TEARING/BURSTING!" if p_flesh >= 100 else ("🟡 SEVERE BRUISING" if p_flesh >= 50 else "🟢 SAFE")
    bone_status = "🔴 FRACTURE/BREAK!" if p_bone >= 100 else ("🟡 HAIRLINE CRACK RISK" if p_bone >= 50 else "🟢 SAFE")
    brick_status = "🔴 SHATTERED/CRACKED!" if b_brick >= 100 else ("🟡 SURFACE DAMAGE" if b_brick >= 50 else "🟢 INTACT")
    
    report = f"""
    ## 📊 Live Simulation Metrics
    * **Peak Impact Force:** {force:,.2f} Newtons
    * **Localized Stress:** {stress_mpa:,.3f} MPa
    
    ---
    
    ## 🛡️ Real-Time Damage Profiles
    
    ### 🩸 Flesh Layer (Skin & Muscle)
    * **Pain & Damage (P%):** **{p_flesh:.2f}%**
    * **Current State:** {flesh_status}
    
    ### 🦴 Skeletal Layer (Knuckle Bone)
    * **Pain & Damage (P%):** **{p_bone:.2f}%**
    * **Current State:** {bone_status}
    
    ### 🧱 Target Layer (Brick Wall)
    * **Breaking Failure (B%):** **{b_brick:.2f}%**
    * **Current State:** {brick_status}
    """
    return report

# GRADIO 6.0 FIX: Theme parameter removed from Blocks constructor
with gr.Blocks() as demo:
    gr.Markdown("# 🧱 FOV System Impact Space")
    gr.Markdown("A unified bounding-box workspace to dynamically scale and reverse-engineer kinetic collisions.")
    
    with gr.Row():
        # Left Side: Tidy Variable Groups
        with gr.Column(scale=1):
            
            with gr.Group():
                gr.Markdown("### 🏃‍♂️ Kinematics (The Motion)")
                v_input = gr.Slider(minimum=1.0, maximum=60.0, value=5.0, step=0.5, label="Fist Velocity (v) [m/s]")
                m_input = gr.Slider(minimum=0.5, maximum=30.0, value=2.0, step=0.5, label="Effective Impact Mass (m) [kg]")
                dt_input = gr.Slider(minimum=0.001, maximum=0.040, value=0.010, step=0.001, label="Impact Duration (Δt) [seconds] (Flesh Solidity)")
            
            gr.Markdown("---")
            
            with gr.Group():
                gr.Markdown("### 📐 Geometry & Materials (The Hand & Target)")
                A_input = gr.Slider(minimum=1.0, maximum=50.0, value=12.0, step=0.5, label="Contact Area (A) [cm²]")
                
                with gr.Accordion("⚙️ Material Yield Thresholds (MPa)", open=False):
                    flesh_limit = gr.Slider(minimum=0.5, maximum=10.0, value=2.5, step=0.1, label="Flesh Tear Limit [MPa]")
                    bone_limit = gr.Slider(minimum=50, maximum=200, value=100, step=5, label="Bone Fracture Limit [MPa]")
                    brick_limit = gr.Slider(minimum=5, maximum=100, value=20, step=5, label="Brick Break Limit [MPa]")

        # Right Side: Large, Clean Output Panel
        with gr.Column(scale=1):
            # GRADIO 6.0 FIX: Changed gr.Box() to gr.Group()
            with gr.Group():
                output_markdown = gr.Markdown("### Adjust sliders on the left to initialize calculations.")

    # List of all input elements for real-time calculation mapping
    all_inputs = [v_input, m_input, dt_input, A_input, flesh_limit, bone_limit, brick_limit]
    
    # Wire up every single input to trigger an instant recalculation when changed
    for input_element in all_inputs:
        input_element.change(fn=calculate_impact, inputs=all_inputs, outputs=output_markdown)
        
    # Run the math immediately on launch to display the initial 5 m/s state
    demo.load(fn=calculate_impact, inputs=all_inputs, outputs=output_markdown)

if __name__ == "__main__":
    # GRADIO 6.0 FIX: Theme parameter is now passed directly inside launch()
    demo.launch(theme=gr.themes.Soft())
