"""Wegplanung: Dijkstra über (Kachel, Blickrichtung).

Ergebnis ist eine Liste von Aktionen: "F" (vorwärts), "B" (rückwärts, Blickrichtung bleibt),
"L" (links drehen), "R" (rechts drehen).
"""
import heapq
import itertools
from collections.abc import Callable

import config
from navigation.maze_map import Dir, MazeMap, Pos, TileType, step
from navigation.obstacles import may_enter, may_turn

State = tuple[Pos, Dir]


def plan_path(maze: MazeMap, pos: Pos, heading: Dir, targets: set[Pos]) -> list[str] | None:
    """Günstigster Weg zu einer der Zielkacheln, oder None wenn keine erreichbar ist.

    Gefahren wird nur über besuchte Kacheln. Eine unbesuchte Kachel darf nur
    das Ziel selbst sein (Grenzkachel).
    """
    start: State = (pos, heading)
    best = {start: 0.0}
    came_from: dict[State, tuple[State, str]] = {}
    counter = itertools.count()   # Gleichstand: zuerst gefundene Zustände zuerst
    heap = [(0.0, next(counter), start)]

    while heap:
        cost, _, state = heapq.heappop(heap)
        if cost > best[state]:
            continue
        p, h = state
        if p in targets:
            return _actions(came_from, state)
        for action, nxt, step_cost in _moves(maze, p, h, targets):
            new_cost = cost + step_cost
            if new_cost < best.get(nxt, float("inf")):
                best[nxt] = new_cost
                came_from[nxt] = (state, action)
                heapq.heappush(heap, (new_cost, next(counter), nxt))
    return None


def _moves(maze: MazeMap, pos: Pos, heading: Dir, targets: set[Pos]):
    if maze.is_passable(pos, heading) and may_enter(maze, pos, heading):
        nxt = step(pos, heading)
        if nxt in maze.visited or nxt in targets:
            cost = config.PLAN_COST_FORWARD
            if maze.kind(nxt) is TileType.BLUE:   # blau ist nur bekannt, wenn schon besucht
                cost += config.PLAN_COST_BLUE_REVISIT
            if maze.blocked(pos, heading):        # hier war er schon einmal blockiert: lieber ein Umweg
                cost += config.PLAN_COST_SUSPECT
            yield "F", (nxt, heading), cost
    # Rückwärts nur auf eine besuchte Kachel: der Farbsensor sitzt vorne, Schwarz/Rot hinter dem Roboter würde nicht erkannt.
    # Nicht über eine Kante mit „blockiert“-Verdacht: hinten ist nichts sichtbar, dort würde er sich verkeilen.
    if maze.is_passable(pos, heading.back()) and not maze.blocked(pos, heading.back()):
        back = step(pos, heading.back())
        if back in maze.visited and back not in maze.obstacles:     # rückwärts nie in ein Hindernis
            cost = config.PLAN_COST_BACKWARD
            if maze.kind(back) is TileType.BLUE:
                cost += config.PLAN_COST_BLUE_REVISIT
            yield "B", (back, heading), cost
    if may_turn(maze, pos):                     # neben einem Hindernis wird nicht gedreht
        yield "L", (pos, heading.left()), config.PLAN_COST_TURN
        yield "R", (pos, heading.right()), config.PLAN_COST_TURN


def _actions(came_from: dict[State, tuple[State, str]], state: State) -> list[str]:
    actions = []
    while state in came_from:
        state, action = came_from[state]
        actions.append(action)
    actions.reverse()
    return actions


def follow(pos: Pos, heading: Dir, actions: list[str]) -> list[State]:
    """Alle Zustände, die beim Abfahren der Aktionen durchlaufen werden (inkl. Start)."""
    states = [(pos, heading)]
    for a in actions:
        if a == "F":
            pos = step(pos, heading)
        elif a == "B":
            pos = step(pos, heading.back())
        elif a == "L":
            heading = heading.left()
        else:
            heading = heading.right()
        states.append((pos, heading))
    return states


def action_kinds(maze: MazeMap, pos: Pos, heading: Dir, actions: list[str],
                 is_fast: Callable[[Pos, Dir], bool] | None = None) -> list[str]:
    """Art jeder Aktion für die Zeitschätzung, in der Reihenfolge der Ausführung:
    "N" vorwärts auf eine neue (unbesuchte) Kachel, "F" vorwärts auf eine besuchte, "K" vorwärts auf eine besuchte im schnellen Tempo
    (`is_fast(von, Blickrichtung)` sagt, ob die Fahrt schnell ist), "B" rückwärts, "T" 90°-Drehung, "W" Warten auf einer blauen Kachel
    (steht nach der Fahrt auf die blaue Kachel)."""
    kinds = []
    states = follow(pos, heading, actions)
    for a, (p, _), (q, h) in zip(actions, states, states[1:]):
        if a in ("F", "B"):
            if a == "B":
                kinds.append("B")
            elif q not in maze.visited:
                kinds.append("N")
            else:
                kinds.append("K" if is_fast is not None and is_fast(p, h) else "F")
            if maze.kind(q) is TileType.BLUE:
                kinds.append("W")
        else:
            kinds.append("T")
    return kinds


