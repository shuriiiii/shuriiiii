"""Draw a Pac-Man animation of a GitHub contribution graph as dist/pacman.svg."""
import os
import random
import re
import urllib.request
from datetime import date

USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "shuriiiii")
STEP = 0.13   # seconds Pac-Man takes per square
PAUSE = 4.0   # seconds GAME OVER stays on screen
WALL_SHARE = 0.3  # share of empty days that become walls
GHOST_REST = 5    # ghosts stand still one move in this many
GAP = 16      # distance between squares
COLOURS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]

page = urllib.request.urlopen(f"https://github.com/users/{USER}/contributions").read().decode()
days = {}
for tag in re.findall(r"<td[^>]*data-date[^>]*>", page):
    day = date.fromisoformat(re.search(r'data-date="([^"]+)"', tag)[1])
    days[day] = int(re.search(r'data-level="(\d)"', tag)[1])
if len(days) < 300:
    raise SystemExit("Could not read the contribution graph")

start = min(days).toordinal() - min(days).isoweekday() % 7   # a Sunday
cells = {divmod(d.toordinal() - start, 7): level for d, level in days.items()}
weeks = max(week for week, _ in cells) + 1
width, height = weeks * GAP + 20, 7 * GAP + 20

# A new game every run: different walls and a different route.
board = [(w, r) for w in range(weeks) for r in range(7)]
food = {cell for cell, level in cells.items() if level}


def neighbours(cell, walls):
    w, r = cell
    near = [(w + 1, r), (w - 1, r), (w, r + 1), (w, r - 1)]
    return [(x, y) for x, y in near if 0 <= x < weeks and 0 <= y < 7 and (x, y) not in walls]


def routes(start_cell, walls):
    """Shortest route back to start_cell from every square that can reach it."""
    came = {start_cell: None}
    queue = [start_cell]
    for cell in queue:
        near = neighbours(cell, walls)
        random.shuffle(near)
        for other in near:
            if other not in came:
                came[other] = cell
                queue.append(other)
    return came


def build_walls():
    """Walls go on empty days only, and never cut any square off."""
    walls = set()
    empty = [cell for cell in board if cell not in food]
    random.shuffle(empty)
    for cell in empty:
        if len(walls) >= len(empty) * WALL_SHARE:
            break
        walls.add(cell)
        first_open = next(c for c in board if c not in walls)
        if len(routes(first_open, walls)) != len(board) - len(walls):
            walls.remove(cell)
    return walls


def shortest(start_cell, goals, walls, blocked=()):
    """Steps from start_cell to the nearest goal, going round blocked squares."""
    came = {start_cell: None}
    queue = [start_cell]
    for cell in queue:
        if cell in goals and cell != start_cell:
            steps = []
            while cell != start_cell:
                steps.insert(0, cell)
                cell = came[cell]
            return steps
        near = neighbours(cell, walls)
        random.shuffle(near)
        for other in near:
            if other not in came and other not in blocked:
                came[other] = cell
                queue.append(other)
    return []


def eater_move(here, left, ghosts, walls):
    """Go for the closest dot by a route the ghosts cannot reach soon; otherwise flee."""
    for margin in (3, 2, 1):
        danger = set(ghosts)
        for _ in range(margin):
            danger |= {n for cell in danger for n in neighbours(cell, walls)}
        steps = shortest(here, left, walls, danger - {here})
        if steps:
            return steps[0]
    away = [routes(ghost, walls) for ghost in ghosts]

    def distance(came, cell):
        count = 0
        while came[cell] is not None:
            cell, count = came[cell], count + 1
        return count

    options = neighbours(here, walls) + [here]
    random.shuffle(options)
    return max(options, key=lambda c: (min(distance(came, c) for came in away), len(neighbours(c, walls))))


def ghost_move(ghost, target, walls, other):
    steps = shortest(ghost, {target}, walls, {other}) or shortest(ghost, {target}, walls)
    return steps[0] if steps else random.choice(neighbours(ghost, walls) or [ghost])


