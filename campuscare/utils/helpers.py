from campuscare import db
from campuscare.models import User, Department, Location, Technician, Complaint, ComplaintHistory
from datetime import datetime, timedelta
import random

def generate_complaint_code():
    import uuid
    return "CC-" + datetime.utcnow().strftime("%Y%m") + "-" + uuid.uuid4().hex[:6].upper()


def compute_priority(category, severity, impact):
    cat = (category or '').lower()
    sev = (severity or 'Medium').lower()
    imp = (impact or 'Medium').lower()
    score = 0
    # category weight
    high_cats = ['electricity', 'network', 'internet', 'lab equipment', 'server', 'projector']
    med_cats = ['computer', 'printer', 'ac', 'air conditioner']
    if any(c in cat for c in high_cats):
        score += 3
    elif any(c in cat for c in med_cats):
        score += 2
    else:
        score += 1
    # severity
    score += {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}.get(sev, 2)
    # impact
    score += {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}.get(imp, 2)
    if score >= 9:
        return 'Critical'
    if score >= 7:
        return 'High'
    if score >= 5:
        return 'Medium'
    return 'Low'


def log_history(complaint_id, status, note, actor_id=None):
    h = ComplaintHistory(complaint_id=complaint_id, status=status, note=note, actor_id=actor_id)
    db.session.add(h)
    return h


def notify(user_id, message, complaint_id=None):
    from campuscare.models import Notification
    n = Notification(user_id=user_id, message=message, complaint_id=complaint_id)
    db.session.add(n)
    return n


def seed_initial_data():
    # Departments
    if Department.query.count() == 0:
        depts = ['Computer Science', 'Electrical Engineering', 'Business Administration', 'Library', 'Administration']
        for name in depts:
            db.session.add(Department(name=name))
        db.session.commit()

    # Locations (with coordinates for Dijkstra)
    if Location.query.count() == 0:
        locs = [
            Location(building='Main Block', room='Lab 101', floor='1', x=0, y=0),
            Location(building='Main Block', room='Lab 102', floor='1', x=10, y=0),
            Location(building='Main Block', room='Office 201', floor='2', x=0, y=10),
            Location(building='Engineering Block', room='Lab 301', floor='3', x=30, y=0),
            Location(building='Engineering Block', room='Workshop 1', floor='1', x=40, y=5),
            Location(building='Library', room='IT Room', floor='1', x=15, y=25),
            Location(building='Admin Block', room='Server Room', floor='1', x=20, y=15),
            Location(building='Business Block', room='Room 110', floor='1', x=50, y=20),
        ]
        for l in locs:
            db.session.add(l)
        db.session.commit()

    # Admin
    admin = User.query.filter_by(email='admin@campuscare.edu').first()
    if not admin:
        admin = User(name='Campus Admin', email='admin@campuscare.edu', role='admin', department_id=Department.query.first().id, phone='0300-0000001')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()

    # Technicians
    tech_defs = [
        {'name': 'Ali Raza', 'email': 'ali.tech@campuscare.edu', 'skills': 'computer,printer,network,general', 'building': 'Main Block', 'room': 'Lab 101', 'hours': 8},
        {'name': 'Sara Khan', 'email': 'sara.tech@campuscare.edu', 'skills': 'projector,lab equipment,electrical,general', 'building': 'Engineering Block', 'room': 'Workshop 1', 'hours': 8},
        {'name': 'Usman Malik', 'email': 'usman.tech@campuscare.edu', 'skills': 'internet,network,server,computer,general', 'building': 'Admin Block', 'room': 'Server Room', 'hours': 6},
    ]
    for t in tech_defs:
        u = User.query.filter_by(email=t['email']).first()
        if not u:
            u = User(name=t['name'], email=t['email'], role='technician', department_id=Department.query.first().id, phone='0300-1111111')
            u.set_password('tech123')
            db.session.add(u)
            db.session.flush()
            loc = Location.query.filter_by(building=t['building'], room=t['room']).first()
            tech = Technician(user_id=u.id, skills=t['skills'], is_available=True, max_daily_hours=t['hours'], current_workload_hours=0, location_id=loc.id if loc else None)
            db.session.add(tech)
    db.session.commit()

    # Sample student
    student = User.query.filter_by(email='student@campuscare.edu').first()
    if not student:
        student = User(name='Ayesha Noor', email='student@campuscare.edu', role='student', department_id=Department.query.filter_by(name='Computer Science').first().id, phone='0300-2222222')
        student.set_password('student123')
        db.session.add(student)
        db.session.commit()

    # Sample complaints (real DB records for algorithm lab)
    if Complaint.query.count() == 0:
        cs_dept = Department.query.filter_by(name='Computer Science').first()
        eng_dept = Department.query.filter_by(name='Electrical Engineering').first()
        loc1 = Location.query.filter_by(building='Main Block', room='Lab 101').first()
        loc2 = Location.query.filter_by(building='Engineering Block', room='Lab 301').first()
        loc3 = Location.query.filter_by(building='Library', room='IT Room').first()
        samples = [
            dict(title='Projector not turning on', category='Projector', dept=cs_dept, loc=loc1, desc='The ceiling projector in Lab 101 does not power on. Class sessions are affected.', severity='High', impact='High', status='Submitted'),
            dict(title='PC not booting', category='Computer', dept=cs_dept, loc=loc1, desc='Computer #12 shows no display on boot.', severity='Medium', impact='Medium', status='Approved'),
            dict(title='Wi-Fi dropping frequently', category='Internet', dept=eng_dept, loc=loc2, desc='Internet connection drops every few minutes in Lab 301.', severity='High', impact='High', status='Submitted'),
            dict(title='Printer paper jam', category='Printer', dept=cs_dept, loc=loc3, desc='Library printer jams on every print job.', severity='Low', impact='Medium', status='Submitted'),
        ]
        for s in samples:
            c = Complaint(
                complaint_code=generate_complaint_code(),
                user_id=student.id,
                title=s['title'],
                category=s['category'],
                department_id=s['dept'].id,
                location_id=s['loc'].id,
                description=s['desc'],
                severity=s['severity'],
                impact=s['impact'],
                status=s['status'],
                priority=compute_priority(s['category'], s['severity'], s['impact'])
            )
            db.session.add(c)
            db.session.flush()
            log_history(c.id, s['status'], 'Complaint created.' if s['status']=='Submitted' else 'Complaint reviewed by admin.', student.id if s['status']=='Submitted' else admin.id)
            if s['status'] == 'Submitted':
                notify(admin.id, f"New complaint submitted: {c.complaint_code}", c.id)
        db.session.commit()
