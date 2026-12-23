from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from campuscare import db
from campuscare.models import Complaint, User, Technician, Assignment, Department, Location, ComplaintHistory, Notification, Feedback
from campuscare.utils import role_required, log_history, notify
from campuscare.algorithms import recommend_technicians
from datetime import datetime

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/dashboard')
@login_required
@role_required('admin')
def dashboard():
    total = Complaint.query.count()
    pending = Complaint.query.filter(Complaint.status.in_(['Submitted', 'Under Review', 'Reopened'])).count()
    in_progress = Complaint.query.filter(Complaint.status.in_(['Assigned', 'Accepted', 'In Progress'])).count()
    resolved = Complaint.query.filter_by(status='Resolved').count()
    recent = Complaint.query.order_by(Complaint.created_at.desc()).limit(8).all()
    # analytics
    by_status = db.session.query(Complaint.status, db.func.count(Complaint.id)).group_by(Complaint.status).all()
    by_category = db.session.query(Complaint.category, db.func.count(Complaint.id)).group_by(Complaint.category).all()
    techs = Technician.query.all()
    return render_template('admin/dashboard.html', total=total, pending=pending, in_progress=in_progress, resolved=resolved,
                           recent=recent, by_status=by_status, by_category=by_category, techs=techs)

@admin_bp.route('/complaints')
@login_required
@role_required('admin')
def complaints():
    q = Complaint.query
    status = request.args.get('status', '').strip()
    category = request.args.get('category', '').strip()
    department_id = request.args.get('department_id', '').strip()
    search = request.args.get('q', '').strip()
    priority = request.args.get('priority', '').strip()
    if status:
        q = q.filter_by(status=status)
    if category:
        q = q.filter(Complaint.category.ilike(f'%{category}%'))
    if department_id:
        q = q.filter_by(department_id=int(department_id))
    if priority:
        q = q.filter_by(priority=priority)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Complaint.complaint_code.ilike(like), Complaint.title.ilike(like)))
    items = q.order_by(Complaint.created_at.desc()).all()
    departments = Department.query.order_by(Department.name).all()
    return render_template('admin/complaints.html', complaints=items, departments=departments,
                           status=status, category=category, department_id=department_id, q=search, priority=priority)

@admin_bp.route('/complaints/<int:complaint_id>')
@login_required
@role_required('admin')
def complaint_detail(complaint_id):
    c = Complaint.query.get_or_404(complaint_id)
    history = ComplaintHistory.query.filter_by(complaint_id=c.id).order_by(ComplaintHistory.created_at.desc()).all()
    techs = Technician.query.join(User).filter(User.is_active == True).all()
    locations = Location.query.all()
    recommendations = recommend_technicians(c, techs, locations)
    assignment = c.assignments.order_by(Assignment.assigned_at.desc()).first()
    feedback = Feedback.query.filter_by(complaint_id=c.id).first()
    return render_template('admin/complaint_detail.html', complaint=c, history=history, recommendations=recommendations, assignment=assignment, feedback=feedback)

@admin_bp.route('/complaints/<int:complaint_id>/review', methods=['POST'])
@login_required
@role_required('admin')
def review_complaint(complaint_id):
    c = Complaint.query.get_or_404(complaint_id)
    action = request.form.get('action')
    reason = request.form.get('reason', '').strip()
    if action == 'approve':
        if c.status not in ['Submitted', 'Under Review', 'Reopened']:
            flash('Only submitted/reopened complaints can be approved.', 'warning')
        else:
            c.status = 'Approved'
            log_history(c.id, 'Approved', reason or 'Complaint approved by admin.', current_user.id)
            notify(c.user_id, f"Your complaint {c.complaint_code} was approved.", c.id)
            db.session.commit()
            flash('Complaint approved.', 'success')
    elif action == 'reject':
        if c.status in ['Resolved', 'Rejected']:
            flash('This complaint cannot be rejected now.', 'warning')
        else:
            c.status = 'Rejected'
            log_history(c.id, 'Rejected', reason or 'Complaint rejected by admin.', current_user.id)
            notify(c.user_id, f"Your complaint {c.complaint_code} was rejected. Reason: {reason or 'N/A'}", c.id)
            db.session.commit()
            flash('Complaint rejected.', 'info')
    elif action == 'under_review':
        c.status = 'Under Review'
        log_history(c.id, 'Under Review', reason or 'Complaint is under review.', current_user.id)
        notify(c.user_id, f"Your complaint {c.complaint_code} is under review.", c.id)
        db.session.commit()
        flash('Complaint marked as under review.', 'info')
    else:
        flash('Invalid action.', 'danger')
    return redirect(url_for('admin.complaint_detail', complaint_id=c.id))

