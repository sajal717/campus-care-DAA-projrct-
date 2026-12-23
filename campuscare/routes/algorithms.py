from flask import Blueprint, render_template, request
from flask_login import login_required
from campuscare.models import Location, Technician, Complaint, Assignment
from campuscare.algorithms import dijkstra, build_graph, recommend_technicians, activity_selection, knapsack
from campuscare.utils import role_required

algo_bp = Blueprint('algo', __name__)

@algo_bp.route('/lab')
@login_required
@role_required('admin', 'technician')
def lab():
    locations = Location.query.order_by(Location.building, Location.room).all()
    technicians = Technician.query.all()
    complaints = Complaint.query.filter(Complaint.status.in_(['Submitted','Approved','Assigned','Accepted','In Progress','Reopened'])).order_by(Complaint.created_at.desc()).all()
    return render_template('admin/algorithm_lab.html', locations=locations, technicians=technicians, complaints=complaints)

@algo_bp.route('/dijkstra', methods=['POST'])
@login_required
@role_required('admin', 'technician')
def run_dijkstra():
    locations = Location.query.order_by(Location.building, Location.room).all()
    technicians = Technician.query.all()
    complaints = Complaint.query.filter(Complaint.status.in_(['Submitted','Approved','Assigned','Accepted','In Progress','Reopened'])).order_by(Complaint.created_at.desc()).all()

    start_id = request.form.get('start_id', type=int)
    end_id = request.form.get('end_id', type=int)
    graph = build_graph(locations)
    distance, path_ids = dijkstra(graph, start_id, end_id)
    id_to_loc = {l.id: l for l in locations}
    path = [id_to_loc[i] for i in path_ids if i in id_to_loc]
    start = id_to_loc.get(start_id)
    end = id_to_loc.get(end_id)

    # Also show recommendations for a selected complaint if provided
    complaint_id = request.form.get('complaint_id', type=int)
    recommendations = []
    selected_complaint = None
    if complaint_id:
        selected_complaint = Complaint.query.get(complaint_id)
        if selected_complaint:
            recommendations = recommend_technicians(selected_complaint, technicians, locations)

    result = {
        'distance': distance,
        'path': path,
        'start': start,
        'end': end,
        'recommendations': recommendations,
        'selected_complaint': selected_complaint
    }
    return render_template('admin/algorithm_lab.html', locations=locations, technicians=technicians, complaints=complaints, dijkstra_result=result, active_tab='dijkstra')

@algo_bp.route('/activity-selection', methods=['POST'])
@login_required
@role_required('admin', 'technician')
def run_activity_selection():
    locations = Location.query.order_by(Location.building, Location.room).all()
    technicians = Technician.query.all()
    complaints = Complaint.query.filter(Complaint.status.in_(['Submitted','Approved','Assigned','Accepted','In Progress','Reopened'])).order_by(Complaint.created_at.desc()).all()

    # collect jobs from form (up to 8 rows)
    jobs = []
    for i in range(1, 9):
        title = request.form.get(f'job_title_{i}', '').strip()
        start = request.form.get(f'job_start_{i}', '').strip()
        end = request.form.get(f'job_end_{i}', '').strip()
        code = request.form.get(f'job_code_{i}', '').strip()
        if title and start and end:
            jobs.append({'id': i, 'title': title, 'complaint_code': code or f'JOB-{i}', 'start_time': start, 'end_time': end})

    # option: load from real assignments/schedule slots? we also support loading technician's actual pending jobs by picking from DB
    tech_id = request.form.get('tech_id', type=int)
    loaded_from_db = False
    if tech_id and not jobs:
        # build from assigned complaints as suggested 1-hour slots starting 09:00 today for demo of real data
        # Better: use ScheduleSlot if exists; else create synthetic schedule from assignments
        from campuscare.models import ScheduleSlot
        slots = ScheduleSlot.query.filter_by(technician_id=tech_id).order_by(ScheduleSlot.start_time).all()
        for s in slots:
            jobs.append({
                'id': s.id,
                'title': s.complaint.title if s.complaint else 'Repair Job',
                'complaint_code': s.complaint.complaint_code if s.complaint else '',
                'start_time': s.start_time,
                'end_time': s.end_time
            })
        loaded_from_db = True
        # if no slots, auto-generate a proposed schedule from active assignments to demonstrate
        if not jobs:
            assigns = Assignment.query.filter_by(technician_id=tech_id).filter(Assignment.status.in_(['Assigned','Accepted','In Progress'])).all()
            from datetime import datetime, timedelta
            base = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
            # create overlapping-ish proposals to show selection works
            offsets = [0, 0, 1, 2, 2, 4, 5, 6]
            durations = [2, 1, 2, 1, 2, 1, 2, 1]
            for idx, a in enumerate(assigns[:8]):
                st = base + timedelta(hours=offsets[idx % len(offsets)])
                et = st + timedelta(hours=durations[idx % len(durations)])
                jobs.append({
                    'id': a.id,
                    'title': a.complaint.title,
                    'complaint_code': a.complaint.complaint_code,
                    'start_time': st,
                    'end_time': et
                })
            loaded_from_db = True

    result = None
    error = None
    if jobs:
        try:
            result = activity_selection(jobs)
            result['input_jobs'] = jobs
            result['loaded_from_db'] = loaded_from_db
        except Exception as e:
            error = str(e)
    else:
        error = 'Please provide at least one job with start and end time, or select a technician with jobs.'

    return render_template('admin/algorithm_lab.html', locations=locations, technicians=technicians, complaints=complaints,
                           activity_result=result, activity_error=error, active_tab='activity')

@algo_bp.route('/knapsack', methods=['POST'])
@login_required
@role_required('admin', 'technician')
def run_knapsack():
    locations = Location.query.order_by(Location.building, Location.room).all()
    technicians = Technician.query.all()
    complaints = Complaint.query.filter(Complaint.status.in_(['Submitted','Approved','Assigned','Accepted','In Progress','Reopened'])).order_by(Complaint.created_at.desc()).all()

    capacity = request.form.get('capacity', type=int)
    if capacity is None:
        capacity = 8

    tasks = []
    for i in range(1, 9):
        title = request.form.get(f'task_title_{i}', '').strip()
        duration = request.form.get(f'task_duration_{i}', type=int)
        priority = request.form.get(f'task_priority_{i}', 'Medium')
        code = request.form.get(f'task_code_{i}', '').strip()
        if title and duration is not None and duration > 0:
            tasks.append({'id': i, 'title': title, 'complaint_code': code or f'TASK-{i}', 'duration_hours': duration, 'priority': priority})

    # load from DB option
    source = request.form.get('source')
    if source == 'db' and not tasks:
        # use active complaints as tasks
        for c in complaints[:8]:
            # estimate duration based on priority
            dur = {'Critical': 3, 'High': 2, 'Medium': 2, 'Low': 1}.get(c.priority, 2)
            tasks.append({'id': c.id, 'title': c.title, 'complaint_code': c.complaint_code, 'duration_hours': dur, 'priority': c.priority})

    result = None
    error = None
    if tasks:
        result = knapsack(tasks, capacity)
        result['input_tasks'] = tasks
    else:
        error = 'Please provide at least one task, or choose to load from database complaints.'

    return render_template('admin/algorithm_lab.html', locations=locations, technicians=technicians, complaints=complaints,
                           knapsack_result=result, knapsack_error=error, knapsack_capacity=capacity, active_tab='knapsack')
