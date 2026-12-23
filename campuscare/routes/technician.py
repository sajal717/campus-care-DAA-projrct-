from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from campuscare import db
from campuscare.models import Complaint, Assignment, Technician, ComplaintHistory, Notification, Location, ScheduleSlot
from campuscare.utils import role_required, log_history, notify
from campuscare.algorithms import dijkstra, build_graph, activity_selection, detect_conflicts
from datetime import datetime, timedelta

technician_bp = Blueprint('technician', __name__)

def get_tech():
    return Technician.query.filter_by(user_id=current_user.id).first()

@technician_bp.route('/dashboard')
@login_required
@role_required('technician')
def dashboard():
    tech = get_tech()
    if not tech:
        flash('Technician profile not found.', 'danger')
        return render_template('technician/dashboard.html', tech=None, assignments=[], stats={})
    assignments = Assignment.query.filter_by(technician_id=tech.id).order_by(Assignment.assigned_at.desc()).all()
    active = [a for a in assignments if a.status in ['Assigned', 'Accepted', 'In Progress']]
    completed = [a for a in assignments if a.status == 'Resolved']
    stats = {'total': len(assignments), 'active': len(active), 'completed': len(completed)}
    return render_template('technician/dashboard.html', tech=tech, assignments=assignments[:8], stats=stats)

@technician_bp.route('/jobs')
@login_required
@role_required('technician')
def jobs():
    tech = get_tech()
    if not tech:
        flash('Technician profile not found.', 'danger')
        return redirect(url_for('technician.dashboard'))
    status = request.args.get('status', '').strip()
    q = Assignment.query.filter_by(technician_id=tech.id)
    if status:
        q = q.filter_by(status=status)
    items = q.order_by(Assignment.assigned_at.desc()).all()
    return render_template('technician/jobs.html', assignments=items, status=status, tech=tech)

@technician_bp.route('/jobs/<int:assignment_id>')
@login_required
@role_required('technician')
def job_detail(assignment_id):
    tech = get_tech()
    a = Assignment.query.filter_by(id=assignment_id, technician_id=tech.id).first_or_404()
    c = a.complaint
    # Route recommendation (Dijkstra)
    locations = Location.query.all()
    graph = build_graph(locations)
    start_loc = tech.location_id or c.location_id
    distance, path_ids = dijkstra(graph, start_loc, c.location_id)
    id_to_loc = {l.id: l for l in locations}
    path = [id_to_loc[i].label() for i in path_ids if i in id_to_loc]
    start_label = id_to_loc[start_loc].label() if start_loc in id_to_loc else 'Unknown'
    target_label = id_to_loc[c.location_id].label() if c.location_id in id_to_loc else 'Unknown'
    return render_template('technician/job_detail.html', assignment=a, complaint=c, distance=distance, path=path, start_label=start_label, target_label=target_label)

@technician_bp.route('/jobs/<int:assignment_id>/update', methods=['POST'])
@login_required
@role_required('technician')
def update_job(assignment_id):
    tech = get_tech()
    a = Assignment.query.filter_by(id=assignment_id, technician_id=tech.id).first_or_404()
    c = a.complaint
    action = request.form.get('action')
    note = request.form.get('note', '').strip()

    if action == 'accept':
        if a.status != 'Assigned':
            flash('This job cannot be accepted now.', 'warning')
        else:
            a.status = 'Accepted'
            a.accepted_at = datetime.utcnow()
            c.status = 'Accepted'
            log_history(c.id, 'Accepted', note or f'Technician {tech.name} accepted the job.', current_user.id)
            notify(c.user_id, f"Technician accepted your complaint {c.complaint_code}.", c.id)
            db.session.commit()
            flash('Job accepted.', 'success')
    elif action == 'reject':
        if a.status not in ['Assigned', 'Accepted']:
            flash('This job cannot be rejected now.', 'warning')
        else:
            a.status = 'Rejected'
            c.status = 'Approved'  # back to pool for reassignment
            tech.current_workload_hours = max(0, (tech.current_workload_hours or 0) - (a.estimated_hours or 0))
            log_history(c.id, 'Approved', note or f'Technician {tech.name} rejected the assignment. Needs reassignment.', current_user.id)
            # notify admins
            admins = __import__('campuscare.models', fromlist=['User']).User.query.filter_by(role='admin', is_active=True).all()
            for adm in admins:
                notify(adm.id, f"Technician rejected assignment for {c.complaint_code}. Please reassign.", c.id)
            db.session.commit()
            flash('Job rejected. Admin will reassign.', 'info')
    elif action == 'start':
        if a.status not in ['Accepted', 'Assigned']:
            flash('Accept the job before starting.', 'warning')
        else:
            a.status = 'In Progress'
            a.started_at = datetime.utcnow()
            c.status = 'In Progress'
            log_history(c.id, 'In Progress', note or f'Technician {tech.name} started working on the issue.', current_user.id)
            notify(c.user_id, f"Work started on your complaint {c.complaint_code}.", c.id)
            db.session.commit()
            flash('Job marked as in progress.', 'success')
    elif action == 'note':
        if note:
            a.notes = (a.notes + "\n" if a.notes else "") + f"[{datetime.utcnow().strftime('%Y-%m-%d %H:%M')}] {note}"
            log_history(c.id, c.status, f'Technician note: {note}', current_user.id)
            db.session.commit()
            flash('Note added.', 'success')
        else:
            flash('Note cannot be empty.', 'warning')
    elif action == 'resolve':
        if a.status not in ['In Progress', 'Accepted']:
            flash('Start the job before resolving.', 'warning')
        else:
            a.status = 'Resolved'
            a.resolved_at = datetime.utcnow()
            c.status = 'Resolved'
            c.resolved_at = datetime.utcnow()
            tech.current_workload_hours = max(0, (tech.current_workload_hours or 0) - (a.estimated_hours or 0))
            log_history(c.id, 'Resolved', note or f'Issue resolved by {tech.name}.', current_user.id)
            notify(c.user_id, f"Your complaint {c.complaint_code} was marked resolved. Please confirm.", c.id)
            db.session.commit()
            flash('Complaint marked as resolved.', 'success')
    else:
        flash('Invalid action.', 'danger')

    return redirect(url_for('technician.job_detail', assignment_id=a.id))

