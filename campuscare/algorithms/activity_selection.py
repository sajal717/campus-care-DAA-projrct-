from datetime import datetime

# Activity Selection (Greedy Algorithm)
# Selects maximum number of non-overlapping repair jobs for a technician.
# Input: list of jobs with start_time and end_time (datetime) and metadata.
# Classic greedy: sort by finish time, pick if compatible with last selected.
# Complexity: O(n log n) for sorting + O(n) for selection.

def _to_dt(val):
    if isinstance(val, datetime):
        return val
    if isinstance(val, str):
        # try common formats
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(val, fmt)
            except ValueError:
                continue
    raise ValueError(f"Unsupported datetime value: {val}")


def activity_selection(jobs):
    """
    jobs: list of dicts with keys: id, title, start_time, end_time, (optional priority/complaint_code)
    Returns: {selected: [...], rejected: [...]} where selected are non-overlapping (max count).
    """
    normalized = []
    for j in jobs:
        item = dict(j)
        item['start_dt'] = _to_dt(j['start_time'])
        item['end_dt'] = _to_dt(j['end_time'])
        if item['end_dt'] <= item['start_dt']:
            item['invalid'] = True
        else:
            item['invalid'] = False
        normalized.append(item)

    # Separate invalid
    invalid = [j for j in normalized if j['invalid']]
    valid = [j for j in normalized if not j['invalid']]

    # Sort by finish time (greedy choice)
    valid.sort(key=lambda x: (x['end_dt'], x['start_dt']))

    selected = []
    rejected = []
    last_end = None
    for job in valid:
        if last_end is None or job['start_dt'] >= last_end:
            selected.append(job)
            last_end = job['end_dt']
        else:
            rejected.append(job)

    # clean internal fields for output
    def clean(lst, reason=None):
        out = []
        for j in lst:
            o = {k: v for k, v in j.items() if k not in ('start_dt', 'end_dt', 'invalid')}
            if reason:
                o['reason'] = reason
            out.append(o)
        return out

    rej = clean(rejected, 'Conflicts with a selected job (overlapping time).')
    rej += clean(invalid, 'Invalid time range (end must be after start).')
    return {
        'selected': clean(selected),
        'rejected': rej,
        'selected_count': len(selected),
        'rejected_count': len(rej),
        'total': len(jobs)
    }


def detect_conflicts(existing_slots, new_start, new_end):
    """Check if new slot conflicts with existing slots. existing_slots: list of objects/dicts with start_time/end_time."""
    ns = _to_dt(new_start)
    ne = _to_dt(new_end)
    if ne <= ns:
        return True, 'Invalid time range.'
    for s in existing_slots:
        ss = _to_dt(s['start_time'] if isinstance(s, dict) else s.start_time)
        se = _to_dt(s['end_time'] if isinstance(s, dict) else s.end_time)
        # overlap if start < other_end and other_start < end
        if ns < se and ss < ne:
            return True, f"Conflicts with existing slot {ss.strftime('%H:%M')}-{se.strftime('%H:%M')}."
    return False, None
