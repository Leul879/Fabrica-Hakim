# ⚙️ Nexus Oracle-MMS

<p align="center">
  <b>AI-Powered Industrial Maintenance Management System</b><br>
  <i>Empowering emerging markets to diagnose machinery, capture tribal knowledge, and reduce reliance on imported parts.</i>
</p>

---

## 🌍 The Problem
In industrial operations within emerging markets, millions of dollars in productivity are lost each year not just because of hardware failures, but because **institutional knowledge is lost when veteran workers retire**. Furthermore, waiting on imported replacement parts drains foreign currency reserves and extends downtime from days into weeks.

## 💡 The Solution
**Nexus Oracle-MMS** is an AI-driven fleet health and diagnostics platform designed specifically for the realities of industrial manufacturing. Built on **Google's Gemini 1.5 Flash**, the Oracle doesn't just read technical manuals—it listens to the machines and the veterans who operate them.

### ✨ Key Features

* **🗣️ Tribal Knowledge Capture**
  Veterans can log "Floor Secrets" (e.g., *"Valve 4 always runs hot at 50Hz"*). When diagnosing a machine, the Oracle dynamically weights this verified local context *higher* than generic technical manuals.
* **🎧 Project Tizita (The Memory of Machines)**
  Records the "healthy baseline song" of a machine. The Acoustic AI Stethoscope then compares live diagnostic audio against this memory to detect microscopic deviations, grinding, or rhythmic surges before catastrophic failure.
* **📷 Visual AI Diagnostics**
  Instantly identify part wear, misalignment, and leaks by pointing a camera at the machinery. 
* **🛠️ Forex-Free Bridge (Limp-Mode Generation)**
  When critical parts fail, the Oracle generates a **structured, text-based Limp-Mode Repair Plan**. This instructs technicians on how to safely bridge the machine for 14 days using locally available materials—saving thousands in national forex reserves.
* **🌱 ESG & Sustainability Tracking**
  Automatically calculates Energy Waste Avoided, CO2 Prevented, and MTTR impact on a real-time Fleet Manager Dashboard.

---

## 🏗️ Architecture & Tech Stack
* **Frontend/UI:** Streamlit (Custom Stealth-Industrial CSS Theme)
* **AI Engine:** Google Gemini 1.5 Flash (Multimodal Audio & Vision)
* **Persistence:** Local SQLite3 (Tracks incidents, telemetry, and tribal knowledge)
* **Data Processing:** Pandas, NumPy, PyPDF2 (for technical manual RAG)

---

## 🚀 Quickstart

### 1. Clone the repository
```bash
git clone https://github.com/yourusername/nexus-oracle-mMS.git
cd nexus-oracle-mMS
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure your API Key
Create a `.streamlit` folder and add a `secrets.toml` file with your Gemini API key:
```bash
mkdir .streamlit
echo 'GEMINI_API_KEY = "YOUR_API_KEY_HERE"' > .streamlit/secrets.toml
```

### 4. Run the Oracle
```bash
python -m streamlit run app.py
```

### 5. (Optional) Enable Demo Mode
Once the app launches, click the **"🚀 Enable Demo Mode"** button in the sidebar to populate the SQLite database with 5 veteran tribal secrets and a realistic incident timeline for your Manager Dashboard.

---

## 🛡️ License
Distributed under the MIT License. See `LICENSE` for more information.
