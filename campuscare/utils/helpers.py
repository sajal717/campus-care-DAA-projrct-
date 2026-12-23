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
    high_cats = ['electricity', 'network', 'internet', 'wifi', 'wi-fi', 'lab equipment', 'server', 'projector', 'electrical', 'ac', 'air conditioner', 'power', 'wiring']
    med_cats = ['computer', 'printer', 'plumbing', 'leak', 'water', 'furniture', 'door', 'civil']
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
    # Departments (idempotent)
    dept_names = ['Computer Science', 'Electrical Engineering', 'Business Administration', 'Library', 'Administration', 'Facilities & Maintenance']
    for name in dept_names:
        if not Department.query.filter_by(name=name).first():
            db.session.add(Department(name=name))
    db.session.commit()

    # Locations (idempotent, with coordinates for Dijkstra)
    loc_defs = [
        dict(building='Main Block', room='Lab 101', floor='1', x=0, y=0),
        dict(building='Main Block', room='Lab 102', floor='1', x=10, y=0),
        dict(building='Main Block', room='Office 201', floor='2', x=0, y=10),
        dict(building='Engineering Block', room='Lab 301', floor='3', x=30, y=0),
        dict(building='Engineering Block', room='Workshop 1', floor='1', x=40, y=5),
        dict(building='Library', room='IT Room', floor='1', x=15, y=25),
        dict(building='Admin Block', room='Server Room', floor='1', x=20, y=15),
        dict(building='Business Block', room='Room 110', floor='1', x=50, y=20),
        dict(building='Hostel Block', room='Maintenance Room', floor='G', x=60, y=10),
        dict(building='Hostel Block', room='Washroom Block A', floor='G', x=65, y=15),
    ]
    for ld in loc_defs:
        if not Location.query.filter_by(building=ld['building'], room=ld['room']).first():
            db.session.add(Location(**ld))
    db.session.commit()

    def _dept(name):
        return Department.query.filter_by(name=name).first()

    def _loc(building, room):
        return Location.query.filter_by(building=building, room=room).first()

    # Admin
    admin = User.query.filter_by(email='admin@campuscare.edu').first()
    if not admin:
        admin = User(name='Campus Admin', email='admin@campuscare.edu', role='admin', department_id=_dept('Administration').id, phone='0300-0000001')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()

    # Technicians (idempotent) - different specializations, locations, workloads
    tech_defs = [
        {
            'name': 'Ali Raza',
            'email': 'ali.tech@campuscare.edu',
            'skills': 'computer,network,internet,wifi,wi-fi,printer,server,software,it,lan',
            'dept': 'Computer Science',
            'building': 'Admin Block', 'room': 'Server Room',
            'hours': 8, 'workload': 2, 'phone': '0300-1111001'
        },
        {
            'name': 'Sara Khan',
            'email': 'sara.tech@campuscare.edu',
            'skills': 'projector,electrical,ac,air conditioner,hvac,wiring,lab equipment,power,lighting',
            'dept': 'Electrical Engineering',
            'building': 'Engineering Block', 'room': 'Workshop 1',
            'hours': 8, 'workload': 4, 'phone': '0300-1111002'
        },
        {
            'name': 'Usman Malik',
            'email': 'usman.tech@campuscare.edu',
            'skills': 'computer,network,internet,wifi,printer,server,it,software',
            'dept': 'Computer Science',
            'building': 'Library', 'room': 'IT Room',
            'hours': 6, 'workload': 1, 'phone': '0300-1111003'
        },
        {
            'name': 'Bilal Hussain',
            'email': 'bilal.tech@campuscare.edu',
            'skills': 'plumbing,leak,water,pipe,drainage,civil,furniture,door,carpentry,maintenance,woodwork',
            'dept': 'Facilities & Maintenance',
            'building': 'Hostel Block', 'room': 'Maintenance Room',
            'hours': 8, 'workload': 1, 'phone': '0300-1111004'
        },
        {
            'name': 'Hamza Tariq',
            'email': 'hamza.tech@campuscare.edu',
            'skills': 'electrical,ac,air conditioner,hvac,wiring,power,generator,ups,fan',
            'dept': 'Electrical Engineering',
            'building': 'Main Block', 'room': 'Office 201',
            'hours': 7, 'workload': 3, 'phone': '0300-1111005'
        },
    ]
    for t in tech_defs:
        u = User.query.filter_by(email=t['email']).first()
        if not u:
            dept = _dept(t['dept']) or _dept('Administration')
            u = User(name=t['name'], email=t['email'], role='technician', department_id=dept.id, phone=t.get('phone', ''))
            u.set_password('tech123')
            db.session.add(u)
            db.session.flush()
            loc = _loc(t['building'], t['room'])
            tech = Technician(
                user_id=u.id,
                skills=t['skills'],
                is_available=True,
                max_daily_hours=t['hours'],
                current_workload_hours=t['workload'],
                location_id=loc.id if loc else None
            )
            db.session.add(tech)
        else:
            # ensure technician profile exists (idempotent repair)
            if not u.technician_profile:
                loc = _loc(t['building'], t['room'])
                dept = _dept(t['dept']) or _dept('Administration')
                u.department_id = u.department_id or dept.id
                db.session.add(Technician(
                    user_id=u.id,
                    skills=t['skills'],
                    is_available=True,
                    max_daily_hours=t['hours'],
                    current_workload_hours=t.get('workload', 0),
                    location_id=loc.id if loc else None
                ))
    db.session.commit()

    # Sample student
    student = User.query.filter_by(email='student@campuscare.edu').first()
    if not student:
        student = User(name='Ayesha Noor', email='student@campuscare.edu', role='student', department_id=_dept('Computer Science').id, phone='0300-2222222')
        student.set_password('student123')
        db.session.add(student)
        db.session.commit()

    # Sample complaints (real DB records for algorithm lab)
    if Complaint.query.count() == 0:
        cs_dept = _dept('Computer Science')
        eng_dept = _dept('Electrical Engineering')
        fac_dept = _dept('Facilities & Maintenance') or _dept('Administration')
        loc1 = _loc('Main Block', 'Lab 101')
        loc2 = _loc('Engineering Block', 'Lab 301')
        loc3 = _loc('Library', 'IT Room')
        loc4 = _loc('Hostel Block', 'Washroom Block A')
        loc5 = _loc('Main Block', 'Office 201')
        samples = [
            dict(title='Projector not turning on', category='Projector', dept=cs_dept, loc=loc1, desc='The ceiling projector in Lab 101 does not power on. Class sessions are affected.', severity='High', impact='High', status='Submitted'),
            dict(title='PC not booting', category='Computer', dept=cs_dept, loc=loc1, desc='Computer #12 shows no display on boot.', severity='Medium', impact='Medium', status='Approved'),
            dict(title='Wi-Fi dropping frequently', category='Internet', dept=eng_dept, loc=loc2, desc='Internet connection drops every few minutes in Lab 301.', severity='High', impact='High', status='Submitted'),
            dict(title='Water leakage in washroom', category='Plumbing', dept=fac_dept, loc=loc4, desc='Pipe leaking near the sink causing water pooling on floor.', severity='High', impact='High', status='Submitted'),
            dict(title='AC not cooling', category='Air Conditioner', dept=eng_dept, loc=loc5, desc='Office AC runs but does not cool. Room becomes very hot.', severity='Medium', impact='High', status='Submitted'),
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
