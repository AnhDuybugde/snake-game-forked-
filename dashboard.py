"""Local browser dashboard for the graph-search Snake agent."""

from __future__ import annotations

import json
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from src.agents.graph import GraphAgent
from src.cfg import Config
from src.snake import Snake


class DashboardGame:
    """Small headless game wrapper shared by the dashboard HTTP handlers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._agent = GraphAgent()
        self._snake: Snake
        self._last_think_ms = 0.0
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._snake = Snake(
                Config.GRID_SIZE,
                Config.INIT_SNAKE_POS,
                Config.INIT_SNAKE_CELLS,
                Config.INIT_SNAKE_DIREC,
                Config.INIT_SNAKE_FOOD,
            )
            self._agent.reset(self._snake)

    def tick(self) -> None:
        with self._lock:
            if self._snake.is_stopped():
                return
            started = time.perf_counter()
            self._snake.move(self._agent.next_direc(self._snake))
            self._last_think_ms = (time.perf_counter() - started) * 1000

    def add_food(self, count: int) -> int:
        with self._lock:
            return self._snake.add_random_foods(count)

    def state(self) -> dict[str, Any]:
        with self._lock:
            return {
                "grid_size": Config.GRID_SIZE,
                "body": [{"row": pos.row, "col": pos.col} for pos in self._snake.coords],
                "foods": [self._position(pos) for pos in self._snake.foods],
                "food": self._position(self._snake.food),
                "head": self._position(self._snake.head()),
                "length": self._snake.len(),
                "status": self._snake.state.name.lower(),
                "direction": self._snake.direc.name.lower(),
                "algorithm": "BFS + Hamiltonian path",
                "planner": self._planner_name(),
                "think_ms": round(self._last_think_ms, 1),
                "search_nodes": self._agent.hamilton_search_count,
            }

    def _planner_name(self) -> str:
        if self._snake.is_stopped():
            return "Finished"
        if self._agent.hamilton_index:
            return "Following Hamiltonian cycle"
        if self._snake.len() >= GraphAgent.HAMILTON_THRESHOLD:
            return "Searching for a safe Hamiltonian path"
        return "BFS food path + tail safety check"

    @staticmethod
    def _position(pos: Any) -> dict[str, int] | None:
        if pos is None:
            return None
        return {"row": pos.row, "col": pos.col}


GAME = DashboardGame()


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Snake · Graph Lab</title>
  <style>
    :root { color-scheme: dark; font: 15px/1.45 Inter, ui-sans-serif, system-ui, sans-serif; --bg: #0b1419; --panel: #142127; --line: #263b42; --text: #e4f4f0; --muted: #8ca5a8; --green: #62d8b8; --yellow: #e8b866; }
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; background: radial-gradient(circle at top left, #1b2a38, var(--bg) 48%); color: var(--text); }
    main { width: min(1180px, 94vw); margin: 0 auto; padding: 32px 0; }
    header { display: flex; justify-content: space-between; align-items: end; gap: 20px; margin-bottom: 22px; }
    h1 { font-size: clamp(1.8rem, 4vw, 2.8rem); letter-spacing: -.05em; margin: 0; }
    .eyebrow { color: var(--green); font-size: .75rem; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; margin: 0 0 6px; }
    .subtitle { color: var(--muted); margin: 7px 0 0; }
    .live { border: 1px solid #355536; color: var(--green); border-radius: 999px; padding: 6px 11px; font-size: .75rem; font-weight: 800; letter-spacing: .1em; }
    .layout { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 22px; align-items: start; }
    .board-wrap, .card { background: color-mix(in srgb, var(--panel) 92%, transparent); border: 1px solid var(--line); border-radius: 18px; box-shadow: 0 18px 55px #0005; }
    .board-wrap { position: relative; padding: clamp(10px, 2vw, 18px); }
    canvas { display: block; width: 100%; max-width: 700px; aspect-ratio: 1; margin: auto; border-radius: 10px; }
    aside { display: grid; gap: 12px; }
    .card { padding: 17px; }
    .card h2 { font-size: .78rem; text-transform: uppercase; letter-spacing: .12em; color: var(--muted); margin: 0 0 14px; }
    .strength-row { display: flex; justify-content: space-between; align-items: baseline; }
    .strength-row strong { font-size: 1.65rem; }
    .strength-row span { color: var(--green); font-size: .78rem; font-weight: 800; text-transform: uppercase; }
    .progress { height: 12px; margin: 12px 0 5px; overflow: hidden; border-radius: 99px; background: #0d131b; }
    .progress i { display: block; width: 3%; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #61c85e, var(--green)); transition: width .25s ease; }
    .hint { color: var(--muted); font-size: .78rem; }
    .controls { display: flex; gap: 9px; }
    button { border: 1px solid var(--line); border-radius: 9px; padding: 9px 12px; cursor: pointer; background: #202b39; color: var(--text); font-weight: 700; flex: 1; }
    button.primary { background: var(--green); border-color: var(--green); color: #10200f; }
    label { display: flex; justify-content: space-between; color: var(--muted); font-size: .82rem; margin-top: 15px; }
    input[type=range] { width: 100%; accent-color: var(--green); }
    input[type=number] { width: 66px; border: 1px solid var(--line); border-radius: 7px; padding: 7px; background: #0f151d; color: var(--text); }
    .food-row { display: flex; gap: 9px; align-items: center; }
    .food-row input { flex: 0 0 66px; }
    .food-row button { flex: 1; }
    .shortcut { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: .8rem; margin-top: 13px; }
    .shortcut input { accent-color: var(--green); }
    .freeze { position: absolute; inset: 0; pointer-events: none; border-radius: 18px; opacity: 0; }
    .freeze.active { opacity: 1; background: radial-gradient(circle, transparent 35%, #8ee8ff1c 100%); box-shadow: inset 0 0 30px #8ee8ff66; }
    .freeze.active::after { content: '❄  FROZEN  ❄'; position: absolute; inset: 0; display: grid; place-items: center; color: #c7f5ff; font-size: clamp(1rem, 3vw, 1.7rem); font-weight: 900; letter-spacing: .16em; text-shadow: 0 0 15px #51d8ff; }
    .restart-overlay { position: absolute; inset: 0; display: none; place-items: center; border-radius: 18px; background: #0d1117aa; color: var(--green); font-weight: 900; letter-spacing: .14em; }
    .restart-overlay.show { display: grid; animation: blink .35s 2; }
    @keyframes blink { 50% { opacity: .08; } }
    @media (max-width: 800px) { main { padding: 20px 0; } header { align-items: start; } .layout { grid-template-columns: 1fr; } aside { grid-template-columns: 1fr; } }
    @media (max-width: 500px) { .live { display: none; } }
  </style>
</head>
<body>
<main>
  <header>
    <div><p class="eyebrow">Graph Search Lab</p><h1>Snake / 10×10</h1><p class="subtitle">Watch BFS find food, then hand control to the Hamiltonian safety path.</p></div>
    <span class="live">● LOCAL LIVE</span>
  </header>
  <section class="layout">
    <div class="board-wrap"><canvas id="game" width="700" height="700"></canvas><div class="freeze" id="freeze"></div><div class="restart-overlay" id="restart-overlay">RESTARTING</div></div>
    <aside>
      <div class="card"><h2>Snake strength</h2><div class="strength-row"><strong id="length">3/100</strong><span id="status">WALKING</span></div><div class="progress"><i id="strength-bar"></i></div><p class="hint">The head has eyes and the tail is ringed.</p></div>
      <div class="card"><h2>Controls</h2><label for="speed"><span>Move delay</span><b id="speed-value">120 ms</b></label><input id="speed" type="range" min="60" max="500" step="10" value="120"><label for="food-count"><span>Additional food</span></label><div class="food-row"><input id="food-count" type="number" min="1" max="10" value="1"><button id="add-food">Add food</button></div><p class="hint" id="food-note">All food must be eaten before the next single food appears.</p><div class="controls"><button class="primary" id="toggle">Pause</button><button id="reset">Restart</button></div><label class="shortcut"><input id="shortcut-toggle" type="checkbox" checked> Enable keyboard shortcuts</label><p class="hint">Space pauses · R restarts</p></div>
    </aside>
  </section>
</main>
<script>
const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d');
let state = null, running = true, inFlight = false, timer = null, delay = 120;
const colors = { board: '#0c171d', grid: '#20343a', body: '#36ad96', head: '#9be8d1', dead: '#df7373', full: '#8de6b5', food: '#e8b866', eye: '#102522' };

function center(part, cell) { return { x: (part.col + .5) * cell, y: (part.row + .5) * cell }; }
function draw(now = 0) {
  if (!state) { requestAnimationFrame(draw); return; }
  const cell = canvas.width / state.grid_size;
  ctx.fillStyle = colors.board; ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = colors.grid; ctx.lineWidth = 1;
  for (let i = 0; i <= state.grid_size; i++) { const p = i * cell; ctx.beginPath(); ctx.moveTo(p, 0); ctx.lineTo(p, canvas.height); ctx.stroke(); ctx.beginPath(); ctx.moveTo(0, p); ctx.lineTo(canvas.width, p); ctx.stroke(); }
  state.foods.forEach((part, index) => {
    const food = center(part, cell), pulse = 1 + Math.sin(now / 220 + index) * .08;
    ctx.fillStyle = colors.food; ctx.beginPath(); ctx.arc(food.x, food.y, cell * .19 * pulse, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff4bf'; ctx.beginPath(); ctx.arc(food.x - cell * .06, food.y - cell * .06, cell * .045, 0, Math.PI * 2); ctx.fill();
  });
  const bodyColor = state.status === 'dead' ? colors.dead : (state.status === 'full' ? colors.full : colors.body);
  const points = state.body.map(part => center(part, cell));
  if (points.length > 1) { ctx.strokeStyle = bodyColor; ctx.shadowColor = bodyColor; ctx.shadowBlur = 7; ctx.lineWidth = cell * .48; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.beginPath(); ctx.moveTo(points[0].x, points[0].y); points.slice(1).forEach(point => ctx.lineTo(point.x, point.y)); ctx.stroke(); ctx.shadowBlur = 0; }
  points.forEach((point, index) => { ctx.fillStyle = bodyColor; ctx.beginPath(); ctx.arc(point.x, point.y, cell * (index === points.length - 1 ? .285 : .235), 0, Math.PI * 2); ctx.fill(); });
  if (points.length) drawTail(points[0], cell);
  if (points.length) drawHead(points[points.length - 1], cell, state.direction);
  requestAnimationFrame(draw);
}

function drawTail(point, cell) { ctx.strokeStyle = '#d5e1ed'; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(point.x, point.y, cell * .19, 0, Math.PI * 2); ctx.stroke(); }
function drawHead(point, cell, direction) {
  const vectors = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] }, [dx, dy] = vectors[direction] || vectors.right;
  const px = -dy, py = dx, eyeDistance = cell * .105, front = cell * .13;
  ctx.fillStyle = colors.head; ctx.shadowColor = colors.head; ctx.shadowBlur = 8; ctx.beginPath(); ctx.arc(point.x, point.y, cell * .29, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
  ctx.fillStyle = colors.eye;
  [1, -1].forEach(side => { ctx.beginPath(); ctx.arc(point.x + dx * front + px * eyeDistance * side, point.y + dy * front + py * eyeDistance * side, cell * .045, 0, Math.PI * 2); ctx.fill(); });
  ctx.fillStyle = '#efffe0'; ctx.beginPath(); ctx.moveTo(point.x + dx * cell * .39, point.y + dy * cell * .39); ctx.lineTo(point.x + px * cell * .1, point.y + py * cell * .1); ctx.lineTo(point.x - px * cell * .1, point.y - py * cell * .1); ctx.closePath(); ctx.fill();
}

function paint(next) {
  state = next;
  document.getElementById('length').textContent = `${state.length}/${state.grid_size ** 2}`;
  document.getElementById('status').textContent = state.status.toUpperCase();
  document.getElementById('strength-bar').style.width = `${state.length / (state.grid_size ** 2) * 100}%`;
  document.getElementById('toggle').textContent = running ? 'Pause' : 'Resume';
  document.getElementById('freeze').classList.toggle('active', !running);
}

async function request(path) {
  if (inFlight) return;
  inFlight = true;
  try { const response = await fetch(path, { method: path.endsWith('reset') ? 'POST' : 'GET', cache: 'no-store' }); paint(await response.json()); }
  catch (error) { document.getElementById('food-note').textContent = 'Dashboard connection lost'; }
  finally { inFlight = false; }
}
function loop() { clearTimeout(timer); if (running) timer = setTimeout(async () => { await request('/api/tick'); loop(); }, delay); }
document.getElementById('toggle').onclick = () => { running = !running; request('/api/state'); loop(); };
document.getElementById('add-food').onclick = async () => {
  const count = Math.max(1, Math.min(10, Number(document.getElementById('food-count').value) || 1));
  document.getElementById('food-note').textContent = 'Adding food…';
  await request(`/api/food?count=${count}`);
  document.getElementById('food-note').textContent = 'Food added. Clear the board to resume single-food mode.';
};
document.getElementById('reset').onclick = async () => {
  if (document.getElementById('restart-overlay').classList.contains('show')) return;
  running = false;
  document.getElementById('restart-overlay').classList.add('show');
  await new Promise(resolve => setTimeout(resolve, 720));
  await request('/api/reset');
  document.getElementById('restart-overlay').classList.remove('show');
  running = true;
  loop();
};
document.getElementById('speed').oninput = event => { delay = Number(event.target.value); document.getElementById('speed-value').textContent = `${delay} ms`; };
document.addEventListener('keydown', event => {
  if (!document.getElementById('shortcut-toggle').checked) return;
  if (event.code === 'Space') { event.preventDefault(); document.getElementById('toggle').click(); }
  if (event.key.toLowerCase() === 'r') document.getElementById('reset').click();
});
request('/api/state'); loop(); requestAnimationFrame(draw);
</script>
</body>
</html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        if self.path == "/":
            self._send(HTML.encode(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self._send_json(GAME.state())
        elif self.path == "/api/tick":
            GAME.tick()
            self._send_json(GAME.state())
        elif urlparse(self.path).path == "/api/food":
            count = int(parse_qs(urlparse(self.path).query).get("count", [1])[0])
            GAME.add_food(count)
            self._send_json(GAME.state())
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        if urlparse(self.path).path == "/api/reset":
            GAME.reset()
            self._send_json(GAME.state())
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def _send_json(self, value: dict[str, Any]) -> None:
        self._send(json.dumps(value).encode(), "application/json")

    def _send(self, body: bytes, content_type: str) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    address = ("127.0.0.1", 8765)
    server = ThreadingHTTPServer(address, DashboardHandler)
    url = f"http://{address[0]}:{address[1]}"
    print(f"Snake dashboard: {url}")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
