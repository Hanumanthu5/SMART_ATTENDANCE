# 🎓 Smart Attendance System — Complete Setup Guide

## Project Structure

```
smart_attendance/
├── app.py                          ← Flask entry point
├── requirements.txt
├── .env                            ← Your config (edit this!)
├── backend/
│   ├── models.py                   ← SQLAlchemy DB models
│   ├── routes/
│   │   ├── auth.py                 ← Login/logout
│   │   ├── admin.py                ← Admin dashboard, student CRUD
│   │   ├── student.py              ← Student self-view
│   │   ├── scanner.py              ← Face recognition API
│   │   └── attendance.py           ← Reports
│   └── utils/
│       ├── face_utils.py           ← CNN face encoding/matching
│       ├── slot_utils.py           ← 6-slot definitions
│       ├── whatsapp.py             ← Twilio WhatsApp alerts
│       └── scheduler.py            ← Auto-finalize slots
└── frontend/
    ├── templates/
    │   ├── base.html
    │   ├── auth/login.html
    │   ├── admin/{dashboard,students,student_form,scanner,attendance,report}.html
    │   └── student/{dashboard,no_profile}.html
    └── static/
        ├── css/main.css
        ├── js/{main.js,scanner.js}
        └── uploads/               ← Student photos (auto-created)
```

---

## Step 1 — Prerequisites

Install these on your machine:

| Tool | Version | Download |
|------|---------|---------|
| Python | 3.10+ | python.org |
| CMake | latest | cmake.org (needed for dlib/face_recognition) |
| Visual C++ Build Tools | latest | On Windows: https://aka.ms/vs/17/release/vs_BuildTools.exe |
| Git | any | git-scm.com |

### On Ubuntu/Debian:
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv cmake build-essential \
    libboost-all-dev libopenblas-dev liblapack-dev libx11-dev
```

### On macOS:
```bash
brew install cmake boost
```

### On Windows:
1. Install CMake from cmake.org (add to PATH)
2. Install Visual C++ Build Tools
3. Install Python 3.10+ from python.org

---

## Step 2 — Create Virtual Environment

```bash
cd smart_attendance
python -m venv venv

# Activate:
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

---

## Step 3 — Install Dependencies

```bash
pip install --upgrade pip wheel setuptools

# Install dlib first (required by face_recognition):
pip install dlib

# Then install everything else:
pip install -r requirements.txt
```

> **If dlib fails on Windows:**
> Download pre-compiled wheel from: https://github.com/jloh02/dlib/releases
> Then: `pip install dlib-19.24.1-cp310-cp310-win_amd64.whl`

---

## Step 4 — Configure Environment

Edit `.env` file:

```env
SECRET_KEY=change-this-to-random-string-abc123xyz

# Keep SQLite for local dev:
DATABASE_URL=sqlite:///attendance.db

# Twilio (for WhatsApp alerts) — get from twilio.com/try-twilio:
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886

# First admin account:
ADMIN_EMAIL=admin@college.edu
ADMIN_PASSWORD=Admin@1234

# Face match sensitivity (0.4=strict, 0.6=lenient):
FACE_MATCH_THRESHOLD=0.5
```

---

## Step 5 — Run the Application

```bash
python app.py
```

Open browser: **http://localhost:5000**

---

## Step 6 — First Login

1. Go to **http://localhost:5000**
2. Select **Admin** tab
3. Login: `admin@college.edu` / `Admin@1234`

---

## Step 7 — Register Students

1. Click **Students** → **Register Student**
2. Fill in:
   - **Roll No**: `22BD1A0501`
   - **Full Name**: Student's name
   - **Class**: `CSE - A (III Year)`
   - **Student Mobile**: 10-digit number
   - **Father Mobile**: 10-digit (WhatsApp alerts go here)
   - **Photo**: Clear frontal face photo (JPG/PNG)
   - **Login Email + Password**: Optional (for student login)
3. Click **Register Student**

The system will:
- Extract 128-dimensional CNN face encoding from the photo
- Store it in the database
- Show ✓ CNN Enrolled in the student list

---

## Step 8 — Run Live Scanner

1. Click **Live Scanner** in navbar
2. Select the correct **Slot** and **Capture** index
3. Click **▶ Start Scanner**
4. Camera opens — face detection boxes appear with names
5. Each student needs **≥ 2 detections** in a slot to be marked **Present**
6. Click **⏹ Stop & Finalize** when slot ends
   - All undetected students → **Absent**
   - WhatsApp alerts sent to father's mobile

---

## Slot Schedule

| Slot | Time |
|------|------|
| Slot 1 | 09:40 – 10:40 |
| Slot 2 | 10:40 – 11:40 |
| Slot 3 | 11:40 – 12:40 |
| Slot 4 | 13:20 – 14:20 |
| Slot 5 | 14:20 – 15:20 |
| Slot 6 | 15:20 – 16:20 |

Each slot: **4 captures** at 0, 15, 30, 45 minutes.
Student present if detected in **≥ 2 captures**.

Auto-finalization runs via scheduler 5 minutes after each slot ends (Mon–Sat).

---

## WhatsApp Setup (Twilio)

1. Sign up at **twilio.com/try-twilio** (free trial)
2. Get Account SID & Auth Token from Console
3. Join WhatsApp Sandbox: send `join <code>` to +14155238886
4. Father's phone must also join sandbox (one-time setup)
5. Add credentials to `.env`

For production: Apply for WhatsApp Business API approval.

---

## Attendance Override

In **Attendance** page:
- Click the ✓/✕ button next to any student/slot
- Manually marked records show a **yellow outline**
- Changes are immediate — no page reload needed

---

## Reports & CSV Export

Go to **Reports** → filter by date range and class → click **⬇ Export CSV**

---

## Production Deployment (Optional)

```bash
# Use gunicorn + eventlet for production:
gunicorn --worker-class eventlet -w 1 app:app --bind 0.0.0.0:5000
```

For HTTPS / domain: use Nginx as reverse proxy.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `dlib` install fails | Install CMake & Visual C++ Build Tools first |
| Camera not opening | Allow browser camera permissions |
| Face not detected | Use a clear, well-lit frontal photo |
| WhatsApp not sending | Check Twilio credentials in `.env`; father must join sandbox |
| `No module named face_recognition` | Run `pip install face_recognition` inside venv |
| Port in use | Change port in `app.py`: `socketio.run(app, port=5001)` |

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3 + Flask + Flask-SocketIO |
| Face Recognition | `face_recognition` (dlib CNN — SSD + ResNet) |
| Database | SQLite (dev) / PostgreSQL (prod) via SQLAlchemy |
| Real-time | Socket.IO (eventlet) |
| Alerts | Twilio WhatsApp API |
| Scheduler | APScheduler |
| Frontend | Jinja2 templates + Vanilla JS |
| Webcam | MediaDevices API (browser) |