@admin_bp.route('/complaints/<int:complaint_id>/assign', methods=['POST'])
@login_required
@role_required('admin')
def assign_complaint(complaint_id):
    c = Complaint.query.get_or_404(complaint_id)
    technician_id = request.form.get('technician_id')
    est_hours = request.form.get('estimated_hours', '1')
    if c.status not in ['Approved', 'Reopened', 'Assigned', 'Submitted', 'Under Review']:
        flash('Complaint is not in an assignable state.', 'warning')
        return redirect(url_for('admin.complaint_detail', complaint_id=c.id))
    if not technician_id:
        flash('Please select a technician.', 'danger')
        return redirect(url_for('admin.complaint_detail', complaint_id=c.id))
    tech = Technician.query.get_or_404(int(technician_id))
    try:
        est_hours = max(1, min(8, int(est_hours)))
    except ValueError:
        est_hours = 1

    # deactivate previous active assignment if any
    prev = Assignment.query.filter_by(complaint_id=c.id).filter(Assignment.status.in_(['Assigned','Accepted','In Progress'])).all()
    for p in prev:
        p.status = 'Reassigned'  # internal
        # reduce workload of previous tech
        if p.technician:
            p.technician.current_workload_hours = max(0, (p.technician.current_workload_hours or 0) - (p.estimated_hours or 0))

    assignment = Assignment(
        complaint_id=c.id,
        technician_id=tech.id,
        assigned_by=current_user.id,
        status='Assigned',
        estimated_hours=est_hours
    )
    db.session.add(assignment)
    c.status = 'Assigned'
    tech.current_workload_hours = (tech.current_workload_hours or 0) + est_hours
    log_history(c.id, 'Assigned', f'Assigned to {tech.name} (est. {est_hours}h).', current_user.id)
    notify(c.user_id, f"Your complaint {c.complaint_code} was assigned to a technician.", c.id)
    notify(tech.user_id, f"New job assigned: {c.complaint_code} - {c.title}.", c.id)
    db.session.commit()
    flash(f'Complaint assigned to {tech.name}.', 'success')
    return redirect(url_for('admin.complaint_detail', complaint_id=c.id))

@admin_bp.route('/technicians')
@login_required
@role_required('admin')
def technicians():
    techs = Technician.query.join(User).order_by(User.name).all()
    locations = Location.query.order_by(Location.building, Location.room).all()
    return render_template('admin/technicians.html', technicians=techs, locations=locations)

@admin_bp.route('/technicians/add', methods=['POST'])
@login_required
@role_required('admin')
def add_technician():
    name = request.form.get('name','').strip()
    email = request.form.get('email','').strip().lower()
    password = request.form.get('password','').strip()
    skills = request.form.get('skills','').strip()
    location_id = request.form.get('location_id')
    max_hours = request.form.get('max_daily_hours', '8')
    if not all([name, email, password]):
        flash('Name, email, and password are required.', 'danger')
        return redirect(url_for('admin.technicians'))
    if User.query.filter_by(email=email).first():
        flash('Email already exists.', 'danger')
        return redirect(url_for('admin.technicians'))
    try:
        max_hours = max(1, min(12, int(max_hours)))
    except ValueError:
        max_hours = 8
    user = User(name=name, email=email, role='technician', phone=request.form.get('phone','').strip())
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    loc_id = int(location_id) if location_id else None
    tech = Technician(user_id=user.id, skills=skills, is_available=True, max_daily_hours=max_hours, current_workload_hours=0, location_id=loc_id)
    db.session.add(tech)
    db.session.commit()
    flash('Technician added successfully.', 'success')
    return redirect(url_for('admin.technicians'))

