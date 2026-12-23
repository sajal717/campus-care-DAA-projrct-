# CampusCare – Smart Campus Complaint Management System

CampusCare is a Flask + MySQL web application for managing campus maintenance complaints. It supports three roles (Student/Teacher, Admin, Technician) and includes three DAA algorithms integrated into real workflows.

## Features
- Role-based portals: Student, Admin, Technician
- Complaint submission with image upload, unique complaint IDs, tracking, notifications, reopen & feedback
- Admin review/approve/reject, technician assignment, department/location management, analytics
- Technician job workflow: accept/reject/start/notes/resolve, route view, repair scheduling with conflict prevention
- DAA Algorithm Lab (real data):
  - **Dijkstra's Algorithm**: shortest route between locations + technician recommendation (skill, distance, workload)
  - **Activity Selection (Greedy)**: selects max non-overlapping repair jobs / detects conflicts
  - **0/1 Knapsack (DP)**: optimizes repair tasks within available technician hours by priority value

## Tech Stack
- Python, Flask, Flask-SQLAlchemy, Flask-Login
- MySQL (via PyMySQL) — SQLite fallback for local quick run
- HTML, CSS, Bootstrap 5, JavaScript
- Pytest

## Project Structure
`	ext
CampusCare/
  app.py
  config.py
  requirements.txt
  .env.example
  database/
    schema.sql
  campuscare/
    __init__.py
    algorithms/        # Dijkstra, Activity Selection, Knapsack
    models/            # SQLAlchemy models
    routes/            # auth, student, admin, technician, algorithm lab
    utils/             # helpers, decorators, seeding
  templates/
  static/
  tests/
`

## Setup (Windows / PowerShell)

1. **Create and activate venv (optional but recommended)**
`powershell
cd "C:\Users\Sajjal Sheraz\CampusCare"
python -m venv venv
.\venv\Scripts\Activate.ps1
`

2. **Install dependencies**
`powershell
pip install -r requirements.txt
`

3. **Configure environment**
`powershell
Copy-Item .env.example .env
`
Edit .env:
- For MySQL (required for full deployment):
  `env
  DATABASE_URL=mysql+pymysql://root:yourpassword@localhost:3306/campuscare_db
  SECRET_KEY=your-secret-key
  `
- For quick local run without MySQL server, keep SQLite:
  `env
  DATABASE_URL=sqlite:///campuscare.db
  `

4. **Create MySQL database (MySQL option)**
`sql
SOURCE database/schema.sql;
`
Or run the script in MySQL Workbench / CLI. The app also auto-creates tables on first run.

5. **Run the application**
`powershell
python app.py
`
Open: http://127.0.0.1:5000

## Demo Accounts (seeded automatically)
- **Admin:** admin@campuscare.edu / admin123
- **Student:** student@campuscare.edu / student123
- **Technician (IT/Networking, Admin Block/Server Room, workload 2h):** ali.tech@campuscare.edu / tech123
- **Technician (IT/Networking, Library/IT Room, workload 1h):** usman.tech@campuscare.edu / tech123
- **Technician (Electrical/HVAC, Engineering Block/Workshop 1, workload 4h):** sara.tech@campuscare.edu / tech123
- **Technician (Electrical/HVAC, Main Block/Office 201, workload 3h):** hamza.tech@campuscare.edu / tech123
- **Technician (Plumbing/Civil, Hostel Block/Maintenance Room, workload 1h):** bilal.tech@campuscare.edu / tech123

## Workflow
1. Student submits complaint (gets unique ID like CC-YYYYMM-XXXXXX).
2. Admin reviews and approves/rejects.
3. System recommends technicians (Dijkstra distance + skill match + workload).
4. Admin assigns technician.
5. Technician accepts/rejects, starts work, adds notes, resolves.
6. Student gets notification, confirms with feedback or reopens.

## DAA Algorithms (Real Integration)
- campuscare/algorithms/dijkstra.py — builds graph from locations table, computes shortest path, ranks technicians.
- campuscare/algorithms/activity_selection.py — greedy non-overlapping job selection; also used for schedule conflict detection.
- campuscare/algorithms/knapsack.py — DP 0/1 knapsack for selecting repair tasks within available hours.

See **Algorithm Lab** in Admin/Technician portal for visual runs, results, and complexity.

## Tests
Run all tests:
`powershell
python -m pytest -v
`

The tests include algorithm unit tests (normal/empty/edge cases). The app was also smoke-tested end-to-end (login, complaint submission, approval, assignment, technician resolution, feedback).

## Notes
- Uploaded images are stored in static/uploads/.
- Use a separate MySQL database for testing/production as needed.
- Never commit real .env secrets.
