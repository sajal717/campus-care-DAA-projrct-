from campuscare.algorithms.dijkstra import dijkstra, build_graph, recommend_technicians

class Loc:
    def __init__(self, id, building, room, x=0, y=0):
        self.id = id
        self.building = building
        self.room = room
        self.x = x
        self.y = y

class TechUser:
    def __init__(self, name, is_active=True):
        self.name = name
        self.is_active = is_active

class Tech:
    def __init__(self, id, name, skills, is_available=True, workload=0, location_id=1):
        self.id = id
        self.user = TechUser(name)
        self.skills = skills
        self.is_available = is_available
        self.current_workload_hours = workload
        self.location_id = location_id
        self.max_daily_hours = 8
    @property
    def name(self):
        return self.user.name
    def skill_list(self):
        return [s.strip().lower() for s in (self.skills or '').split(',') if s.strip()]

class Complaint:
    def __init__(self, category, location_id):
        self.category = category
        self.location_id = location_id


def test_dijkstra_basic_path():
    locs = [Loc(1,'A','101',0,0), Loc(2,'A','102',10,0), Loc(3,'B','201',20,0)]
    graph = build_graph(locs)
    dist, path = dijkstra(graph, 1, 3)
    assert path[0] == 1 and path[-1] == 3
    assert dist > 0
    assert len(path) >= 2


def test_dijkstra_same_node():
    locs = [Loc(1,'A','101',0,0)]
    graph = build_graph(locs)
    dist, path = dijkstra(graph, 1, 1)
    assert dist == 0
    assert path == [1]


def test_dijkstra_unreachable():
    graph = {1: [], 2: []}
    dist, path = dijkstra(graph, 1, 2)
    assert dist == float('inf')
    assert path == []


def test_dijkstra_empty():
    dist, path = dijkstra({}, 1, 2)
    assert path == []


def test_recommend_technicians_prefers_skill_and_distance():
    locs = [Loc(1,'A','101',0,0), Loc(2,'B','201',50,50), Loc(3,'C','301',5,5)]
    techs = [
        Tech(1, 'FarNoSkill', 'printer', True, 0, 2),
        Tech(2, 'NearMatch', 'computer,network', True, 0, 3),
        Tech(3, 'NearBusy', 'computer', True, 6, 3),
    ]
    complaint = Complaint('computer', 1)
    recs = recommend_technicians(complaint, techs, locs)
    assert recs[0]['name'] == 'NearMatch'
    assert recs[0]['skill_match'] == 'Match'
    # unavailable/skill penalty should push FarNoSkill down
    assert recs[-1]['name'] == 'FarNoSkill'
