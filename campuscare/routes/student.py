import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from campuscare import db
from campuscare.models import Complaint, Department, Location, ComplaintHistory, Notification, Feedback, Assignment
from campuscare.utils import role_required, generate_complaint_code, compute_priority, log_history, notify

student_bp = Blueprint('student', __name__)

ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

@student_bp.route('/dashboard')
@login_required
@role_required('student')
def dashboard():
    my = Complaint.query.filter_by(user_id=current_user.id)
    total = my.count()
    open_count = my.filter(Complaint.status.notin_(['Resolved', 'Rejected'])).count()
    resolved = my.filter_by(status='Resolved').count()
    recent = my.order_by(Complaint.created_at.desc()).limit(5).all()
    unread = Notification.query.filter_by(user_id=current_user.id, is_read=False).order_by(Notification.created_at.desc()).limit(5).all()
    return render_template('student/dashboard.html', total=total, open_count=open_count, resolved=resolved, recent=recent, unread=unread)

@student_bp.route('/complaints')
@login_required
@role_required('student')
def complaints():
    q = Complaint.query.filter_by(user_id=current_user.id)
    status = request.args.get('status', '').strip()
    category = request.args.get('category', '').strip()
    search = request.args.get('q', '').strip()
    if status:
        q = q.filter_by(status=status)
    if category:
        q = q.filter(Complaint.category.ilike(f'%{category}%'))
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Complaint.complaint_code.ilike(like), Complaint.title.ilike(like)))
    items = q.order_by(Complaint.created_at.desc()).all()
    return render_template('student/complaints.html', complaints=items, status=status, category=category, q=search)

@student_bp.route('/complaints/new', methods=['GET', 'POST'])
@login_required
@role_required('student')
def new_complaint():
    departments = Department.query.order_by(Department.name).all()
    locations = Location.query.order_by(Location.building, Location.room).all()
    categories = ['Computer', 'Projector', 'Printer', 'Network', 'Internet', 'Lab Equipment', 'Electrical', 'Air Conditioner', 'Furniture', 'Other']
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        category = request.form.get('category', '').strip()
        department_id = request.form.get('department_id')
        location_id = request.form.get('location_id')
        description = request.form.get('description', '').strip()
        severity = request.form.get('severity', 'Medium')
        impact = request.form.get('impact', 'Medium')

        if not all([title, category, department_id, location_id, description]):
            flash('Please fill in all required fields.', 'danger')
            return render_template('student/new_complaint.html', departments=departments, locations=locations, categories=categories)

        image_path = None
        file = request.files.get('image')
        if file and file.filename:
            if not allowed_file(file.filename):
                flash('Invalid image type. Allowed: png, jpg, jpeg, gif, webp.', 'danger')
                return render_template('student/new_complaint.html', departments=departments, locations=locations, categories=categories)
            filename = secure_filename(file.filename)
            from datetime import datetime
            filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{filename}"
            save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            file.save(save_path)
            image_path = f"uploads/{filename}"

        complaint = Complaint(
            complaint_code=generate_complaint_code(),
            user_id=current_user.id,
            title=title,
            category=category,
            department_id=int(department_id),
            location_id=int(location_id),
            description=description,
            image_path=image_path,
            status='Submitted',
            severity=severity,
            impact=impact,
            priority=compute_priority(category, severity, impact)
        )
        db.session.add(complaint)
        db.session.flush()
        log_history(complaint.id, 'Submitted', 'Complaint submitted by user.', current_user.id)
        # notify admins
        admins = __import__('campuscare.models', fromlist=['User']).User.query.filter_by(role='admin', is_active=True).all()
        for a in admins:
            notify(a.id, f"New complaint {complaint.complaint_code}: {complaint.title}", complaint.id)
        db.session.commit()
        flash(f'Complaint submitted successfully. Your complaint ID is {complaint.complaint_code}.', 'success')
        return redirect(url_for('student.complaint_detail', complaint_id=complaint.id))

    return render_template('student/new_complaint.html', departments=departments, locations=locations, categories=categories)

@student_bp.route('/complaints/<int:complaint_id>')
@login_required
@role_required('student')
def complaint_detail(complaint_id):
    c = Complaint.query.filter_by(id=complaint_id, user_id=current_user.id).first_or_404()
    history = ComplaintHistory.query.filter_by(complaint_id=c.id).order_by(ComplaintHistory.created_at.desc()).all()
    assignment = c.assignments.order_by(Assignment.assigned_at.desc()).first()
    feedback = Feedback.query.filter_by(complaint_id=c.id).first()
    return render_template('student/complaint_detail.html', complaint=c, history=history, assignment=assignment, feedback=feedback)

@student_bp.route('/complaints/<int:complaint_id>/reopen', methods=['POST'])
@login_required
@role_required('student')
def reopen_complaint(complaint_id):
    c = Complaint.query.filter_by(id=complaint_id, user_id=current_user.id).first_or_404()
    if c.status != 'Resolved':
        flash('Only resolved complaints can be reopened.', 'warning')
        return redirect(url_for('student.complaint_detail', complaint_id=c.id))
    reason = request.form.get('reason', '').strip() or 'User reported issue not resolved.'
    c.status = 'Reopened'
    log_history(c.id, 'Reopened', reason, current_user.id)
    admins = __import__('campuscare.models', fromlist=['User']).User.query.filter_by(role='admin', is_active=True).all()
    for a in admins:
        notify(a.id, f"Complaint {c.complaint_code} was reopened by the user.", c.id)
    db.session.commit()
    flash('Complaint has been reopened.', 'info')
    return redirect(url_for('student.complaint_detail', complaint_id=c.id))

@student_bp.route('/complaints/<int:complaint_id>/feedback', methods=['POST'])
@login_required
@role_required('student')
def submit_feedback(complaint_id):
    c = Complaint.query.filter_by(id=complaint_id, user_id=current_user.id).first_or_404()
    if c.status != 'Resolved':
        flash('Feedback can be submitted only for resolved complaints.', 'warning')
        return redirect(url_for('student.complaint_detail', complaint_id=c.id))
    if Feedback.query.filter_by(complaint_id=c.id).first():
        flash('Feedback already submitted for this complaint.', 'info')
        return redirect(url_for('student.complaint_detail', complaint_id=c.id))
    try:
        rating = int(request.form.get('rating', 0))
    except ValueError:
        rating = 0
    comment = request.form.get('comment', '').strip()
    if rating < 1 or rating > 5:
        flash('Please provide a rating between 1 and 5.', 'danger')
        return redirect(url_for('student.complaint_detail', complaint_id=c.id))
    fb = Feedback(complaint_id=c.id, user_id=current_user.id, rating=rating, comment=comment)
    db.session.add(fb)
    log_history(c.id, 'Resolved', f'User submitted feedback (rating: {rating}/5).', current_user.id)
    db.session.commit()
    flash('Thank you for your feedback.', 'success')
    return redirect(url_for('student.complaint_detail', complaint_id=c.id))

@student_bp.route('/notifications')
@login_required
@role_required('student')
def notifications():
    items = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template('student/notifications.html', notifications=items)

@student_bp.route('/notifications/read-all', methods=['POST'])
@login_required
@role_required('student')
def read_all_notifications():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
    db.session.commit()
    flash('All notifications marked as read.', 'success')
    return redirect(url_for('student.notifications'))