def estimate_time(maze: MazeMap, pos: Pos, heading: Dir, actions: list[str],
                  times: dict[str, float] | None = None,
                  is_fast: Callable[[Pos, Dir], bool] | None = None) -> float:
    """Geschätzte Fahrzeit in Sekunden für eine Aktionsliste (reine Zeit, ohne Planungsaufschläge).
    `times` ersetzt die Werte aus config je Art: {"F": Kachel vorwärts, "B": rückwärts, "T": 90°-Drehung, optional "N" (neue Kachel) und
    "K" (schnell auf bekannte Kachel); fehlt "N" oder "K", gilt "F")}. Ohne `is_fast` gibt es keine schnellen Fahrten."""
    t = {"F": config.MOVE_TIME_S, "B": config.MOVE_BACK_TIME_S, "T": config.TURN_TIME_S, **(times or {})}
    t.setdefault("N", t["F"])
    t.setdefault("K", t["F"])
    t["W"] = config.BLUE_WAIT_S
    return sum(t[kind] for kind in action_kinds(maze, pos, heading, actions, is_fast))


class TimeModel:
    """Lernt aus dem Lauf, wie lange die Aktionsarten dauern (N, F, K, B, T, siehe `action_kinds`), und schätzt damit Zeit und Streuung eines Wegs.

    Je Art: Anzahl, Mittel und Streuung (Welford) der erfolgreichen Aktionen. Die Erwartung ist das mit `TIME_PRIOR_N` Messungen zum Startwert
    geschrumpfte Mittel (wenige Messungen bleiben nahe am Startwert, viele bestimmen es; sie kann auch unter dem Startwert liegen). Die Streuung wird
    ebenso geschrumpft. Dazu die Verlustzeit verfehlter Aktionen (blockiert, schwarz erkannt) als Zuschlag je erfolgreicher Fahrt. Keine Hardware."""

    KINDS = ("N", "F", "K", "B", "T")
    MOVES = ("N", "F", "K", "B")

    def __init__(self):
        self.n = dict.fromkeys(self.KINDS, 0)
        self.mean = dict.fromkeys(self.KINDS, 0.0)
        self._m2 = dict.fromkeys(self.KINDS, 0.0)
        self.loss_s = 0.0           # Zeit aller Aktionen ohne Erfolg
        self.loss_events = 0

    # --- Lernen -------------------------------------------------------------

    def add(self, kind: str, seconds: float):
        self.n[kind] += 1
        delta = seconds - self.mean[kind]
        self.mean[kind] += delta / self.n[kind]
        self._m2[kind] += delta * (seconds - self.mean[kind])

    def add_loss(self, seconds: float):
        self.loss_s += max(0.0, seconds)
        self.loss_events += 1

    # --- Werte --------------------------------------------------------------

    @staticmethod
    def prior(kind: str) -> float:
        """Startwert aus config (bis genug gemessen ist). "K": der Fahrzeitanteil von MOVE_TIME_S läuft mit KNOWN_SPEED_FACTOR schneller."""
        if kind == "K":
            factor = max(1.0, config.KNOWN_SPEED_FACTOR)
            return config.MOVE_TIME_S - (config.MOVE_TIME_S - config.MOVE_MEASURE_S) * (1.0 - 1.0 / factor)
        return {"N": config.MOVE_TIME_S, "F": config.MOVE_TIME_S, "B": config.MOVE_BACK_TIME_S, "T": config.TURN_TIME_S}[kind]

    def expected(self, kind: str) -> float:
        k0 = config.TIME_PRIOR_N
        return (self.n[kind] * self.mean[kind] + k0 * self.prior(kind)) / (self.n[kind] + k0)

    def sigma(self, kind: str) -> float:
        """Streuung einer einzelnen Aktion dieser Art (geschrumpft zur Startstreuung)."""
        k0, n = config.TIME_PRIOR_N, self.n[kind]
        own = self._m2[kind] / (n - 1) if n >= 2 else 0.0
        prior = (config.TIME_PRIOR_SIGMA_FRAC * self.prior(kind)) ** 2
        weight = max(0, n - 1)
        return ((weight * own + k0 * prior) / (weight + k0)) ** 0.5

    def means(self) -> dict[str, float]:
        """Erwartung je Art (für estimate_time)."""
        return {kind: self.expected(kind) for kind in self.KINDS}

    def measured(self) -> dict[str, float | None]:
        """Rohes Mittel je Art (None = noch nie gemessen), für die Anzeige."""
        return {kind: (self.mean[kind] if self.n[kind] else None) for kind in self.KINDS}

    def loss_per_move(self) -> float:
        """Verlustzeit je erfolgreicher Fahrt (verfehlte Aktionen gelten als Zuschlag auf die folgenden Fahrten)."""
        moves = sum(self.n[kind] for kind in self.MOVES)
        return self.loss_s / moves if moves else 0.0

    # --- Schätzung ----------------------------------------------------------

    def estimate(self, kinds: list[str]) -> tuple[float, float, float]:
        """(Zeit in s, Streuung in s, davon Verlustzuschlag in s) für eine Liste von Aktionsarten (`action_kinds`).
        Streuung: zufällige Anteile addieren sich quadratisch, dazu der systematische Fehler des Mittels je Art (alle Aktionen einer Art liegen
        gemeinsam daneben): (Anzahl · Streuung / √(n + k0))²."""
        k0 = config.TIME_PRIOR_N
        count = {kind: kinds.count(kind) for kind in self.KINDS}
        total = sum(count[kind] * self.expected(kind) for kind in self.KINDS) + kinds.count("W") * config.BLUE_WAIT_S
        surcharge = self.loss_per_move() * sum(count[kind] for kind in self.MOVES)
        variance = 0.0
        for kind in self.KINDS:
            sigma = self.sigma(kind)
            variance += count[kind] * sigma ** 2 + (count[kind] * sigma) ** 2 / (self.n[kind] + k0)
        return total + surcharge, variance ** 0.5, surcharge
