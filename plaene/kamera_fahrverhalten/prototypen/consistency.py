"""Konsistenzprüfer: stimmen Befehl, Encoder, Gyro, Kamera und Ultraschall überein? Prototyp ohne Hardware (reine Logik, Zeit kommt von außen).

Idee: Jeder Sensor sagt nur „bewegt sich“, „steht“ oder „weiß nicht“ (Beleg), mit seinem eigenen Maß für Sicherheit. Der Prüfer legt die Belege neben
den Befehl (was der Roboter tun sollte) und die Encoder (was die Ketten tun) und meldet einen Zustand, sobald ein Widerspruch `confirm_s` lang anhält:

  ok                  Befehl, Encoder und die verlässlichen Sensoren passen zusammen
  festgefahren        Ketten laufen (Fahrt), aber Kamera UND (Gyro/Ultraschall, soweit vorhanden) sehen keine Bewegung: Ketten rutschen
  dreht_nicht         Drehbefehl, Encoder zählen eine Drehung, Gyro und Kamera sehen keine
  dreht_komisch       Fahrt geradeaus (oder Stand), aber Gyro/Kamera sehen eine Drehung über `yaw_max_dps` (verhakt, schleift schräg)
  schwenkt            Drehbefehl, Gyro sieht die Drehung, aber die Kamera sieht zusätzlich eine Verschiebung (Ecke als Drehpunkt statt Roboterachse)
  geschoben           Befehl Stand, Encoder stehen, aber Gyro/Kamera sehen Bewegung (von Hand gehoben/geschoben, rollt)
  unbekannt           zu wenig verlässliche Belege (Kamera blind, kein Gyro): der Prüfer behauptet nichts

Alle Schwellen stehen in `Params`; sie sind **Startwerte aus Überlegung und Simulation** und müssen mit echten Aufzeichnungen bestimmt werden
(Anleitung in plaene/kamera_fahrverhalten/05_anleitung_kamerasession.md).
"""
from dataclasses import dataclass, field


@dataclass
class Params:
    cam_yaw_px_per_deg: float = 5.48    # 320 px Breite, 54° Bildwinkel
    cam_energy_min: float = 1.0         # kleinste Struktur (Gradientenenergie), ab der die Kamera zählt (synthetisch bestimmt)
    cam_peak_min: float = 0.06          # kleinste Schärfe der Phasenkorrelation
    cam_move_abs_cmps: float = 3.0      # Fahrgeschwindigkeit aus Ausdehnung · Wandabstand (cm/s), ab der „Fahrt“ gilt
    cam_move_ratio: float = 0.5         # oder dieser Anteil der Encoder-Geschwindigkeit (bei laufenden Ketten)
    cam_default_front_cm: float = 40.0  # angenommener Wandabstand, wenn der Ultraschall vorne nichts misst
    cam_move_shift_pxps: float = 6.0    # Verschiebung je Sekunde (px/s), ab der „Bewegung“ gilt (Drehung 42°/s = 230 px/s)
    cam_still_zoom_rate: float = 0.05
    cam_still_shift_pxps: float = 2.0
    gyro_still_dps: float = 3.0
    gyro_move_dps: float = 8.0
    yaw_max_dps: float = 12.0           # Drehrate bei Fahrt geradeaus, ab der es „komisch“ ist (die Lenkung dreht selten über 5°/s)
    enc_move_cmps: float = 4.0          # Encoder-Geschwindigkeit, ab der „Ketten laufen“ gilt
    enc_turn_dps: float = 15.0
    us_still_cmps: float = 1.5          # Abstandsänderung vorne, darunter „steht“
    swing_shift_pxps: float = 60.0      # zusätzliche Verschiebung (Kamera, nach Abzug der Drehparallaxe) beim Drehen
    confirm_s: float = 0.4              # so lange muss der Widerspruch anhalten
    clear_s: float = 0.3                # so lange muss alles wieder passen, bis die Meldung endet


@dataclass
class Sample:
    """Ein Messzyklus (ca. alle 0,1–0.2 s). Alles Optionale ist None, wenn der Sensor fehlt oder nichts liefert."""
    t: float
    cmd: str                            # "forward", "backward", "turn", "idle"
    enc_cmps: float                     # Encoder-Fahrgeschwindigkeit (vorwärts +)
    enc_dps: float                      # Encoder-Drehrate (rechts +)
    gyro_dps: float | None = None
    cam: dict | None = None             # {"dx": px/s, "dy": px/s, "zoom": 1/s, "peak": .., "energy": ..} (Raten je Sekunde, nicht je Bild)
    us_front_cmps: float | None = None  # Änderung des Abstands vorne (negativ = nähert sich)
    front_cm: float | None = None       # Abstand vorne (für die Umrechnung der Ausdehnung in cm/s)


@dataclass
class Verdict:
    state: str = "ok"
    since: float = 0.0
    evidence: dict = field(default_factory=dict)


def cam_valid(cam: dict | None, p: Params) -> bool:
    return cam is not None and cam.get("energy", 0) >= p.cam_energy_min and cam.get("peak", 0) >= p.cam_peak_min


