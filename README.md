# 🧘 Dr. Calm — State-of-the-Art AI Stress Relief

[![Vision Agents](https://img.shields.io/badge/Framework-Vision--Agents-blueviolet)](https://github.com/GetStream/vision-agents)
[![Gemini 2.0](https://img.shields.io/badge/Model-Gemini--2.0--Flash-blue)](https://aistudio.google.com/)
[![Stream Video](https://img.shields.io/badge/Infrastructure-Stream--Video-orange)](https://getstream.io/video/)

**Dr. Calm** is a cutting-edge, **Native Real-time AI Therapist** engineered for the next generation of mental health support. Built on the revolutionary **Vision Agents** framework, it provides an immersive, low-latency sanctuary for immediate stress intervention.

Unlike traditional chatbots, Dr. Calm joins you in a live video environment, utilizing **Gemini 2.0 Flash's multimodal capabilities** to listen with deep empathy and guide you through scientifically-backed therapeutic protocols in real-time.

---

## ⚡ High-Octane Real-time Features

*   **Native Real-time Interaction:** Experience human-parity conversation latency. Dr. Calm doesn't just respond; it *interacts* with the rhythm of natural speech.
*   **Dynamic Stress Lifecycle Analytics:** Continuous monitoring of emotional state and stress levels (1-10), mapping your therapeutic journey from start to finish.
*   **Precision Interventions:** Scripted and AI-optimized guidance for high-impact exercises:
    *   **Box Breathing:** Tactical calm for acute anxiety.
    *   **5-4-3-2-1 Grounding:** Immediate sensory re-centering.
    *   **Guided Body Scan:** Deep physiological relaxation.
*   **Clinical-Grade Intelligence Reporting:** Post-session analytics that provide actionable lifestyle plans, growth strategies, and progress visualizations.
*   **Aesthetic Command Center:** A premium, dark-mode dashboard for seamless session orchestration and longitudinal progress tracking.

---

## 🏗️ The Architecture of Empathy

Dr. Calm is built to be modular, robust, and extensible:

- 🧠 **The Brain (`agent.py`):** Leverages the `vision-agents` plugins to orchestrate Gemini Live, Deepgram, and ElevenLabs into a singular therapeutic persona.
- 💾 **The Core (`stress_processor.py`):** A sophisticated state-machine that tracks session dynamics, exercise efficacy, and mood transitions.
- 📊 **The Visualization Hub (`dr_calm_stress_relief.py`):** An integrated FastAPI server powering a premium Chart.js dashboard for biofeedback simulation.
- 📜 **The Playbook (`therapist.md`):** Expert-level prompt engineering that ensures Dr. Calm maintains clinical boundaries while delivering professional-grade empathy.

---

## 🚀 Deployment in Seconds

### 1. The Essentials
- Python **3.13+**
- [**uv**](https://docs.astral.sh/uv/) — The ultra-fast Python package manager.

### 2. Strategic Setup
Configure your high-performance environment in a `.env` file:
```env
STREAM_API_KEY=your_key
STREAM_API_SECRET=your_secret
GEMINI_API_KEY=your_key
DEEPGRAM_API_KEY=your_key
ELEVENLABS_API_KEY=your_key

# Disable local CV if you prefer cloud-only logic
DISABLE_VIDEO_ANALYSIS=true
```

### 3. Ignite
```bash
# Sync enterprise-grade dependencies
uv sync

# Launch the unified server
uv run dr_calm_stress_relief.py serve
```

---

## �️ The Experience Protocol

1.  **Orchestration:** Access the dashboard at `http://127.0.0.1:8000`.
2.  **Deployment:** Synchronize with a `Call ID` and deploy Dr. Calm to your live session.
3.  **Engagement:** Engage in a native voice-to-voice session. Dr. Calm automatically logs your progress.
4.  **Intelligence:** Review the **Diagnostic Report** immediately after the session ends to get your personalized growth strategy.

---

## ⚖️ Hackathon Vision
Created for the **Vision Agents Hackathon**. Dr. Calm demonstrates the power of combining agentic workflows with native real-time multimodal models to solve real-world human problems.

---
*Disclaimer: Dr. Calm is an AI research project and is not a substitute for professional clinical therapy or crisis intervention. In case of emergency, please contact local emergency services or professional healthcare providers.*
