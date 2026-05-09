import streamlit as st
import google.generativeai as genai
import PyPDF2
import pandas as pd
import numpy as np
import io
import datetime
from PIL import Image
import db

# ── Initialize DB ─────────────────────────────────────────────────────────────
db.init_db()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Nexus Oracle-MMS",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS Theme (Stealth-Industrial) ─────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Share+Tech+Mono&family=Inter:wght@300;400;600&display=swap');

:root {
  --bg-primary:   #121212; /* Charcoal */
  --bg-card:      #1e1e1e;
  --bg-card2:     #252525;
  --alert-red:    #FF4B4B;
  --sustain-green:#00FF41;
  --orange:       #ff6b00;
  --text-primary: #e8e8f0;
  --text-muted:   #888888;
  --border:       rgba(255,255,255,0.1);
}

html, body, [data-testid="stAppViewContainer"] {
  background: var(--bg-primary) !important;
  color: var(--text-primary) !important;
  font-family: 'Inter', sans-serif;
  border-top: 6px solid;
  border-image: linear-gradient(to right, #009A44 33%, #FED100 33% 66%, #EF3340 66%) 1;
}

[data-testid="stSidebar"] {
  background: #0d0d0d !important;
  border-right: 1px solid var(--border);
}

h1,h2,h3,h4,h5 { font-family: 'Orbitron', monospace; color: var(--text-primary); }

.nexus-title {
  font-family: 'Orbitron', monospace;
  font-size: 2.2rem;
  font-weight: 900;
  color: #fff;
  letter-spacing: 3px;
  text-shadow: 0 0 10px rgba(255,255,255,0.2);
}

.metric-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 15px;
  text-align: center;
}
.metric-card.green-glow {
    border-color: rgba(0, 255, 65, 0.4);
    box-shadow: 0 0 10px rgba(0, 255, 65, 0.1);
}
.metric-value {
  font-family: 'Orbitron', monospace;
  font-size: 1.8rem;
  font-weight: 700;
}
.metric-label {
  font-size: 0.75rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 1px;
  margin-top: 4px;
}

.box-panel {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 10px;
}

.lockdown-btn > button {
  background: #FF4B4B !important;
  color: #fff !important;
  font-family: 'Orbitron', monospace !important;
  font-weight: 900 !important;
  border: 2px solid #8B0000 !important;
  box-shadow: 0 0 15px rgba(255, 75, 75, 0.5) !important;
}

.stButton > button {
  font-family: 'Orbitron', monospace;
  background-color: var(--bg-card2);
  color: var(--text-primary);
  border: 1px solid var(--border);
}
.stButton > button:hover {
  border-color: var(--orange);
  color: var(--orange);
}

[data-testid="stTabs"] [role="tab"] {
  font-family: 'Orbitron', monospace;
  font-size: 0.9rem;
  color: var(--text-muted) !important;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
  color: var(--orange) !important;
  border-bottom: 2px solid var(--orange) !important;
}

