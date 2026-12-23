from campuscare import db
from datetime import datetime

class Department(db.Model):
    __tablename__ = 'departments'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)

class Location(db.Model):
    __tablename__ = 'locations'
    id = db.Column(db.Integer, primary_key=True)
    building = db.Column(db.String(120), nullable=False)
    room = db.Column(db.String(60), nullable=False)
    floor = db.Column(db.String(20))
    x = db.Column(db.Float, default=0.0)  # map coordinate for Dijkstra
    y = db.Column(db.Float, default=0.0)

    __table_args__ = (db.UniqueConstraint('building', 'room', name='uq_building_room'),)

    def label(self):
        return f"{self.building} - {self.room}"

class Technician(db.Model):
    __tablename__ = 'technicians'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    skills = db.Column(db.String(255), default='')  # comma-separated
    is_available = db.Column(db.Boolean, default=True)
    max_daily_hours = db.Column(db.Integer, default=8)
    current_workload_hours = db.Column(db.Integer, default=0)
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'))

    location = db.relationship('Location')
    assignments = db.relationship('Assignment', backref='technician', lazy='dynamic')

    def skill_list(self):
        return [s.strip().lower() for s in (self.skills or '').split(',') if s.strip()]

    @property
    def name(self):
        return self.user.name if self.user else 'Technician'

class Complaint(db.Model):
    __tablename__ = 'complaints'
    id = db.Column(db.Integer, primary_key=True)
    complaint_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255))
    status = db.Column(db.String(30), default='Submitted', index=True)
    priority = db.Column(db.String(20), default='Medium')  # Low, Medium, High, Critical
    severity = db.Column(db.String(20), default='Medium')
    impact = db.Column(db.String(20), default='Medium')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)

    user = db.relationship('User', backref='complaints')
    department = db.relationship('Department')
    location = db.relationship('Location')
    assignments = db.relationship('Assignment', backref='complaint', lazy='dynamic')
    history = db.relationship('ComplaintHistory', backref='complaint', lazy='dynamic', order_by='ComplaintHistory.created_at.desc()')
    feedback = db.relationship('Feedback', backref='complaint', uselist=False)

class Assignment(db.Model):
    __tablename__ = 'assignments'
    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=False)
    technician_id = db.Column(db.Integer, db.ForeignKey('technicians.id'), nullable=False)
    assigned_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.String(30), default='Assigned')  # Assigned, Accepted, Rejected, In Progress, Resolved
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    accepted_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    resolved_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    estimated_hours = db.Column(db.Integer, default=1)

    assigner = db.relationship('User')

class ComplaintHistory(db.Model):
    __tablename__ = 'complaint_history'
    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=False)
    status = db.Column(db.String(30), nullable=False)
    note = db.Column(db.String(255))
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    actor = db.relationship('User')

class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=True)
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='notifications')
    complaint = db.relationship('Complaint')

class ScheduleSlot(db.Model):
    __tablename__ = 'schedule_slots'
    id = db.Column(db.Integer, primary_key=True)
    technician_id = db.Column(db.Integer, db.ForeignKey('technicians.id'), nullable=False)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='Scheduled')  # Scheduled, Completed, Cancelled

    technician = db.relationship('Technician', backref='schedules')
    complaint = db.relationship('Complaint')

class Feedback(db.Model):
    __tablename__ = 'feedback'
    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(db.Integer, db.ForeignKey('complaints.id'), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User')
