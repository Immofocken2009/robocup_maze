"""Zufällige Labyrinthe nach dem Regelwerk RoboCupJunior Rescue Maze 2026 (eine Ebene).

Umgesetzt:
- Kacheln mit Wänden auf den Kanten, Randwand (3.1)
- Gänge mit Sackgassen und Schleifen, Foyers = offene Räume (3.3.4)
- freistehende Wände, dadurch Floating Tiles (3.3.1)
- Start beliebig im Feld (3.3.5)
- schwarze, blaue, silberne Kacheln (3.2); schwarze nur so, dass alles andere erreichbar bleibt (5.3.7)
- Gefahrenzone: komplett ummauert, rote Eingangskachel, blockiert nichts, Start nicht darin (3.5)

Schwierigkeit (`difficulty`, 0 normal, 1 schwer, 2 extrem): die Regeln (lösbar, Gefahrenzone ummauert, Start nicht darin) gelten in jeder Stufe, schwerer
heißt nur: längere gerade Gänge und Sackgassenketten, weniger Abkürzungen, größere Foyers mit mehr freistehenden Wänden, schwarze Kacheln in Gängen
(erzeugen Floating Tiles), blaue Kacheln in Gängen, Silber weit vom Start, bei „extrem“ zusätzlich ein spiegelsymmetrisches Feld (mehrdeutige Orientierung)
und zwei Gefahrenzonen. Die Werte stehen in `DIFFICULTY` und sind von den echten Feldern abgeleitet (docs/recherche/).

Gleiche Einstellungen + gleicher Seed ergeben immer dasselbe Labyrinth.
"""
import random
from collections import deque
from dataclasses import dataclass

from navigation.maze_map import Dir, Pos, step

Edge = tuple[Pos, Pos]

DIFFICULTY_NAMES = {0: "normal", 1: "schwer", 2: "extrem"}
DIFFICULTY = {
    # straight: Wahrscheinlichkeit, im Gang geradeaus weiterzugehen (lange Gänge); loops: Anteil entfernter Wände (Abkürzungen)
    # foyer_div: ein Foyer je so viele Kacheln; foyer_sizes: erlaubte Größen; island_walls: freistehende Wände im 3x3-Foyer (höchstens 3, nie alle 4)
    # free_walls: zusätzliche freistehende Wandstücke (beide Enden berühren nichts), black_extra: so viele schwarze Kacheln mehr (insgesamt höchstens 3 bei Standardwerten, wie die offiziellen Felder);
    # corridor_special: schwarz/blau bevorzugt in Gängen; far_silver: Silber weit vom Start; mirror: spiegelsymmetrisches Feld; min_zones: mindestens so viele Gefahrenzonen
    0: dict(straight=0.0, loops=0.12, foyer_div=28, foyer_sizes=((2, 2), (3, 2), (2, 3)), island_walls=(1, 2), black_extra=0, free_walls=0,
            corridor_special=False, far_silver=False, mirror=False, min_zones=0),
    1: dict(straight=0.65, loops=0.09, foyer_div=14, foyer_sizes=((4, 3), (3, 4), (3, 3), (4, 4)), island_walls=(2, 3), black_extra=1, free_walls=4,
            corridor_special=True, far_silver=True, mirror=False, min_zones=1),
    2: dict(straight=0.9, loops=0.05, foyer_div=11, foyer_sizes=((4, 4), (4, 4), (4, 3), (3, 4), (5, 3)), island_walls=(3, 3), black_extra=2, free_walls=7,
            corridor_special=True, far_silver=True, mirror=True, min_zones=2),
}


@dataclass
class _Zone:
    tiles: set[Pos]
    entrance: Pos   # rote Kachel (in der Zone)
    outside: Pos    # Nachbarkachel außerhalb, über die man hineinkommt


class _Grid:
    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.all = {(x, y) for x in range(width) for y in range(height)}
        self.walls: set[Edge] = set()
        for p in self.all:
            for q in self.neighbors(p):
                self.walls.add(_edge(p, q))

    def neighbors(self, p: Pos) -> list[Pos]:
        return [q for q in (step(p, d) for d in Dir) if q in self.all]

    def open(self, a: Pos, b: Pos):
        self.walls.discard(_edge(a, b))

    def is_open(self, a: Pos, b: Pos) -> bool:
        return _edge(a, b) not in self.walls


def _edge(a: Pos, b: Pos) -> Edge:
    return (a, b) if a < b else (b, a)