@technician_bp.route('/schedule', methods=['GET', 'POST'])
@login_required
@role_required('technician')
def schedule():
    tech = get_tech()
    if not tech:
        flash('Technician profile not found.', 'danger')
        return redirect(url_for('technician.dashboard'))

    # available jobs for scheduling (assigned/accepted/in progress)
    my_assignments = Assignment.query.filter_by(technician_id=tech.id).filter(Assignment.status.in_(['Assigned','Accepted','In Progress'])).all()

    if request.method == 'POST':
        complaint_id = request.form.get('complaint_id')
        start_time = request.form.get('start_time')
        end_time = request.form.get('end_time')
        if not all([complaint_id, start_time, end_time]):
            flash('All fields are required.', 'danger')
            return redirect(url_for('technician.schedule'))
        try:
            st = datetime.strptime(start_time, '%Y-%m-%dT%H:%M')
            et = datetime.strptime(end_time, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('Invalid date/time format.', 'danger')
            return redirect(url_for('technician.schedule'))

        # conflict detection using activity selection helper
        existing = ScheduleSlot.query.filter_by(technician_id=tech.id).filter(ScheduleSlot.status == 'Scheduled').all()
        conflict, msg = detect_conflicts(existing, st, et)
        if conflict:
            flash(f'Cannot schedule: {msg}', 'danger')
            return redirect(url_for('technician.schedule'))

        # ensure complaint belongs to this technician
        a = Assignment.query.filter_by(technician_id=tech.id, complaint_id=int(complaint_id)).first()
        if not a:
            flash('Invalid complaint selection.', 'danger')
            return redirect(url_for('technician.schedule'))

        slot = ScheduleSlot(technician_id=tech.id, complaint_id=a.complaint_id, start_time=st, end_time=et, status='Scheduled')
        db.session.add(slot)
        log_history(a.complaint_id, a.complaint.status, f'Repair scheduled by {tech.name} for {st.strftime("%Y-%m-%d %H:%M")}.', current_user.id)
        db.session.commit()
        flash('Repair slot scheduled.', 'success')
        return redirect(url_for('technician.schedule'))

    slots = ScheduleSlot.query.filter_by(technician_id=tech.id).order_by(ScheduleSlot.start_time.asc()).all()
    # run activity selection on scheduled slots for visualization
    jobs_for_algo = []
    for s in slots:
        if s.status != 'Scheduled':
            continue
        jobs_for_algo.append({
            'id': s.id,
            'title': s.complaint.title if s.complaint else 'Job',
            'complaint_code': s.complaint.complaint_code if s.complaint else '',
            'start_time': s.start_time,
            'end_time': s.end_time
        })
    selection = activity_selection(jobs_for_algo) if jobs_for_algo else {'selected': [], 'rejected': [], 'selected_count': 0, 'rejected_count': 0, 'total': 0}
    return render_template('technician/schedule.html', tech=tech, slots=slots, assignments=my_assignments, selection=selection)

@technician_bp.route('/schedule/<int:slot_id>/complete', methods=['POST'])
@login_required
@role_required('technician')
def complete_slot(slot_id):
    tech = get_tech()
    slot = ScheduleSlot.query.filter_by(id=slot_id, technician_id=tech.id).first_or_404()
    slot.status = 'Completed'
    db.session.commit()
    flash('Schedule slot marked completed.', 'success')
    return redirect(url_for('technician.schedule'))

@technician_bp.route('/notifications')
@login_required
@role_required('technician')
def notifications():
    items = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template('technician/notifications.html', notifications=items)

@technician_bp.route('/notifications/read-all', methods=['POST'])
@login_required
@role_required('technician')
def read_all_notifications():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
    db.session.commit()
    flash('All notifications marked as read.', 'success')
    return redirect(url_for('technician.notifications'))