@admin_bp.route('/technicians/<int:tech_id>/toggle', methods=['POST'])
@login_required
@role_required('admin')
def toggle_technician(tech_id):
    tech = Technician.query.get_or_404(tech_id)
    tech.is_available = not tech.is_available
    db.session.commit()
    flash(f"{tech.name} availability updated.", 'success')
    return redirect(url_for('admin.technicians'))

@admin_bp.route('/departments', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def departments():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if name and not Department.query.filter_by(name=name).first():
            db.session.add(Department(name=name))
            db.session.commit()
            flash('Department added.', 'success')
        else:
            flash('Department name is empty or already exists.', 'warning')
        return redirect(url_for('admin.departments'))
    items = Department.query.order_by(Department.name).all()
    return render_template('admin/departments.html', departments=items)

@admin_bp.route('/locations', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def locations():
    if request.method == 'POST':
        building = request.form.get('building', '').strip()
        room = request.form.get('room', '').strip()
        floor = request.form.get('floor', '').strip()
        try:
            x = float(request.form.get('x', 0) or 0)
            y = float(request.form.get('y', 0) or 0)
        except ValueError:
            x, y = 0.0, 0.0
        if building and room:
            if not Location.query.filter_by(building=building, room=room).first():
                db.session.add(Location(building=building, room=room, floor=floor, x=x, y=y))
                db.session.commit()
                flash('Location added.', 'success')
            else:
                flash('Location already exists.', 'warning')
        else:
            flash('Building and room are required.', 'danger')
        return redirect(url_for('admin.locations'))
    items = Location.query.order_by(Location.building, Location.room).all()
    return render_template('admin/locations.html', locations=items)

@admin_bp.route('/analytics')
@login_required
@role_required('admin')
def analytics():
    by_status = db.session.query(Complaint.status, db.func.count(Complaint.id)).group_by(Complaint.status).all()
    by_category = db.session.query(Complaint.category, db.func.count(Complaint.id)).group_by(Complaint.category).order_by(db.func.count(Complaint.id).desc()).all()
    by_priority = db.session.query(Complaint.priority, db.func.count(Complaint.id)).group_by(Complaint.priority).all()
    by_dept = db.session.query(Department.name, db.func.count(Complaint.id)).join(Complaint, Complaint.department_id==Department.id).group_by(Department.name).all()
    avg_resolution = None
    resolved = Complaint.query.filter(Complaint.resolved_at.isnot(None)).all()
    if resolved:
        total_hours = sum([(c.resolved_at - c.created_at).total_seconds()/3600 for c in resolved])
        avg_resolution = round(total_hours / len(resolved), 2)
    feedbacks = Feedback.query.all()
    avg_rating = round(sum(f.rating for f in feedbacks)/len(feedbacks), 2) if feedbacks else None
    return render_template('admin/analytics.html', by_status=by_status, by_category=by_category, by_priority=by_priority,
                           by_dept=by_dept, avg_resolution=avg_resolution, avg_rating=avg_rating, feedback_count=len(feedbacks))

@admin_bp.route('/notifications')
@login_required
@role_required('admin')
def notifications():
    items = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template('admin/notifications.html', notifications=items)

@admin_bp.route('/notifications/read-all', methods=['POST'])
@login_required
@role_required('admin')
def read_all_notifications():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
    db.session.commit()
    flash('All notifications marked as read.', 'success')
    return redirect(url_for('admin.notifications'))