def generate(width: int, height: int, black: int = 2, blue: int = 2, silver: int = 3,
             zones: int = 1, seed: int | None = None, difficulty: int = 0) -> tuple[dict, list[str]]:
    """Erzeugt ein Labyrinth im JSON-Format von simulation/mazes/. Gibt (Daten, Warnungen) zurück."""
    if seed is None:
        seed = random.randrange(1_000_000)
    difficulty = max(0, min(2, int(difficulty)))
    knobs = DIFFICULTY[difficulty]
    if difficulty:
        black = black + knobs["black_extra"] if black < 3 else black       # schwerer: mehr Löcher, aber nicht über die 3 der offiziellen Felder hinaus
        black = min(black, 3) if black - knobs["black_extra"] < 3 else black
        zones = max(zones, knobs["min_zones"])
    rng = random.Random(seed)
    grid = _Grid(width, height)
    warnings: list[str] = []

    zone_list = _place_zones(grid, zones, rng, warnings)
    zone_tiles = set().union(*(z.tiles for z in zone_list))
    main = grid.all - zone_tiles

    _carve_maze(grid, main, rng, knobs["straight"])
    for zone in zone_list:
        _carve_maze(grid, zone.tiles, rng)
        grid.open(zone.entrance, zone.outside)
    _add_loops(grid, main, rng, knobs["loops"])
    foyers = _carve_foyers(grid, main, rng, knobs["foyer_div"], knobs["foyer_sizes"])
    _add_island(grid, foyers, rng, knobs["island_walls"])
    _add_free_walls(grid, main, rng, knobs["free_walls"])
    if knobs["mirror"]:             # zuletzt: sonst zerstören Schleifen, Räume und Inseln die Symmetrie wieder
        _mirror(grid, main, rng)

    start = rng.choice(sorted(main))
    start_dir = rng.choice(list(Dir))
    floors = {p: "normal" for p in grid.all}
    for zone in zone_list:
        floors[zone.entrance] = "red"

    # Sonderkacheln nur außerhalb der Gefahrenzone und nicht auf dem Start
    candidates = sorted(main - {start})
    rng.shuffle(candidates)
    if knobs["corridor_special"]:       # Gänge und Kreuzungen zuerst: schwarze Kacheln dort erzeugen Floating Tiles, die Lösbarkeit prüft `_place_black`
        candidates.sort(key=lambda p: -_degree(grid, p))
    placed = _place_black(grid, floors, candidates, black, start)
    if placed < black:
        warnings.append(f"Nur {placed} von {black} schwarzen Kacheln passen, ohne Wege zu blockieren")
    free = [p for p in candidates if floors[p] == "normal"]
    for kind, count in (("silver", silver), ("blue", blue)):
        if count > len(free):
            warnings.append(f"Zu wenig Platz: nur {len(free)} statt {count} Kacheln '{kind}'")
        if kind == "silver" and knobs["far_silver"]:
            dist = _distances(grid, floors, start)
            free.sort(key=lambda p: -dist.get(p, 0))        # Checkpoints weit vom Start
        elif kind == "blue" and knobs["corridor_special"]:
            free.sort(key=lambda p: _degree(grid, p) != 2)   # blau in reinen Gängen (muss überquert werden)
        for p in free[:count]:
            floors[p] = kind
        free = free[count:]

    tiles = []
    for (x, y) in sorted(grid.all, key=lambda p: (-p[1], p[0])):
        walls = "".join(d.name for d in Dir
                        if step((x, y), d) not in grid.all
                        or not grid.is_open((x, y), step((x, y), d)))
        tiles.append({"x": x, "y": y, "walls": walls, "floor": floors[(x, y)]})
    data = {
        "width": width, "height": height,
        "start": list(start), "start_dir": start_dir.name,
        "seed": seed,
        "params": {"black": black, "blue": blue, "silver": silver, "zones": zones, "difficulty": difficulty},
        "tiles": tiles,
    }
    return data, warnings


