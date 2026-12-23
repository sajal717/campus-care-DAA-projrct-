from campuscare.algorithms.activity_selection import activity_selection, detect_conflicts

def test_activity_selection_basic():
    jobs = [
        {'id':1,'title':'A','start_time':'2026-01-01T09:00','end_time':'2026-01-01T10:00'},
        {'id':2,'title':'B','start_time':'2026-01-01T09:30','end_time':'2026-01-01T10:30'},
        {'id':3,'title':'C','start_time':'2026-01-01T10:00','end_time':'2026-01-01T11:00'},
        {'id':4,'title':'D','start_time':'2026-01-01T10:30','end_time':'2026-01-01T12:00'},
    ]
    res = activity_selection(jobs)
    assert res['selected_count'] == 2
    selected_ids = [j['id'] for j in res['selected']]
    assert selected_ids == [1,3] or selected_ids == [1,4] or len(selected_ids)==2
    # ensure non-overlapping
    sel = res['selected']
    for i in range(len(sel)-1):
        assert sel[i]['end_time'] <= sel[i+1]['start_time']


def test_activity_selection_empty():
    res = activity_selection([])
    assert res['selected_count'] == 0
    assert res['rejected_count'] == 0


def test_activity_selection_invalid_range():
    jobs = [{'id':1,'title':'Bad','start_time':'2026-01-01T10:00','end_time':'2026-01-01T09:00'}]
    res = activity_selection(jobs)
    assert res['selected_count'] == 0
    assert res['rejected_count'] == 1


def test_activity_selection_all_overlap():
    jobs = [
        {'id':1,'title':'A','start_time':'2026-01-01T09:00','end_time':'2026-01-01T11:00'},
        {'id':2,'title':'B','start_time':'2026-01-01T09:30','end_time':'2026-01-01T10:30'},
        {'id':3,'title':'C','start_time':'2026-01-01T10:00','end_time':'2026-01-01T10:45'},
    ]
    res = activity_selection(jobs)
    assert res['selected_count'] == 1


def test_detect_conflicts():
    existing = [{'start_time':'2026-01-01T09:00','end_time':'2026-01-01T10:00'}]
    conflict, _ = detect_conflicts(existing, '2026-01-01T09:30', '2026-01-01T10:30')
    assert conflict is True
    conflict2, _ = detect_conflicts(existing, '2026-01-01T10:00', '2026-01-01T11:00')
    assert conflict2 is False
