"""Zustand fürs Anzeigen: state_msg baut die Nachricht an die Webseite, publish schickt sie gedrosselt (Mixin für RobotProgram)."""
import json
import logging
import time

import config
from hardware.ultrasonic import NAMES
from program.competition import STATUS_TEXT

log = logging.getLogger("robot")


class StateMixin:
    def publish(self, force: bool = False):
        """Zustand an die Webseite, gedrosselt. Arbeits-Thread."""
        now = time.monotonic()
        if not force and now - self._publish_t < config.ROBOT_PUBLISH_S:
            return
        self._publish_t = now
        with self.rec.paused():             # Akku, Motorleistung, Uhr: nur Anzeige
            msg = self.state_msg()
        self.rec.state(msg)
        data = json.dumps(msg)
        self.loop.call_soon_threadsafe(self._send, data)

    def state_msg(self) -> dict:
        r, e = self.robot, self.explorer
        msg = {
            "type": "robot",
            "status": self.status,
            "status_text": STATUS_TEXT[self.status],
            "error": self.error,
            "red_mode": self.red_mode,
            "time": r.time() if r and r.started_at is not None else None,
            "time_limit": config.TIME_LIMIT_S,
            "wall_threshold": config.WALL_THRESHOLD_CM,
            "warnings": [],
            "pose": {"x": 0, "y": 0, "dir": 0},
            "map": {"tiles": [], "walls": [], "frontier": [], "planned": [], "checkpoint": None, "obstacles": []},
            "events": [],
            "mode": "bereit",
        }
        fan = self.fan
        msg["system"] = {"cpu_temp": fan.temp, "fan_rpm": fan.rpm, "fan_level": fan.level,
                         "fan_levels": len(config.FAN_STEPS),
                         "fan_percent": round(fan.pwm / 2.55) if fan.pwm is not None else None,
                         "fan_control": "Python" if fan.python_controls else "Kernel",
                         "cpu_hot": fan.temp is not None and fan.temp >= config.CPU_HOT_C}
        if fan.warning:
            msg["warnings"].append(fan.warning)
        if self.button_warning:
            msg["warnings"].append(self.button_warning)
        if self.rec.problem():
            msg["warnings"].append(self.rec.problem())
        if self.camera:
            msg["warnings"] += self.camera.warnings()
        if msg["system"]["cpu_hot"]:
            msg["warnings"].append(f"CPU heiß ({fan.temp:.0f} °C)")
        if r:
            try:                # nur Anzeige, Lesefehler am BrickPi3 bricht den Lauf nicht ab, alte Werte bleiben
                if time.monotonic() - self._battery_t > config.BATTERY_READ_S:
                    self._battery_t = time.monotonic()
                    value = r.motors.battery()          # None = BrickPi3 antwortet nicht (meldet Motors selbst)
                    if value is not None:
                        self.battery = value
                power = list(r.motors.power())
                if None not in power:
                    self.motor_power = power
                self.brick_warning = None
            except Exception as exc:
                if self.brick_warning is None:
                    log.warning("BrickPi3 antwortet nicht (Akku/Motorleistung): %s: %s", type(exc).__name__, exc)
                self.brick_warning = f"BrickPi3 antwortet nicht ({type(exc).__name__}), Akku und Motorleistung veraltet"
            battery = self.battery
            low = battery is not None and battery < config.BATTERY_LOW_V
            msg.update(action=r.action, detail=r.detail, motion=r.motion,
                       detected={"walls": r.walls, "floor": r.floor.value if r.floor else None},
                       sensors={**r.sensors(), "battery": round(battery, 2) if battery is not None else None,
                                "motor_power": self.motor_power},
                       battery_low=low)
            for part, prefix in ((r.motors, ""), (r.us, ""), (r.color, "Farbsensor: ")):
                fault = getattr(part, "fault", "")     # Teil hängt, richtet sich selbst neu ein
                if fault:
                    msg["warnings"].append(prefix + fault)
            if r.color.warning:
                msg["warnings"].append(r.color.warning)
            if r.us.warning:
                msg["warnings"].append(r.us.warning)
            if r.us_blind():
                msg["warnings"].append(config.US_BLIND_WARN)
            elif r.us_warning():
                msg["warnings"].append(r.us_warning())
            if e and e.ignored:
                msg["warnings"].append("Ultraschall " + ", ".join(NAMES[s] for s in sorted(e.ignored))
                                       + " widerspricht der Karte (meldet offen an sicheren Wänden), wird ignoriert")
            if self.brick_warning:
                msg["warnings"].append(self.brick_warning)
            if self.gyro_warning:
                msg["warnings"].append(self.gyro_warning)
            elif r.gyro is not None:
                g = r.gyro.status()
                # "Nullpunkt wird gemessen" vor dem Lauf ist normal
                if not g["ok"] and (self.status == "running" or not g["text"].startswith("Nullpunkt")):
                    msg["warnings"].append("Gyro: " + g["text"])
            if low:
                msg["warnings"].append(f"Akku schwach ({battery:.1f} V)")
        if e:
            maze = e.maze
            frontier = maze.frontier()      # einmal rechnen, wird zweimal gebraucht
            msg.update(
                mode=e.mode,
                pose={"x": e.pos[0], "y": e.pos[1], "dir": int(e.heading)},
                map={
                    "tiles": [{"x": p[0], "y": p[1], "floor": kind.value, "visited": p in maze.visited}
                              for p, kind in maze.tiles.items()],
                    "walls": [{"x": p[0], "y": p[1], "dir": d.name, "wall": present}
                              for p, d, present in maze.walls()],
                    "frontier": [list(p) for p in frontier],
                    "planned": [list(p) for p in e.planned],
                    "checkpoint": list(e.last_checkpoint) if e.last_checkpoint else None,
                    # Mitte und Radius in Kacheln (die Seite braucht so keine cm-Maße)
                    "obstacles": [{"x": p[0] + o.dx / config.TILE_SIZE_CM, "y": p[1] + o.dy / config.TILE_SIZE_CM,
                                   "r": o.r / config.TILE_SIZE_CM} for p, o in maze.obstacles.items()],
                },
                events=list(e.events)[-30:],
                stats={"visited": len(maze.visited), "frontier": len(frontier)},
            )
        return msg