def _place_zones(grid: _Grid, count: int, rng: random.Random, warnings: list[str]) -> list[_Zone]:
    zones: list[_Zone] = []
    taken: set[Pos] = set()
    for _ in range(count):
        for _attempt in range(200):
            zw, zh = rng.choice((2, 3)), rng.choice((2, 3))
            if zw >= grid.width or zh >= grid.height:
                continue
            x0, y0 = rng.randrange(grid.width - zw + 1), rng.randrange(grid.height - zh + 1)
            rect = {(x, y) for x in range(x0, x0 + zw) for y in range(y0, y0 + zh)}
            near = rect | {q for p in rect for q in grid.neighbors(p)}
            if near & taken:
                continue   # Zonen sollen sich nicht berühren
            main = grid.all - taken - rect
            if len(main) < max(6, len(grid.all) // 2) or not _connected(grid, main):
                continue   # Rest des Feldes muss groß genug und zusammenhängend bleiben
            doors = [(p, q) for p in sorted(rect) for q in grid.neighbors(p) if q in main]
            entrance, outside = rng.choice(doors)
            zones.append(_Zone(rect, entrance, outside))
            taken |= rect
            break
        else:
            warnings.append("Gefahrenzone passt nicht ins Feld")
            break
    return zones


def _connected(grid: _Grid, area: set[Pos]) -> bool:
    if not area:
        return False
    first = next(iter(area))
    seen, todo = {first}, [first]
    while todo:
        for q in grid.neighbors(todo.pop()):
            if q in area and q not in seen:
                seen.add(q)
                todo.append(q)
    return seen == area


def _carve_maze(grid: _Grid, area: set[Pos], rng: random.Random, straight: float = 0.0):
    """Gänge: zufällige Tiefensuche, jede Kachel wird genau einmal angebunden (keine Schleifen).
    straight > 0: mit dieser Wahrscheinlichkeit weiter geradeaus, soweit möglich (lange Gänge)."""
    start = rng.choice(sorted(area))
    seen, stack = {start}, [start]
    last: tuple[int, int] | None = None
    while stack:
        p = stack[-1]
        options = [q for q in grid.neighbors(p) if q in area and q not in seen]
        if not options:
            stack.pop()
            last = None
            continue
        ahead = [q for q in options if last is not None and (q[0] - p[0], q[1] - p[1]) == last]
        q = ahead[0] if ahead and rng.random() < straight else rng.choice(options)
        last = (q[0] - p[0], q[1] - p[1])
        grid.open(p, q)
        seen.add(q)
        stack.append(q)


def _mirror(grid: _Grid, area: set[Pos], rng: random.Random):
    """Spiegelsymmetrie: die Wände der linken Hälfte werden auf die rechte gespiegelt (Orientierung wird mehrdeutig). Danach werden Teile,
    die dabei getrennt wurden, mit wenigen Öffnungen verbunden (Symmetrie bleibt dadurch fast, nicht ganz)."""
    w = grid.width
    for a in sorted(area):
        if a[0] >= w // 2:
            continue
        for b in grid.neighbors(a):
            if b[0] >= w // 2 or b not in area:
                continue
            ma, mb = (w - 1 - a[0], a[1]), (w - 1 - b[0], b[1])
            if ma in area and mb in area and ma != mb:
                if grid.is_open(a, b):
                    grid.open(ma, mb)
                else:
                    grid.walls.add(_edge(ma, mb))
    _connect(grid, area, rng)


def _connect(grid: _Grid, area: set[Pos], rng: random.Random):
    """Öffnet zufällige Wände zwischen getrennten Teilen von `area`, bis alles zusammenhängt."""
    while True:
        comp = _components(grid, area)
        if len(comp) <= 1:
            return
        main = comp[0]
        options = sorted((a, b) for a in main for b in grid.neighbors(a) if b in area and b not in main)
        a, b = rng.choice(options)
        grid.open(a, b)


def _components(grid: _Grid, area: set[Pos]) -> list[set[Pos]]:
    left, result = set(area), []
    while left:
        first = min(left)
        seen, todo = {first}, [first]
        while todo:
            p = todo.pop()
            for q in grid.neighbors(p):
                if q in left and q not in seen and grid.is_open(p, q):
                    seen.add(q)
                    todo.append(q)
        result.append(seen)
        left -= seen
    return result


def _vertex_edges(v: tuple[int, int]) -> list[Edge]:
    """Die vier Kanten (als Kachelpaare), die an der Ecke v = (x, y) zusammentreffen; Ecke (x, y) liegt links unten an Kachel (x, y)."""
    x, y = v
    return [_edge((x - 1, y), (x, y)), _edge((x - 1, y - 1), (x, y - 1)),    # senkrechte Wandstücke unten und oben links/rechts
            _edge((x, y - 1), (x, y)), _edge((x - 1, y - 1), (x - 1, y))]    # waagerechte Wandstücke links und rechts


def _edge_vertices(a: Pos, b: Pos) -> tuple[tuple[int, int], tuple[int, int]]:
    """Die beiden Endecken des Wandstücks zwischen den Nachbarkacheln a und b."""
    if a[0] != b[0]:
        x = max(a[0], b[0])
        return (x, a[1]), (x, a[1] + 1)
    y = max(a[1], b[1])
    return (a[0], y), (a[0] + 1, y)


def _add_free_walls(grid: _Grid, area: set[Pos], rng: random.Random, count: int):
    """Freistehende Wandstücke (beide Enden berühren keine andere Wand und nicht den Rand): erzeugen Kacheln, die man nur über freistehende Wände
    erreicht (Floating Tiles, dreifache Punkte). Nie so, dass `area` zerfällt."""
    edges = sorted(_edge(a, b) for a in area for b in grid.neighbors(a) if b in area and a < b and grid.is_open(a, b))
    rng.shuffle(edges)
    placed = 0
    for a, b in edges:
        if placed == count:
            break
        ends = _edge_vertices(a, b)
        if any(v[0] <= 0 or v[1] <= 0 or v[0] >= grid.width or v[1] >= grid.height for v in ends):
            continue                                    # Ecke liegt am Rand: Wand wäre angehängt
        if any(e in grid.walls for v in ends for e in _vertex_edges(v) if e != _edge(a, b)):
            continue                                    # berührt eine andere Wand
        grid.walls.add(_edge(a, b))
        if len(_components(grid, area)) > 1:
            grid.walls.discard(_edge(a, b))
            continue
        placed += 1


def _degree(grid: _Grid, p: Pos) -> int:
    """Zahl der offenen Kanten der Kachel (2 = Gang, 3-4 = Kreuzung, 1 = Sackgasse)."""
    return sum(1 for q in grid.neighbors(p) if grid.is_open(p, q))


def _distances(grid: _Grid, floors: dict[Pos, str], start: Pos) -> dict[Pos, int]:
    dist, todo = {start: 0}, deque([start])
    while todo:
        p = todo.popleft()
        for q in grid.neighbors(p):
            if q not in dist and floors[q] != "black" and grid.is_open(p, q):
                dist[q] = dist[p] + 1
                todo.append(q)
    return dist


def _add_loops(grid: _Grid, area: set[Pos], rng: random.Random, chance: float = 0.12):
    """Einzelne Wände entfernen: es entstehen Schleifen und freistehende Wände."""
    for a, b in sorted(grid.walls):
        if a in area and b in area and rng.random() < chance:
            grid.open(a, b)


def _carve_foyers(grid: _Grid, area: set[Pos], rng: random.Random, divisor: int = 28,
                  extra_sizes: tuple[tuple[int, int], ...] = ((2, 2), (3, 2), (2, 3))) -> list[tuple[int, int, int, int]]:
    """Offene Räume: alle Innenwände eines Rechtecks entfernen. Erster Raum möglichst 3x3."""
    count = len(area) // divisor
    foyers = []
    for i in range(count):
        sizes = [(3, 3)] if i == 0 else list(extra_sizes)
        sizes = [(w, h) for w, h in sizes if w <= grid.width and h <= grid.height] or [(2, 2)]    # schmale Felder: nur was hineinpasst
        for _attempt in range(100):
            w, h = rng.choice(sizes)
            x0, y0 = rng.randrange(grid.width - w + 1), rng.randrange(grid.height - h + 1)
            rect = {(x, y) for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
            if not rect <= area or any(_overlaps(rect, f) for f in foyers):
                continue
            for p in rect:
                for q in grid.neighbors(p):
                    if q in rect:
                        grid.open(p, q)
            foyers.append((x0, y0, w, h))
            break
    return foyers


def _overlaps(rect: set[Pos], foyer: tuple[int, int, int, int]) -> bool:
    x0, y0, w, h = foyer
    return any(x0 <= x < x0 + w and y0 <= y < y0 + h for x, y in rect)


def _add_island(grid: _Grid, foyers: list[tuple[int, int, int, int]], rng: random.Random,
                island_walls: tuple[int, int] = (1, 2)):
    """In einem 3x3-Raum (oder größer) einige Wände an der Mittelkachel aufstellen (höchstens 3, nie alle vier: sonst wäre die Kachel unerreichbar).
    Ihre Enden berühren keine andere Wand, sie stehen also frei (Insel). Normal nur im ersten solchen Raum, schwerer in allen."""
    many = island_walls[1] >= 3
    for x0, y0, w, h in foyers:
        if w >= 3 and h >= 3:
            center = (x0 + 1, y0 + 1)
            for d in rng.sample(list(Dir), rng.randint(*island_walls)):
                grid.walls.add(_edge(center, step(center, d)))
            if not many:
                return


def _place_black(grid: _Grid, floors: dict[Pos, str], candidates: list[Pos],
                 count: int, start: Pos) -> int:
    """Schwarze Kacheln nur dort, wo danach alle anderen Kacheln noch erreichbar sind."""
    placed = 0
    for p in candidates:
        if placed == count:
            break
        if floors[p] != "normal":
            continue
        floors[p] = "black"
        if _all_reachable(grid, floors, start):
            placed += 1
        else:
            floors[p] = "normal"
    return placed


def _all_reachable(grid: _Grid, floors: dict[Pos, str], start: Pos) -> bool:
    seen, todo = {start}, deque([start])
    while todo:
        p = todo.popleft()
        for q in grid.neighbors(p):
            if q not in seen and floors[q] != "black" and grid.is_open(p, q):
                seen.add(q)
                todo.append(q)
    return len(seen) == sum(1 for f in floors.values() if f != "black")