def play():
    """Play one game. Returns None if Pac-Man is caught or takes too long."""
    walls = build_walls()
    open_cells = [c for c in board if c not in walls]
    path = [random.choice(open_cells)]
    far = [c for c in open_cells if abs(c[0] - path[0][0]) > 15]
    red, pink = [[c] for c in random.sample(far, 2)]
    left = food - {path[0]}
    corner = random.choice(open_cells)
    for tick in range(1, 1500):
        here = path[-1]
        path.append(eater_move(here, left, (red[-1], pink[-1]), walls))
        left.discard(path[-1])
        if path[-1] in (red[-1], pink[-1]):
            return None

        # Ghosts hunt for a while, then back off to a corner, as in the arcade game.
        if tick % 70 == 0:
            corner = random.choice(open_cells)
        hunting = tick % 70 < 50
        now = path[-1]
        # Red chases. Pink aims a few squares ahead to cut Pac-Man off.
        ahead = now
        for _ in range(4):
            step = (ahead[0] + now[0] - here[0], ahead[1] + now[1] - here[1])
            if step == ahead or step not in neighbours(ahead, walls):
                break
            ahead = step
        close = abs(pink[-1][0] - now[0]) + abs(pink[-1][1] - now[1]) <= 4
        targets = (now, now if close else ahead) if hunting else (corner, open_cells[0])
        for i, (ghost, target) in enumerate(zip((red, pink), targets)):
            other = pink[-1] if i == 0 else red[-1]
            # Ghosts are a little slower than Pac-Man.
            resting = tick % GHOST_REST == i
            ghost.append(ghost[-1] if resting else ghost_move(ghost[-1], target, walls, other))
            if ghost[-1] == now:
                return None
        if not left:
            return walls, path, red, pink
    return None


for attempt in range(1, 400):
    game = play()
    if game:
        break
else:
    raise SystemExit("Pac-Man was caught every time; lower WALL_SHARE")
walls, path, red, pink = game
print(f"Won game {attempt} in {len(path)} moves")

eat_time = len(path) * STEP
total = eat_time + PAUSE
times = [i * STEP / total for i in range(len(path))] + [1]
key_times = ";".join(f"{t:.5f}" for t in times)


def centre(week, row):
    return f"{10 + week * GAP + 6},{10 + row * GAP + 6}"


def switch(attribute, before, after, at):
    return (f'<animate attributeName="{attribute}" values="{before};{after}" keyTimes="0;{at:.5f}" '
            f'calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite"/>')


def move(route):
    points = [centre(*cell) for cell in route]
    points.append(points[-1])
    return (f'<animateTransform attributeName="transform" type="translate" values="{";".join(points)}" '
            f'keyTimes="{key_times}" dur="{total:.2f}s" repeatCount="indefinite"/>')


svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
       f'<rect width="{width}" height="{height}" rx="8" fill="#0d1117"/>']

eaten = {}
for i, cell in enumerate(path):
    eaten.setdefault(cell, i)

for week, row in board:
    x, y = 10 + week * GAP, 10 + row * GAP
    if (week, row) in walls:
        svg.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="3" fill="#10173a" '
                   'stroke="#3b5bff" stroke-width="1.5"/>')
        continue
    level = cells.get((week, row), 0)
    box = f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="{COLOURS[level]}"'
    if level:
        at = max(eaten[week, row] * STEP / total, 0.00001)
        svg.append(box + ">" + switch("fill", COLOURS[level], COLOURS[0], at) + "</rect>")
    else:
        svg.append(box + "/>")

# Red chases and pink cuts off.
for colour, ghost in (("#ff4d4d", red), ("#ffb8ff", pink)):
    svg.append(f'<g>{move(ghost)}<path d="M-7 7V-1a7 7 0 0 1 14 0V7L3.5 4 0 7-3.5 4Z" fill="{colour}"/>'
               '<circle cx="-2.5" cy="-1" r="2" fill="#fff"/><circle cx="3" cy="-1" r="2" fill="#fff"/></g>')

# Pac-Man, facing the way he is going.
angles = [0]
for (w1, r1), (w2, r2) in zip(path, path[1:]):
    angles[-1] = {(1, 0): 0, (-1, 0): 180, (0, 1): 90, (0, -1): -90}.get((w2 - w1, r2 - r1), angles[-1])
    angles.append(angles[-1])
angles.append(angles[-1])
opened = "M0 0L7 -5A8.6 8.6 0 1 0 7 5Z"
closed = "M0 0L8.6 -0.5A8.6 8.6 0 1 0 8.6 0.5Z"
svg.append(f'<g>{move(path)}<path fill="#ffdd00" d="{opened}">'
           f'<animateTransform attributeName="transform" type="rotate" values="{";".join(map(str, angles))}" '
           f'keyTimes="{key_times}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite"/>'
           f'<animate attributeName="d" values="{opened};{closed};{opened}" dur="0.3s" repeatCount="indefinite"/>'
           '</path></g>')

svg.append(f'<g opacity="0">{switch("opacity", 0, 1, eat_time / total)}'
           f'<rect width="{width}" height="{height}" rx="8" fill="#0d1117"/>'
           f'<text x="{width / 2}" y="{height / 2 + 11}" text-anchor="middle" font-family="monospace" '
           'font-size="32" font-weight="bold" fill="#ffdd00">GAME OVER</text></g></svg>')

os.makedirs("dist", exist_ok=True)
with open("dist/pacman.svg", "w", encoding="utf-8") as file:
    file.write("".join(svg))
print(f"{len(days)} days, {sum(1 for v in days.values() if v)} with contributions")