.stTextInput input, .stTextArea textarea, .stSelectbox select {
  background: var(--bg-card2) !important;
  border: 1px solid var(--border) !important;
  color: var(--text-primary) !important;
}
</style>
""", unsafe_allow_html=True)

# ── Session state defaults ────────────────────────────────────────────────────
defaults = {
    "api_key": "",
    "manual_text": "",
    "last_diagnosis": None,
    "last_incident_id": None,
    "lockdown_active": False,
    "healthy_baseline_audio": None,
}

if "GEMINI_API_KEY" in st.secrets:
    defaults["api_key"] = st.secrets["GEMINI_API_KEY"]

for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ── Helpers ───────────────────────────────────────────────────────────────────
def parse_pdf(uploaded_file) -> str:
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.read()))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    except Exception as e:
        return f"PDF parse error: {e}"

def parse_response(text: str) -> dict:
    result = {
        "diagnosis": "Unable to parse response.",
        "urgency": "Medium",
        "energy_waste": "N/A",
        "co2_prevented": "N/A",
        "leakage_avoided": "N/A",
        "health_deviation": "N/A",
        "steps": [],
        "line_status": "CONTINUE RUNNING",
        "reason": "",
        "raw": text,
    }
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("DIAGNOSIS:"):
            result["diagnosis"] = line[10:].strip()
        elif line.startswith("URGENCY:"):
            u = line[8:].strip()
            result["urgency"] = u if u in ("Critical", "High", "Medium", "Low") else "Medium"
        elif line.startswith("ENERGY_WASTE:"):
            result["energy_waste"] = line[13:].strip()
        elif line.startswith("CO2_PREVENTED:"):
            result["co2_prevented"] = line[14:].strip()
        elif line.startswith("LEAKAGE_AVOIDED:"):
            result["leakage_avoided"] = line[16:].strip()
        elif line.startswith("HEALTH_DEVIATION:"):
            result["health_deviation"] = line[17:].strip()
        elif line.startswith("REPAIR_STEPS:"):
            result["steps"] = [s.strip() for s in line[13:].split("|")]
        elif line.startswith("LINE_STATUS:"):
            result["line_status"] = line[12:].strip()
        elif line.startswith("REASON:"):
            result["reason"] = line[7:].strip()
    return result

def generate_limp_mode_plan(api_key: str, part_name: str) -> str:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash")
    prompt = f"Based on the identified broken part/issue '{part_name}', provide a structured text-based temporary fix. This fix must allow the machine to run safely in 'Limp Mode' for 14 days without requiring an imported replacement part, using locally available or easily fabricated materials. Output a clear, concise set of steps."
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"Blueprint Error: {e}"

def run_gemini(api_key: str, input_dict: dict, prompt_type: str, manual_text: str, tribal_knowledge: list, baseline_dict: dict = None) -> dict:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash")

    tk_text = ""
    if tribal_knowledge:
        tk_text = "TRIBAL KNOWLEDGE (FLOOR SECRETS) - HIGHEST PRIORITY:\n"
        for t in tribal_knowledge:
            tk_text += f"- Machine: {t['machine']} - Tip: {t['tip']} (Logged at {t['timestamp']})\n"
            
    manual_ctx = f"\nTECHNICAL MANUAL EXCERPT:\n{manual_text[:3000]}" if manual_text else ""
    
    system = (
        "You are the Nexus Oracle-MMS Factory Controller. "
        "Diagnose the issue based on the input provided.\n"
        "CRITICAL INSTRUCTION: Check the TRIBAL KNOWLEDGE FIRST. If a worker note applies, prioritize it over the generic manual.\n"
        f"{tk_text}\n"
        f"{manual_ctx}\n\n"
        "Always respond in this EXACT format (no markdown headers):\n\n"
        "DIAGNOSIS: <detailed diagnosis sentence>\n"
        "URGENCY: <Critical|High|Medium|Low>\n"
        "ENERGY_WASTE: <percentage e.g. 15-20%>\n"
        "CO2_PREVENTED: <amount e.g. 12kg/day>\n"
        "LEAKAGE_AVOIDED: <description e.g. Water/Oil Leakage Avoided>\n"
        "HEALTH_DEVIATION: <percentage e.g. 15% - if comparing audio>\n"
        "REPAIR_STEPS: <numbered steps separated by | character>\n"
        "LINE_STATUS: <STOP LINE|CONTINUE RUNNING>\n"
        "REASON: <one sentence explaining line status decision>"
    )

    if prompt_type == "audio":
        prompt = system + "\n\nAnalyze this machine sound. Listen for grinding, rhythmic surges, or high-frequency friction that suggests bearing failure or misalignment. Compare this to the 'healthy' baseline described in the manual, and if provided, directly compare it with the healthy baseline audio to determine HEALTH_DEVIATION."
    elif prompt_type == "text":
        prompt = system + "\n\nAnalyze the provided tribal knowledge text."
    else:
        prompt = system + "\n\nAnalyze the equipment in the image and respond."

    # Send the request
    contents = [prompt, input_dict]
    if baseline_dict:
        contents.append(baseline_dict)
    response = model.generate_content(contents)
    return parse_response(response.text)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<p class="nexus-title" style="font-size:1.8rem;">⚙ NEXUS<br>ORACLE-MMS</p>', unsafe_allow_html=True)
    st.markdown("---")
    
    api_key = st.text_input("🔑 Gemini API Key", type="password", value=st.session_state.api_key)
    if api_key:
        st.session_state.api_key = api_key
        st.success("API Key loaded")
        
    st.markdown("---")
    if st.button("🚀 Enable Demo Mode"):
        db.seed_demo_data()
        st.success("Demo data loaded!")
        st.rerun()

    st.markdown("---")
    uploaded_pdf = st.file_uploader("📄 Upload PDF Manual", type=["pdf"])
    if uploaded_pdf:
        with st.spinner("Parsing manual..."):
            st.session_state.manual_text = parse_pdf(uploaded_pdf)
        st.success("Manual context loaded.")

# ── Main Header ───────────────────────────────────────────────────────────────
st.markdown('<h1 class="nexus-title" style="text-align:center;">⚙ NEXUS ORACLE-MMS</h1>', unsafe_allow_html=True)

if st.session_state.lockdown_active:
    st.error("🚨 SAFETY LOCKDOWN ACTIVE 🚨 - Critical failure detected. All lines halted.")
    if st.button("RESET SYSTEM LOCKDOWN"):
        st.session_state.lockdown_active = False
        st.rerun()
    st.stop()

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_worker, tab_manager = st.tabs(["🔧 WORKER VIEW (Inspector)", "📊 MANAGER VIEW (Fleet Health)"])

MACHINES = ["Compressor A", "Boiler Unit 2", "Lathe #3", "Hydraulic Press #1", "Conveyor Belt B", "General"]

with tab_worker:
    w1, w2, w3 = st.tabs(["📷 Visual Scan", "🎧 Project Tizita: The Memory of Machines", "🗣️ Tribal Secrets"])
    
    # Visual Scan
    with w1:
        st.markdown("### 📷 Visual Scan")
        v_machine = st.selectbox("Select Machine", MACHINES, key="v_mach")
        cam = st.camera_input("Point camera at equipment")
        uploaded_img = st.file_uploader("Or upload equipment photo", type=["jpg","jpeg","png"])
        
        target_img = cam or uploaded_img
        if target_img and st.button("⚡ VISUAL DIAGNOSIS"):
            if not st.session_state.api_key:
                st.error("API Key required.")
            else:
                with st.spinner("Analyzing image..."):
                    img = Image.open(target_img)
                    img_bytes = io.BytesIO()
                    img.save(img_bytes, format="JPEG")
                    img_data = {"mime_type": "image/jpeg", "data": img_bytes.getvalue()}
                    try:
                        tk = db.get_all_tribal_tips()
                        res = run_gemini(st.session_state.api_key, img_data, "image", st.session_state.manual_text, tk)
                        st.session_state.last_diagnosis = res
                        st.session_state.last_incident_id = db.save_incident("Visual", v_machine, res, 0, False)
                        if res["urgency"] == "Critical":
                            st.session_state.lockdown_active = True
                            st.rerun()
                    except Exception as e:
                        st.error(f"Error processing image: {e}")

    # Acoustic Check
    with w2:
        st.markdown("### 🎧 Project Tizita: The Memory of Machines")
        st.info("Record machine noise. The AI will listen for grinding, rhythmic surges, or high-frequency friction.")
        
        a_machine = st.selectbox("Select Machine", MACHINES, key="a_mach")
        baseline_in = st.audio_input("Record Healthy Baseline (The Machine's Song)")
        if baseline_in:
            st.session_state.healthy_baseline_audio = {"mime_type": "audio/wav", "data": baseline_in.read()}
            st.success("✅ Healthy baseline saved to Tizita Memory.")

        audio_in = st.audio_input("Record Diagnostic Machine Sound")
        if audio_in and st.button("⚡ ACOUSTIC DIAGNOSIS"):
            if not st.session_state.api_key:
                st.error("API Key required.")
            else:
                with st.spinner("Analyzing acoustic signature..."):
                    audio_data = {"mime_type": "audio/wav", "data": audio_in.read()}
                    try:
                        tk = db.get_all_tribal_tips()
                        res = run_gemini(st.session_state.api_key, audio_data, "audio", st.session_state.manual_text, tk, st.session_state.healthy_baseline_audio)
                        st.session_state.last_diagnosis = res
                        st.session_state.last_incident_id = db.save_incident("Acoustic", a_machine, res, 0, False)
                        if res["urgency"] == "Critical":
                            st.session_state.lockdown_active = True
                            st.rerun()
                    except Exception as e:
                        st.error(f"Error processing audio: {e}")

    # Tribal Secrets
    with w3:
        st.markdown("### 🗣️ Tribal Knowledge Capture")
        st.info("Add a 'Floor Secret' or tip about specific equipment. The AI will prioritize this over generic manuals.")
        
        t_machine = st.selectbox("Select Machine", MACHINES, key="t_mach")
        tip_text = st.text_area("Write veteran tip (e.g., 'Valve 4 runs hot at 50Hz')")
        tip_audio = st.audio_input("Or record your tip")
        
        if st.button("💾 SAVE FLOOR SECRET"):
            tip_str = tip_text.strip()
            if tip_audio and st.session_state.api_key:
                with st.spinner("Transcribing audio tip..."):
                    try:
                        genai.configure(api_key=st.session_state.api_key)
                        model = genai.GenerativeModel("gemini-1.5-flash")
                        audio_data = {"mime_type": "audio/wav", "data": tip_audio.read()}
                        prompt = "Transcribe this audio clip accurately. Only output the transcription without any extra text."
                        response = model.generate_content([prompt, audio_data])
                        tip_str = response.text.strip()
                    except Exception as e:
                        st.error(f"Audio transcription failed: {e}")
                        
            if tip_str:
                db.save_tribal_tip(tip_str, t_machine, "Worker")
                st.success("Tribal Knowledge saved! The Oracle will now consider this.")
            else:
                st.warning("Please provide text or audio.")
                
        tk_list = db.get_all_tribal_tips()
        if tk_list:
            st.markdown("#### Logged Secrets:")
            for t in tk_list:
                st.markdown(f"- **{t['machine']}**: *{t['tip']}* ({t['timestamp']})")

    # Diagnosis Results Box
    st.markdown("---")
    if st.session_state.last_diagnosis:
        d = st.session_state.last_diagnosis
        st.markdown(f"## 📋 DIAGNOSIS RESULTS")
        
        dc1, dc2 = st.columns([2, 1])
        with dc1:
            st.markdown(f"<div class='box-panel'>", unsafe_allow_html=True)
            u_color = "var(--alert-red)" if d['urgency'] in ('Critical','High') else "var(--orange)" if d['urgency'] == "Medium" else "var(--sustain-green)"
            st.markdown(f"<h3 style='color:{u_color};'>[{d['urgency'].upper()}] {d['diagnosis']}</h3>", unsafe_allow_html=True)
            st.markdown(f"**Action:** {d['line_status']} - {d['reason']}")
            
            st.markdown("**Steps to Repair:**")
            for i, s in enumerate(d['steps']):
                if s: st.write(f"{i+1}. {s}")
            st.markdown("</div>", unsafe_allow_html=True)
            
            if d['urgency'] in ('Critical', 'High'):
                st.markdown("### 🛠️ Forex-Free Bridge")
                if st.button("Generate Limp-Mode Repair Plan"):
                    with st.spinner("Designing temporary local fix..."):
                        plan = generate_limp_mode_plan(st.session_state.api_key, d['diagnosis'])
                        st.markdown(f"**Limp-Mode Text Blueprint**")
                        st.info(plan)
                        savings = np.random.randint(5, 51) * 1000
                        if st.session_state.last_incident_id is not None:
                            db.update_incident_forex(st.session_state.last_incident_id, savings, True)
                        st.success(f"Plan Generated! Avoided imported part. National Forex Savings: ${savings:,}")

            if d['urgency'] == 'Critical':
                st.markdown("<div class='lockdown-btn'>", unsafe_allow_html=True)
                if st.button("🚨 INITIATE SAFETY LOCKDOWN 🚨"):
                    st.session_state.lockdown_active = True
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)
                
        with dc2:
            st.markdown("### 🌱 Sustainability & ESG Tracker")
            st.markdown("<div class='box-panel metric-card green-glow'>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-value' style='color:var(--sustain-green);'>{d.get('energy_waste', 'N/A')}</div>", unsafe_allow_html=True)
            st.markdown("<div class='metric-label'>Energy Waste Avoided</div>", unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

            if d.get('health_deviation') and d['health_deviation'] != 'N/A':
                st.markdown("<div class='box-panel metric-card' style='border-color:var(--orange); box-shadow: 0 0 10px rgba(255, 107, 0, 0.2);'>", unsafe_allow_html=True)
                st.markdown(f"<div class='metric-value' style='color:var(--orange);'>{d['health_deviation']}</div>", unsafe_allow_html=True)
                st.markdown("<div class='metric-label'>Health Deviation</div>", unsafe_allow_html=True)
                st.markdown("</div>", unsafe_allow_html=True)

            st.markdown("<div class='box-panel metric-card green-glow'>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-value' style='color:var(--sustain-green);'>{d.get('co2_prevented', 'N/A')}</div>", unsafe_allow_html=True)
            st.markdown("<div class='metric-label'>CO2 Prevented</div>", unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

            st.markdown("<div class='box-panel metric-card green-glow'>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-value' style='color:var(--sustain-green);font-size:1.2rem;'>{d.get('leakage_avoided', 'N/A')}</div>", unsafe_allow_html=True)
            st.markdown("<div class='metric-label'>Leakage Avoided</div>", unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)


with tab_manager:
    st.markdown("## 📊 Fleet Health Dashboard")
    
    stats = db.get_stats()
    total_logs = stats["total_diagnoses"]
    critical_count = stats["critical_count"]
    forex_savings = stats["forex_savings"]
    limp_mode_active = stats["limp_mode_deployments"] > 0
    tk_count = stats["tribal_knowledge_count"]
    
    base_mttr = 120
    if tk_count > 0:
        base_mttr = max(30, base_mttr - tk_count * 15)
        
    m1, m2, m3, m4 = st.columns(4)
    m1.markdown(
        f"<div class='metric-card'>"
        f"<div class='metric-value'>{total_logs}</div>"
        f"<div class='metric-label'>Total Diagnoses</div>"
        f"</div>", unsafe_allow_html=True
    )
    m2.markdown(
        f"<div class='metric-card'>"
        f"<div class='metric-value' style='color:var(--alert-red);'>{critical_count}</div>"
        f"<div class='metric-label'>Critical Incidents</div>"
        f"</div>", unsafe_allow_html=True
    )
    m3.markdown(
        f"<div class='metric-card'>"
        f"<div class='metric-value' style='color:var(--sustain-green);'>{base_mttr} min</div>"
        f"<div class='metric-label'>Estimated MTTR</div>"
        f"</div>", unsafe_allow_html=True
    )
    m4.markdown(
        f"<div class='metric-card' style='border-color: #FED100; box-shadow: 0 0 10px rgba(254, 209, 0, 0.2);'>"
        f"<div class='metric-value' style='color:#FED100;'>${forex_savings:,}</div>"
        f"<div class='metric-label'>National Forex Savings</div>"
        f"</div>", unsafe_allow_html=True
    )
    
    lm_status = "🟡 ACTIVE - Local Fixes Deployed" if limp_mode_active else "🟢 NORMAL - No Temporary Fixes"
    st.markdown(f"**Fleet Limp-Mode Status:** {lm_status}")
    
    incidents = db.get_all_incidents()
    if incidents:
        st.markdown("### Incident Timeline")
        df = pd.DataFrame(incidents)
        df['logged_at'] = pd.to_datetime(df['logged_at'])
        df = df.set_index('logged_at')
        daily_incidents = df.resample('D').size()
        if not daily_incidents.empty:
            st.bar_chart(daily_incidents)
    
    st.markdown("### Recent Incident Log")
    if not incidents:
        st.info("No incidents logged yet.")
    else:
        for log in incidents:
            urgency = log['urgency']
            color = "red" if urgency in ("Critical", "High") else "orange" if urgency == "Medium" else "green"
            st.markdown(f"**[{log['logged_at']}] {log['scan_type']} Check - {log['machine']}** - <span style='color:{color};'>[{urgency}]</span> {log['diagnosis']}", unsafe_allow_html=True)
            st.markdown(f"*CO2 Avoided: {log['co2_prevented']} | Forex Savings: ${log['forex_savings']:,}*")
            st.divider()