def cam_evidence(cam: dict | None, p: Params, enc_cmps: float = 0.0, front_cm: float | None = None) -> dict:
    """Was sieht die Kamera? translation / rotation in {"move", "still", None}, rot_dps aus der Verschiebung.
    „still“ gilt absolut (kaum Ausdehnung: Wandabstand egal), „move“ rechnet die Ausdehnung mit dem Wandabstand in cm/s um."""
    if not cam_valid(cam, p):
        return {"translation": None, "rotation": None, "rot_dps": None}
    rot = -cam["dx"] / p.cam_yaw_px_per_deg            # Inhalt wandert nach rechts = Roboter dreht nach links
    zoom = abs(cam["zoom"])
    shift = abs(cam["dx"])
    v_cam = zoom * (front_cm if front_cm is not None else p.cam_default_front_cm)
    translation = ("move" if v_cam >= max(p.cam_move_abs_cmps, p.cam_move_ratio * abs(enc_cmps))
                   else "still" if zoom <= p.cam_still_zoom_rate else None)
    rotation = "move" if shift >= p.cam_move_shift_pxps else "still" if shift <= p.cam_still_shift_pxps else None
    return {"translation": translation, "rotation": rotation, "rot_dps": rot}


class MotionJudge:
    def __init__(self, params: Params | None = None):
        self.p = params or Params()
        self.verdict = Verdict()
        self._cand: str | None = None
        self._cand_since = 0.0
        self._ok_since = 0.0

    def update(self, s: Sample) -> Verdict:
        state, ev = self._classify(s)
        p = self.p
        if state == self.verdict.state:
            self._cand = None
            self._ok_since = s.t
            self.verdict.evidence = ev
            return self.verdict
        if self.verdict.state == "ok":                  # in einen Fehlerzustand: confirm_s lang bestätigen
            if state != self._cand:
                self._cand, self._cand_since = state, s.t
            if s.t - self._cand_since >= p.confirm_s:
                self.verdict = Verdict(state, self._cand_since, ev)
                self._cand = None
        else:                                          # aus dem Fehlerzustand: clear_s lang alles in Ordnung
            if state == "ok":
                if s.t - self._ok_since >= p.clear_s:
                    self.verdict = Verdict("ok", s.t, ev)
            else:
                self._ok_since = s.t
                if state != self.verdict.state and state != "unbekannt":
                    self.verdict = Verdict(state, s.t, ev)
        return self.verdict

    def _classify(self, s: Sample) -> tuple[str, dict]:
        p = self.p
        cam = cam_evidence(s.cam, p, s.enc_cmps, s.front_cm)
        gyro_ok = s.gyro_dps is not None
        ev = {"cam": cam, "gyro": s.gyro_dps, "enc_cmps": s.enc_cmps, "enc_dps": s.enc_dps, "us": s.us_front_cmps}
        driving = s.cmd in ("forward", "backward")
        if driving and abs(s.enc_cmps) >= p.enc_move_cmps:
            # Nur Belege für Verschiebung zählen: Kamera (Ausdehnung) und Ultraschall vorne (Abstandsänderung). Das Gyro misst Drehung und
            # sagt bei Geradeausfahrt ohnehin „null“, es ist hier kein Beleg. Ultraschall allein (ohne Kamera) macht schon `_front_slips` im
            # Fahrcode; der Mehrwert der Kamera: sie sieht auch Stillstand, wenn keine Wand in Reichweite ist, und bestätigt unabhängig.
            us_still = None if s.us_front_cmps is None else abs(s.us_front_cmps) <= p.us_still_cmps
            if cam["translation"] == "still" and us_still is not False:
                return "festgefahren", ev
            if cam["translation"] == "still" and us_still is False:
                ev["widerspruch"] = "Kamera steht, Ultraschall bewegt sich"      # Kamera zeigt vielleicht eine Fläche ohne Struktur
            yaw = s.gyro_dps if gyro_ok else cam["rot_dps"]
            if yaw is not None and abs(yaw) >= p.yaw_max_dps:
                return "dreht_komisch", ev
            if cam["translation"] is None and not gyro_ok and not (cam_valid(s.cam, p)):
                return "unbekannt", ev
            return "ok", ev
        if s.cmd == "turn" and abs(s.enc_dps) >= p.enc_turn_dps:
            rot_votes = []
            if gyro_ok:
                rot_votes.append(abs(s.gyro_dps) >= p.gyro_move_dps)
            if cam["rotation"] is not None:
                rot_votes.append(cam["rotation"] == "move")
            if not rot_votes:
                return "unbekannt", ev
            if not any(rot_votes):
                return "dreht_nicht", ev
            if cam["translation"] == "move" and gyro_ok and abs(s.gyro_dps) >= p.gyro_move_dps and s.cam is not None \
                    and abs(s.cam.get("dy", 0)) >= p.swing_shift_pxps:
                return "schwenkt", ev
            return "ok", ev
        if s.cmd == "idle" and abs(s.enc_cmps) < p.enc_move_cmps and abs(s.enc_dps) < p.enc_turn_dps:
            moving = []
            if gyro_ok:
                moving.append(abs(s.gyro_dps) >= p.gyro_move_dps)
            if cam["rotation"] is not None:
                moving.append(cam["rotation"] == "move")
            if cam["translation"] is not None:
                moving.append(cam["translation"] == "move")
            if moving and all(moving) and len(moving) >= 2:
                return "geschoben", ev
        return "ok", ev
