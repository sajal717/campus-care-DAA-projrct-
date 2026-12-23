# 0/1 Knapsack (Dynamic Programming)
# Optimize repair task selection within a technician's available working hours.
# weight = estimated duration (hours), value = priority benefit.
# Complexity: O(n * W) time, O(n * W) space (table) where W is capacity in hours.

PRIORITY_VALUE = {
    'Critical': 100,
    'High': 70,
    'Medium': 40,
    'Low': 20
}


def knapsack(tasks, capacity_hours):
    """
    tasks: list of dicts with keys: id, title, duration_hours (weight), priority (or value)
    capacity_hours: int - available technician hours
    Returns: {selected: [...], rejected: [...], total_value, total_weight, capacity}
    """
    # normalize
    items = []
    for t in tasks:
        weight = int(t.get('duration_hours', 1))
        if weight < 0:
            weight = 0
        priority = t.get('priority', 'Medium')
        value = int(t.get('value', PRIORITY_VALUE.get(priority, 30)))
        items.append({
            'id': t.get('id'),
            'title': t.get('title', ''),
            'complaint_code': t.get('complaint_code', ''),
            'duration_hours': weight,
            'priority': priority,
            'value': value
        })

    n = len(items)
    W = int(capacity_hours)
    if W < 0:
        W = 0

    # DP table (n+1) x (W+1)
    dp = [[0] * (W + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        wt = items[i - 1]['duration_hours']
        val = items[i - 1]['value']
        for w in range(0, W + 1):
            # don't take
            dp[i][w] = dp[i - 1][w]
            # take if fits
            if wt <= w:
                cand = dp[i - 1][w - wt] + val
                if cand > dp[i][w]:
                    dp[i][w] = cand

    # backtrack to find selected items
    selected = []
    w = W
    for i in range(n, 0, -1):
        if dp[i][w] != dp[i - 1][w]:
            selected.append(items[i - 1])
            w -= items[i - 1]['duration_hours']

    selected_ids = {s['id'] for s in selected}
    # preserve a stable readable order (by priority value desc then duration asc)
    selected.sort(key=lambda x: (-x['value'], x['duration_hours']))
    rejected = [it for it in items if it['id'] not in selected_ids]
    rejected.sort(key=lambda x: (-x['value'], x['duration_hours']))

    total_value = sum(s['value'] for s in selected)
    total_weight = sum(s['duration_hours'] for s in selected)

    return {
        'selected': selected,
        'rejected': rejected,
        'total_value': total_value,
        'total_weight': total_weight,
        'capacity': W,
        'remaining_hours': W - total_weight
    }
