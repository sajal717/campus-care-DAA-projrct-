from campuscare.algorithms.knapsack import knapsack

def test_knapsack_basic():
    tasks = [
        {'id':1,'title':'A','duration_hours':2,'priority':'High'},    # 70
        {'id':2,'title':'B','duration_hours':3,'priority':'Critical'},# 100
        {'id':3,'title':'C','duration_hours':1,'priority':'Low'},     # 20
    ]
    res = knapsack(tasks, 4)
    # best is B + C = value 120 weight 4
    selected_ids = {t['id'] for t in res['selected']}
    assert selected_ids == {2,3}
    assert res['total_value'] == 120
    assert res['total_weight'] == 4


def test_knapsack_empty():
    res = knapsack([], 5)
    assert res['selected'] == []
    assert res['total_value'] == 0


def test_knapsack_zero_capacity():
    tasks = [{'id':1,'title':'A','duration_hours':1,'priority':'High'}]
    res = knapsack(tasks, 0)
    assert res['selected'] == []
    assert res['remaining_hours'] == 0


def test_knapsack_item_too_large():
    tasks = [{'id':1,'title':'A','duration_hours':10,'priority':'High'}]
    res = knapsack(tasks, 5)
    assert res['selected'] == []
    assert res['rejected'][0]['id'] == 1


def test_knapsack_exact_fit():
    tasks = [
        {'id':1,'title':'A','duration_hours':2,'priority':'Medium'},
        {'id':2,'title':'B','duration_hours':2,'priority':'Medium'},
    ]
    res = knapsack(tasks, 4)
    assert res['total_weight'] == 4
    assert len(res['selected']) == 2
