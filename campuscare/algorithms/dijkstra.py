import math
import heapq

# Dijkstra's Algorithm for shortest route between two campus locations.
# Graph nodes are location IDs; edges are weighted by Euclidean distance between coordinates.
# Complexity: O((V + E) log V) using a min-heap.

def build_graph(locations):
    """Build an undirected weighted graph from location records."""
    graph = {loc.id: [] for loc in locations}
    locs = list(locations)
    # Connect locations that are in same building OR within a reasonable distance (campus walkable paths).
    # We also connect all-to-all to model campus paths but weight by distance; this gives real shortest path.
    for i in range(len(locs)):
        for j in range(i + 1, len(locs)):
            a, b = locs[i], locs[j]
            dist = math.hypot((a.x or 0) - (b.x or 0), (a.y or 0) - (b.y or 0))
            # Add a small intra-building bonus (same building easier)
            if a.building == b.building:
                dist = max(0.1, dist * 0.5)
            # connect all nodes (campus is connected); distance is weight
            graph[a.id].append((b.id, round(dist, 3)))
            graph[b.id].append((a.id, round(dist, 3)))
    return graph


def dijkstra(graph, start_id, end_id):
    """Return (distance, path_list). If unreachable, distance=inf, path=[]."""
    if start_id not in graph or end_id not in graph:
        return float('inf'), []
    if start_id == end_id:
        return 0.0, [start_id]

    dist = {node: float('inf') for node in graph}
    prev = {node: None for node in graph}
    dist[start_id] = 0.0
    heap = [(0.0, start_id)]

    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        if u == end_id:
            break
        for v, w in graph.get(u, []):
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                prev[v] = u
                heapq.heappush(heap, (nd, v))

    if dist[end_id] == float('inf'):
        return float('inf'), []

    # reconstruct path
    path = []
    cur = end_id
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    return round(dist[end_id], 3), path


def recommend_technicians(complaint, technicians, locations):
    """
    Recommend technicians based on skill match, distance (Dijkstra), and workload.
    Returns list of dicts sorted by score (lower is better).
    """
    graph = build_graph(locations)
    target_loc = complaint.location_id
    category = (complaint.category or '').lower()
    results = []
    for tech in technicians:
        if not tech.user or not tech.user.is_active:
            continue
        skills = tech.skill_list()
        # skill match: 0 if matches, 1 partial (general), 2 no match
        has_skill = category in skills or any(category in s or s in category for s in skills)
        has_general = 'general' in skills
        if has_skill:
            skill_penalty = 0
        elif has_general:
            skill_penalty = 1
        else:
            skill_penalty = 2

        tech_loc = tech.location_id or target_loc
        distance, path = dijkstra(graph, tech_loc, target_loc)
        if distance == float('inf'):
            distance = 9999
        workload = tech.current_workload_hours or 0
        available = 1 if tech.is_available else 0
        # Score: prioritize availability, then skill, then distance, then workload
        score = (0 if available else 1000) + (skill_penalty * 10) + (distance * 0.5) + (workload * 2)
        results.append({
            'technician_id': tech.id,
            'name': tech.name,
            'skills': tech.skills,
            'is_available': tech.is_available,
            'workload_hours': workload,
            'distance': distance,
            'path': path,
            'skill_match': 'Match' if has_skill else ('General' if has_general else 'No direct match'),
            'score': round(score, 3)
        })
    results.sort(key=lambda x: (x['score'], x['distance'], x['workload_hours']))
    return results
