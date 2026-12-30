# QuickAttendance 📋

<div align="center">

<img src="src/assets/logo.png" alt="QuickAttendance Logo" width="120" />

### **Smart, Streamlined Classroom Attendance Management**
*An AI-ready attendance platform built with Streamlit and local SQLite.*

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40%2B-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Local_SQL-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Bcrypt](https://img.shields.io/badge/Security-Bcrypt_Hashing-4A90E2?style=for-the-badge)](https://github.com/pyca/bcrypt)
[![Status](https://img.shields.io/badge/Status-Active_Development-brightgreen?style=for-the-badge)](#)

[Overview](#-overview) •
[Features](#-key-features) •
[Architecture](#-system-architecture) •
[Tech Stack](#-technology-stack) •
[Installation](#-installation--quickstart) •
[Database](#-local-sql-database) •
[Security](#-security--privacy)

</div>

---

## 📌 Overview

**QuickAttendance** streamlines classroom roll-calls and attendance tracking. It provides dedicated dashboards for teachers and students, automated enrollment via unique 7-character join codes, subject management with per-student attendance summaries, and optional multimodal biometric verification (face & voice recognition).

---

## ✨ Key Features

### 👨‍🏫 Teacher Portal
- **Dashboard Overview:** Live metrics for total subjects, unique students, total enrollments, and sessions held.
- **Subject Management:**
  - Create subjects with auto-generated 7-character join codes, clear confirmation banners/toasts, and automatic form reset.
  - Prominent high-contrast **Subject Code**, **Join Code**, and **Section** badges on each card.
  - Safe **Delete** popover with confirmation (cascades enrollments, sessions, and attendance records).
- **Per-Student Attendance Visibility:** Subject cards and the **Records** tab display total students, sessions, present/total marks, average attendance %, and a per-student breakdown table alongside the session log.
- **Flexible Session Modes:**
  - ✍️ **Manual Checklist:** Per-student toggle with real-time saving.
  - 📷 **Face Recognition:** Identifies enrolled students against 128-dimensional facial embeddings.
  - 🎙️ **Voice Recognition:** Speaker identification using 256-dimensional voiceprint embeddings.

### 🎓 Student Portal
- **One-Click Enrollment:** Join classes using the teacher's subject join code.
- **Enrolled Classes:** Browse all enrolled courses and sections.
- **Attendance History:** Personal attendance records and session timestamps.
- **Consent-Driven Biometrics:** Capture via camera/microphone or upload photo/WAV samples for face and voice enrollment.

### 🌐 Companion Landing Site
- Lightweight Flask landing page in `landing/` with responsive CSS typography and a CTA link to the Streamlit app (`STREAMLIT_APP_URL`, defaulting to `http://localhost:8501`).

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph UI ["User Portals (Streamlit Frontend)"]
        H[Home Screen] -->|Teacher Login / Register| TP[Teacher Portal]
        H -->|Student Login / Register| SP[Student Portal]
    end

    subgraph Operations ["Classroom Operations"]
        TP -->|Create / Delete Subject| SC[Auto Join-Code Generator]
        TP -->|Start Session| ATT[Attendance Engine]
        SP -->|Enter Code| ENR[Course Enrollment]
        SP -->|Capture / Upload Sample| BIO[Biometric Enrollment]
    end

    subgraph Verification ["Biometric Pipelines (Optional)"]
        ATT -.->|Compare Embedding| FP[Face Pipeline: face_recognition]
        ATT -.->|Compare Embedding| VP[Voice Pipeline: Resemblyzer]
    end

    subgraph Storage ["Local SQL Backend (SQLite)"]
        DB[(data/quickattendance.db)]
        DB --- T_AUTH[teacher / students]
        DB --- T_SUB[subjects / subject_student]
        DB --- T_ATT[attendance_sessions / attendance]
    end

    Operations <--> DB
    Verification <--> DB
```

---

## 🛠️ Technology Stack

| Component | Technology | Description |
|---|---|---|
| **Frontend Framework** | [Streamlit](https://streamlit.io/) | Reactive web UI with custom styling |
| **Backend & Database** | [SQLite](https://www.sqlite.org/) | Local SQL database auto-initialized from `sql/schema.sql` |
| **Security & Hashing** | [Bcrypt](https://pypi.org/project/bcrypt/) | Salted password hashing |
| **Data & Imaging** | [Pandas](https://pandas.pydata.org/) & [Pillow](https://python-pillow.org/) | Attendance summaries, tables, and image handling |
| **Biometric ML (Optional)** | `face-recognition`, `resemblyzer`, `soundfile` | 128-d face and 256-d speaker embeddings |
| **Landing Site** | [Flask](https://palletsprojects.com/p/flask/) | Minimal companion landing site |

---

## 📂 Project Structure

```text
QuickAttendance/
├── .streamlit/
│   └── config.toml               # Streamlit theme and server config
├── landing/                      # Companion Flask landing page
│   ├── static/css/style.css
│   ├── templates/index.html
│   ├── app.py
│   └── requirements.txt
├── sql/
│   └── schema.sql                # SQLite schema definition
├── src/
│   ├── assets/                   # Logo & portal card graphics
│   ├── components/header.py      # Branded flex header
│   ├── database/
│   │   ├── config.py             # Local SQLite connection & schema auto-init
│   │   └── db.py                 # Parameterized queries & attendance summaries
│   ├── pipelines/
│   │   ├── face_pipeline.py      # Face embedding extraction & comparison
│   │   └── voice_pipeline.py     # Voice embedding extraction & cosine similarity
│   ├── screens/                  # home, auth, teacher, and student views
│   └── ui/base_layout.py         # Global theme & component CSS
├── .gitignore
├── app.py                        # Streamlit entry point
├── requirements.txt              # Core dependencies
├── requirements-ml.txt           # Optional ML dependencies
└── README.md
```

---

## ⚡ Installation & Quickstart

### Prerequisites
- **Python 3.10+**

### 1. Clone the Repository
```bash
git clone https://github.com/RajatBhardwaj2006/Quick-Attendance.git
cd Quick-Attendance
```

### 2. Set Up Virtual Environment

**Windows PowerShell:**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

---

## 🗄️ Local SQL Database

No external database server or API keys are required. On first run, `src/database/config.py` automatically creates `data/quickattendance.db` and applies `sql/schema.sql` (`PRAGMA foreign_keys = ON`, WAL mode):

- `teacher` & `students` accounts (with optional JSON `face_embedding` / `voice_embedding` columns on `students`)
- `subjects` & `subject_student` enrollments
- `attendance_sessions` & `attendance` records

Set the `QUICKATTENDANCE_DB_PATH` environment variable if you want to store the SQLite file elsewhere. `data/*.db` and `*.db*` files are ignored by `.gitignore` so personal records are never committed.

---

## 🚀 Running the Application

### Launch Streamlit Portal
```powershell
streamlit run app.py
```
Open `http://localhost:8501`.

### (Optional) Enable Face & Voice Recognition
```powershell
python -m pip install -r requirements-ml.txt
```
> [!NOTE]
> On Windows without Visual Studio Build Tools / CMake, install prebuilt wheels instead of compiling `dlib` and `webrtcvad` from source:
> ```powershell
> python -m pip install dlib-bin webrtcvad-wheels soundfile face_recognition_models librosa
> python -m pip install --no-deps face-recognition resemblyzer
> ```

### (Optional) Run Companion Landing Page
```powershell
python -m pip install -r landing/requirements.txt
python landing/app.py
```
Visit `http://localhost:5000`.

---

## 🔒 Security & Privacy

- **Local Storage Only:** No API keys, `.env` files, or cloud database credentials are required or committed.
- **Data Minimization:** Raw images and audio waveforms are not saved; only vector embeddings are stored when a student opts in.
- **Informed Consent:** Biometric enrollment tabs display explicit consent warnings.
- **Password Hashing:** Teacher and student passwords are stored as salted bcrypt hashes.

> [!IMPORTANT]
> Do not use real student biometric data until you have informed consent, secure storage, retention/deletion policies, and tested false-match/false-reject behavior.
