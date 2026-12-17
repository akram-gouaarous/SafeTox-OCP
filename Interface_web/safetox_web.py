"""Interface web locale de simulation SafeTox-OCP."""
import json
import math
import webbrowser
from collections import Counter
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from pathlib import Path
from TAF4_Evacuation import evacuation as ev
from Interface_web.block_plans import block_plans

WEB_ROOT = Path(__file__).resolve().parent

GRID = ev.load_matrix()
ROWS, COLS = len(GRID), len(GRID[0])


def load_buildings():
    plan = json.loads((ev.ROOT / 'plan_ocp/selection_manuelle.json').read_text(encoding='utf-8'))
    width, height = plan['reference_size']
    buildings, footprints = [], []
    for shape in plan['shapes']:
        if shape['class'] != ev.OBSTACLE:
            continue
        left, top, right, bottom = shape['xy']
        right += 1
        bottom += 1
        weights = Counter()
        for y in range(top, bottom):
            row = y * ROWS // height
            for x in range(left, right):
                if shape['type'] == 'ellipse':
                    dx = (2*x + 1 - left - right) / (right-left)
                    dy = (2*y + 1 - top - bottom) / (bottom-top)
                    if dx*dx + dy*dy > 1:
                        continue
                weights[row, x * COLS // width] += 1
        buildings.append(dict(kind=shape['type'], bounds=[left/width, top/height,
                              right/width, bottom/height]))
        footprints.append(weights)
    return buildings, footprints


BUILDINGS, FOOTPRINTS = load_buildings()
ASSETS = {
    '/': ('web/index.html', 'text/html; charset=utf-8'),
    '/style.css': ('web/style.css', 'text/css'),
    '/temporal.js': ('web/temporal.js', 'application/javascript'),
    '/ui.js': ('web/ui.js', 'application/javascript'),
    '/blocks.js': ('web/blocks.js', 'application/javascript'),
    '/plan.png': ('plan_ocp/sorties/plan_recadre.png', 'image/png'),
}


def calculate(data):
    def point(value):
        r, c = value
        if type(r) is not int or type(c) is not int or not (0 <= r < ROWS and 0 <= c < COLS):
            raise ValueError
        return r, c

    def number(key, maximum):
        value = float(data[key])
        if not 0 <= value <= maximum:
            raise ValueError
        return value

    alpha = number('alpha', .5)
    # Les anciennes simulations contiennent une seule source à la racine.
    leaks = data.get('leaks', [data])
    if not isinstance(leaks, list) or not 1 <= len(leaks) <= ROWS * COLS:
        raise ValueError
    sources = {}
    for leak in leaks:
        pos = point(leak['source'])
        intensity = float(leak['intensity'])
        if pos in sources or not 0 <= intensity <= 100:
            raise ValueError
        sources[pos] = ev.Source(*pos, intensity, alpha)
    risk = [[min(100.0, sum(s.risk(r, c) for s in sources.values()))
             for c in range(COLS)] for r in range(ROWS)]
    terrain = ev.DEFAULT_TERRAIN.copy()
    if not data['unknown']:
        terrain[ev.INDETERMINE] = None
    args = dict(grid=GRID, exits=list(map(point, data['exits'])),
                risk=risk, terrain=terrain, diagonals=data['diagonal'])
    def route(start, weight, threshold):
        result = asdict(ev.dijkstra(**args, start=start, lam=weight, block_threshold=threshold))
        if not math.isfinite(result['cout']):
            result['cout'] = None
        return result
    starts = list(map(point, data['people'])) if 'people' in data else [point(data['person'])]
    if not starts or len(set(starts)) != len(starts):
        raise ValueError
    weight = number('weight', 20)
    threshold = number('threshold', 100) if data['block'] else None
    routes = [dict(proposed=route(start, weight, threshold),
                   baseline=route(start, 0, None) if data['compare'] else None)
              for start in starts]
    return dict(**({'routes': routes} if 'people' in data else routes[0]),
                buildingRisk=[sum(risk[r][c]*area for (r, c), area in weights.items())
                              / weights.total() for weights in FOOTPRINTS],
                risk=[[round(value, 2) for value in row] for row in risk])


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, mime='application/json'):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/blocks':
            return self.reply(200, block_plans())
        if path == '/api/site':
            return self.reply(200, dict(grid=GRID, exits=ev.exits_of(GRID), cell=ev.CELL_M,
                                        buildings=BUILDINGS))
        if path in ASSETS:
            file, mime = ASSETS[path]
            return self.reply(200, ((ev.ROOT if path == '/plan.png' else WEB_ROOT) / file).read_bytes(), mime)
        self.reply(404, {})

    def do_POST(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            if self.headers.get_content_type() != 'application/json' or not 0 < length <= 160000:
                return self.reply(400, {})
            data = json.loads(self.rfile.read(length))
            if self.path == '/api/simulation':
                return self.reply(200, calculate(data))
            self.reply(404, {})
        except (ValueError, KeyError, TypeError):
            self.reply(400, {})


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print('SafeTox-OCP :', url, flush=True)
        webbrowser.open(url)
        server.serve_forever()


