# PG Hostel Room Allocation System

A simple, beginner-friendly web app built with **Python (Flask)** and **MySQL** to manage a PG / hostel — students, rooms, allocations, and payments.

---

## Features

| Page | What it does |
|------|-------------|
| Dashboard | Total students, available rooms, active allocations, pending payments |
| Students | Add / view / delete students |
| Rooms | Add rooms, track occupancy with a progress bar |
| Allocations | Allocate available rooms to students, end allocations |
| Payments | Add payment records, mark paid / pending |

---

## Local Setup

### 1. Clone / download the project

### 2. Create a virtual environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up MySQL
Either run the schema file:
```bash
mysql -u root -p < schema.sql
```
Or just start the app — `init_db()` creates all tables automatically on first run.

### 5. Configure environment variables
Copy `.env.example` to `.env` and fill in your MySQL credentials:
```
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=pg_hostel
SECRET_KEY=any_random_string
```

To load `.env` automatically, install python-dotenv:
```bash
pip install python-dotenv
```
Then add at the top of `app.py`:
```python
from dotenv import load_dotenv
load_dotenv()
```

### 6. Run the app
```bash
python app.py
```
Open http://localhost:5000

---

## Deploy to Railway

1. Push the project to a GitHub repo.
2. Create a new Railway project → **Deploy from GitHub repo**.
3. Add a **MySQL** plugin in Railway.
4. Set these environment variables in Railway dashboard:
   - `DB_HOST` — from Railway MySQL plugin
   - `DB_PORT` — usually `3306`
   - `DB_USER`
   - `DB_PASSWORD`
   - `DB_NAME`
   - `SECRET_KEY` — any random string
5. Railway uses the `Procfile` automatically: `web: python app.py`
6. Tables are created automatically on first request via `init_db()`.

---

## Project Structure

```
├── app.py              # Flask app — all routes and DB logic
├── schema.sql          # SQL to create the database manually
├── requirements.txt
├── Procfile            # For Railway deployment
├── .env.example        # Environment variable template
├── .gitignore
└── templates/
    ├── base.html       # Sidebar layout (Bootstrap 5)
    ├── dashboard.html
    ├── students.html
    ├── add_student.html
    ├── rooms.html
    ├── add_room.html
    ├── allocations.html
    ├── add_allocation.html
    ├── payments.html
    └── add_payment.html
```
