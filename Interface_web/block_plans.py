"""Plans fixes comparatifs sur les voies de la grille de Jorf Lasfar."""
from functools import lru_cache
from math import hypot
from statistics import mean
from TAF4_Evacuation import evacuation as ev

# Coordonnées des limites en (colonne, ligne), départs sur voies en (ligne, colonne).
EXITS = [(0, 19), (68, 39)]
SAMPLES = 24
THRESHOLD = 75
WEIGHT = 5


def rect(x, y, right, bottom):
    return [(x, y), (right, y), (right, bottom), (x, bottom)]


BLOCKS = [
    ("Nord-ouest", rect(2, 2, 19, 18), [(1, 8), (6, 19), (13, 1), (18, 6), (18, 15)]),
    ("Nord · bâtiments", rect(21, 2, 36, 18), [(1, 29), (8, 20), (12, 25), (11, 36), (18, 31)]),
    ("Nord · grand hall", rect(37, 2, 60, 18), [(1, 42), (1, 55), (10, 36), (18, 43), (18, 55)]),
    ("Nord · annexes", rect(60, 2, 67, 18), [(1, 63), (7, 60), (14, 60), (10, 67), (17, 64)]),
    ("Nord-est · espace vert", rect(67, 2, 78, 18), [(1, 72), (7, 67), (13, 78), (18, 70), (18, 76)]),
    ("Ouest · installations", rect(2, 20, 18, 47), [(19, 8), (27, 1), (29, 18), (40, 18), (47, 10)]),
    ("Centre-ouest", rect(20, 20, 36, 47), [(19, 28), (29, 19), (27, 36), (39, 36), (47, 28)]),
    ("Centre · tuyauteries", rect(37, 20, 49, 48), [(19, 42), (27, 36), (33, 49), (42, 36), (48, 43)]),
    ("Centre-est · installations", rect(50, 20, 59, 36), [(19, 54), (24, 49), (31, 49), (28, 59), (36, 54)]),
    ("Grandes cuves", [(61, 20), (78, 20), (78, 50), (50, 50), (50, 37), (61, 37)],
     [(24, 60), (34, 60), (36, 55), (50, 63), (35, 78)]),
    ("Sud-ouest", rect(2, 49, 9, 68), [(48, 5), (55, 1), (55, 9), (63, 9), (68, 5)]),
    ("Bassin", rect(10, 49, 34, 68), [(48, 16), (48, 28), (57, 9), (60, 34), (68, 24)]),
    ("Sud · bâtiments", rect(35, 51, 44, 68), [(50, 39), (55, 34), (60, 44), (68, 36), (68, 42)]),
    ("Sud · annexes", rect(45, 51, 51, 68), [(50, 47), (55, 44), (61, 51), (65, 44), (68, 48)]),
    ("Sud-est", rect(52, 52, 78, 68), [(51, 58), (51, 71), (59, 51), (60, 78), (68, 65)]),
]


def sample_sources(cells, count):
    """Diviser selon le plus grand axe, à effectifs presque égaux."""
    if count == 1:
        r, c = map(mean, zip(*cells))
        return [min(cells, key=lambda p: hypot(p[0]-r, p[1]-c))]
    axis = max((0, 1), key=lambda i: max(p[i] for p in cells)-min(p[i] for p in cells))
    cells = sorted(cells, key=lambda p: p[axis])
    left = count // 2
    cut = len(cells) * left // count
    return sample_sources(cells[:cut], left) + sample_sources(cells[cut:], count-left)


def compare(grid, starts, risk, fields, target):
    routes, exposures, costs = [], [], []
    hits = set()
    for start in starts:
        route = ev.dijkstra(grid, start, [target], risk, WEIGHT,
                            terrain={ev.VOIE: 1, ev.SORTIE: 1}, diagonals=True)
        if not route.chemin:
            return None
        routes.append(route.chemin)
        costs.append(route.cout * ev.CELL_M)
        for i, field in enumerate(fields):
            metrics = ev.summarize(route.chemin, 0, field, 0)
            if metrics.risque_max >= THRESHOLD:
                hits.add(i)
            exposures.append(metrics.exposition)
    return dict(routes=routes, distance=mean(ev.summarize(p, 0, None, 0).longueur_m for p in routes),
                exposure=mean(exposures), cost=mean(costs), blocked=len(hits))


@lru_cache(maxsize=1)
def block_plans():
    grid = ev.load_matrix()
    if len(grid) != 70 or any(len(row) != 80 for row in grid):
        raise ValueError("Grille incompatible")
    cells = [(r, c) for r, row in enumerate(grid) for c, value in enumerate(row)
             if value == ev.OBSTACLE]
    sources = [ev.Source(r, c, 100, .08) for r, c in sample_sources(cells, SAMPLES)]
    fields = [ev.risk_grid(70, 80, s) for s in sources]
    risk = [[sum(field[r][c] for field in fields) / SAMPLES for c in range(80)] for r in range(70)]
    blocks = []
    for name, polygon, starts in BLOCKS:
        options = [compare(grid, starts, risk, fields, target) for target in EXITS]
        best = min((i for i, opt in enumerate(options) if opt), key=lambda i: options[i]['cost'], default=None)
        blocks.append(dict(name=name, polygon=polygon, starts=starts, options=options, best=best))
    return dict(blocks=blocks, exits=EXITS, sources=[(s.ligne, s.colonne) for s in sources],
                threshold=THRESHOLD, weight=WEIGHT, intensity=100, alpha=.08)
