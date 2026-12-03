"""Konsistenzprüfer `MotionJudge`: stimmen Befehl, Encoder, Gyro, Kamera und Ultraschall überein? Reine Logik, keine Hardware.

Jeder Sensor sagt nur „bewegt sich“, „steht“ oder „weiß nicht“ (Beleg). Der Prüfer legt die Belege neben den Befehl (was der Roboter tun
sollte) und die Encoder (was die Ketten tun) und meldet einen Zustand, sobald ein Widerspruch `confirm_s` lang anhält:

  ok                  Befehl, Encoder und die verlässlichen Sensoren passen zusammen
  festgefahren        Ketten laufen (Fahrt), aber die Kamera (und der Ultraschall vorne, falls er etwas misst) sehen keine Bewegung
  dreht_nicht         Drehbefehl, Encoder zählen eine Drehung, Gyro und Kamera sehen keine
  dreht_komisch       Fahrt geradeaus, aber Gyro (sonst Kamera) sieht eine Drehung über `yaw_max_dps`
  schwenkt            Drehbefehl, Gyro sieht die Drehung, die Kamera sieht zusätzlich eine Verschiebung (Ecke als Drehpunkt)
  geschoben           Befehl Stand, Encoder stehen, aber Gyro und Kamera sehen Bewegung (von Hand gehoben/geschoben)
  unbekannt           zu wenig verlässliche Belege: der Prüfer behauptet nichts

Ausfallsicherheit (Grundsatz aus docs/projekt/qualitaet.md):
* Jedes Feld darf None sein (= „weiß nicht“); fehlt ein Beleg, gibt es dafür keinen Alarm. Nicht endliche Zahlen (NaN, inf) und Nicht-Zahlen
  zählen wie None. Fehlt der Encoder, ist der Zustand „unbekannt“.
* `update()` wirft nie eine Ausnahme: bei unbrauchbarem Sample (Zeit fehlt, falscher Typ) bleibt das Urteil unverändert; ein innerer Fehler
  hält ebenfalls das letzte Urteil.
* Deterministisch: keine Uhr, kein Zufall; die Zeit `t` kommt im Sample. Dieselbe Folge von Samples liefert immer dieselbe Folge von Urteilen
  (nötig, damit sich Aufzeichnungen 1:1 nachrechnen lassen).

Alle Schwellen stehen in `Params`; es sind Startwerte aus Überlegung und Simulation, die mit echten Aufzeichnungen bestimmt werden müssen
(plaene/kamera_fahrverhalten/05_anleitung_kamerasession.md).
"""
import math
from dataclasses import dataclass, field

STATES = ("ok", "festgefahren", "dreht_nicht", "dreht_komisch", "schwenkt", "geschoben", "unbekannt")


@dataclass
class Params:
    cam_yaw_px_per_deg: float = 5.48    # 320 px Breite, 54° Bildwinkel
    cam_energy_min: float = 1.0         # kleinste Struktur (Gradientenenergie), ab der die Kamera zählt
    cam_peak_min: float = 0.06          # kleinste Schärfe der Phasenkorrelation
    cam_move_abs_cmps: float = 3.0      # Fahrgeschwindigkeit aus Ausdehnung · Wandabstand (cm/s), ab der „Fahrt“ gilt
    cam_move_ratio: float = 0.5         # oder dieser Anteil der Encoder-Geschwindigkeit (bei laufenden Ketten)
    cam_default_front_cm: float = 40.0  # angenommener Wandabstand, wenn der Ultraschall vorne nichts misst
    cam_move_shift_pxps: float = 6.0    # Verschiebung je Sekunde (px/s), ab der „Bewegung“ gilt (Drehung 42°/s = 230 px/s)
    cam_still_zoom_rate: float = 0.05   # Ausdehnung je Sekunde, bis zu der „steht“ gilt
    cam_still_shift_pxps: float = 2.0   # Verschiebung (px/s), bis zu der „steht“ gilt
    gyro_still_dps: float = 3.0
    gyro_move_dps: float = 8.0
    yaw_max_dps: float = 12.0           # Drehrate bei Fahrt geradeaus, ab der es „komisch“ ist (die Lenkung dreht selten über 5°/s)
    enc_move_cmps: float = 4.0          # Encoder-Geschwindigkeit, ab der „Ketten laufen“ gilt
    enc_turn_dps: float = 15.0          # Encoder-Drehrate, ab der „Ketten drehen“ gilt
    us_still_cmps: float = 1.5          # Abstandsänderung vorne, darunter „steht“
    swing_shift_pxps: float = 60.0      # zusätzliche Verschiebung (Kamera, nach Abzug der Drehparallaxe) beim Drehen
    confirm_s: float = 0.4              # so lange muss der Widerspruch anhalten
    clear_s: float = 0.3                # so lange muss alles wieder passen, bis die Meldung endet


@dataclass
class Sample:
    """Ein Messzyklus (ca. alle 0,1–0,2 s). Alles, was fehlt oder nichts liefert, ist None.

    t              Zeit in Sekunden (monoton, kommt von außen); ohne t wird das Sample ignoriert
    cmd            "forward", "backward", "turn", "idle" (anderes = wie "idle")
    enc_cmps       Encoder-Fahrgeschwindigkeit (vorwärts +); None = unbekannt -> Zustand "unbekannt"
    enc_dps        Encoder-Drehrate (rechts +)
    gyro_dps       Drehrate des Gyros (°/s)
    cam            {"dx": px/s, "dy": px/s, "zoom": 1/s, "peak": .., "energy": ..} (Raten je Sekunde); fehlende Schlüssel = Kamera blind
    us_front_cmps  Änderung des Abstands vorne (negativ = nähert sich)
    front_cm       Abstand vorne (für die Umrechnung der Ausdehnung in cm/s)
    """
    t: float | None = None
    cmd: str = "idle"
    enc_cmps: float | None = None
    enc_dps: float | None = None
    gyro_dps: float | None = None
    cam: dict | None = None
    us_front_cmps: float | None = None
    front_cm: float | None = None


@dataclass
class Verdict:
    state: str = "ok"
    since: float = 0.0
    evidence: dict = field(default_factory=dict)


def _num(x) -> float | None:
    """Zahl oder None: bool, Text, NaN und inf zählen als „weiß nicht“."""
    if isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if math.isfinite(v) else None


def clean_cam(cam) -> dict | None:
    """Kameradaten bereinigen: nur endliche Zahlen; None, wenn gar nichts Brauchbares da ist."""
    if not isinstance(cam, dict):
        return None
    return {k: _num(cam.get(k)) for k in ("dx", "dy", "zoom", "peak", "energy")}


def cam_valid(cam: dict | None, p: Params) -> bool:
    """Kamera verlässlich: genug Struktur, scharfe Korrelation und Verschiebung/Ausdehnung vorhanden."""
    c = clean_cam(cam)
    if c is None or c["dx"] is None or c["zoom"] is None:
        return False
    return (c["energy"] or 0.0) >= p.cam_energy_min and (c["peak"] or 0.0) >= p.cam_peak_min


def cam_evidence(cam: dict | None, p: Params, enc_cmps: float | None = 0.0, front_cm: float | None = None) -> dict:
    """Was sieht die Kamera? translation / rotation in {"move", "still", None}, rot_dps aus der Verschiebung.
    „still“ gilt absolut (kaum Ausdehnung: Wandabstand egal), „move“ rechnet die Ausdehnung mit dem Wandabstand in cm/s um."""
    if not cam_valid(cam, p):
        return {"translation": None, "rotation": None, "rot_dps": None}
    c = clean_cam(cam)
    enc = _num(enc_cmps) or 0.0
    front = _num(front_cm)
    rot = -c["dx"] / p.cam_yaw_px_per_deg              # Inhalt wandert nach rechts = Roboter dreht nach links
    zoom = abs(c["zoom"])
    shift = abs(c["dx"])
    v_cam = zoom * (front if front is not None else p.cam_default_front_cm)
    translation = ("move" if v_cam >= max(p.cam_move_abs_cmps, p.cam_move_ratio * abs(enc))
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

    def reset(self) -> None:
        """Zurück in den Anfangszustand (neuer Lauf)."""
        self.verdict = Verdict()
        self._cand = None
        self._cand_since = 0.0
        self._ok_since = 0.0

    def update(self, s: Sample) -> Verdict:
        """Ein Sample einarbeiten, das Urteil zurückgeben. Wirft nie eine Ausnahme."""
        try:
            t = _num(getattr(s, "t", None))
            if t is None:
                return self.verdict
            state, ev = self._classify(s)
            return self._step(t, state, ev)
        except Exception:                       # noqa: BLE001 – Ausfallsicherheit: der Prüfer darf den Fahrcode nie stören
            return self.verdict

    def _step(self, t: float, state: str, ev: dict) -> Verdict:
        p = self.p
        if state == self.verdict.state:
            self._cand = None
            self._ok_since = t
            self.verdict.evidence = ev
            return self.verdict
        if self.verdict.state == "ok":                  # in einen anderen Zustand: confirm_s lang bestätigen
            if state != self._cand:
                self._cand, self._cand_since = state, t
            if t - self._cand_since >= p.confirm_s:
                self.verdict = Verdict(state, self._cand_since, ev)
                self._cand = None
        else:                                          # aus dem Fehlerzustand: clear_s lang alles in Ordnung
            if state == "ok":
                if t - self._ok_since >= p.clear_s:
                    self.verdict = Verdict("ok", t, ev)
            else:
                self._ok_since = t
                if state != self.verdict.state and state != "unbekannt":
                    self.verdict = Verdict(state, t, ev)
        return self.verdict

    def _classify(self, s: Sample) -> tuple[str, dict]:
        p = self.p
        enc_cmps, enc_dps = _num(s.enc_cmps), _num(s.enc_dps)
        gyro = _num(s.gyro_dps)
        us = _num(s.us_front_cmps)
        cam_raw = clean_cam(s.cam)
        cam = cam_evidence(cam_raw, p, enc_cmps, _num(s.front_cm))
        ev = {"cam": cam, "gyro": gyro, "enc_cmps": enc_cmps, "enc_dps": enc_dps, "us": us}
        if enc_cmps is None or enc_dps is None:        # ohne Encoder fehlt der Vergleichswert: nichts behaupten
            return "unbekannt", ev
        gyro_ok = gyro is not None
        cmd = s.cmd if isinstance(s.cmd, str) else "idle"
        driving = cmd in ("forward", "backward")
        if driving and abs(enc_cmps) >= p.enc_move_cmps:
            # Nur Belege für Verschiebung zählen: Kamera (Ausdehnung) und Ultraschall vorne (Abstandsänderung). Das Gyro misst Drehung und
            # sagt bei Geradeausfahrt ohnehin „null“, es ist hier kein Beleg. Ultraschall allein (ohne Kamera) erkennt schon der Fahrcode
            # (`_front_slips`); der Mehrwert der Kamera: sie sieht auch Stillstand, wenn keine Wand in Reichweite ist, und bestätigt unabhängig.
            us_still = None if us is None else abs(us) <= p.us_still_cmps
            if cam["translation"] == "still" and us_still is not False:
                return "festgefahren", ev
            if cam["translation"] == "still" and us_still is False:
                ev["widerspruch"] = "Kamera steht, Ultraschall bewegt sich"      # Kamera zeigt vielleicht eine Fläche ohne Struktur
            yaw = gyro if gyro_ok else cam["rot_dps"]
            if yaw is not None and abs(yaw) >= p.yaw_max_dps:
                return "dreht_komisch", ev
            if cam["translation"] is None and not gyro_ok and not cam_valid(cam_raw, p):
                return "unbekannt", ev
            return "ok", ev
        if cmd == "turn" and abs(enc_dps) >= p.enc_turn_dps:
            rot_votes = []
            if gyro_ok:
                rot_votes.append(abs(gyro) >= p.gyro_move_dps)
            if cam["rotation"] is not None:
                rot_votes.append(cam["rotation"] == "move")
            if not rot_votes:
                return "unbekannt", ev
            if not any(rot_votes):
                return "dreht_nicht", ev
            dy = cam_raw["dy"] if cam_raw is not None else None
            if cam["translation"] == "move" and gyro_ok and abs(gyro) >= p.gyro_move_dps and dy is not None \
                    and abs(dy) >= p.swing_shift_pxps:
                return "schwenkt", ev
            return "ok", ev
        if cmd == "idle" and abs(enc_cmps) < p.enc_move_cmps and abs(enc_dps) < p.enc_turn_dps:
            moving = []
            if gyro_ok:
                moving.append(abs(gyro) >= p.gyro_move_dps)
            if cam["rotation"] is not None:
                moving.append(cam["rotation"] == "move")
            if cam["translation"] is not None:
                moving.append(cam["translation"] == "move")
            if moving and all(moving) and len(moving) >= 2:
                return "geschoben", ev
        return "ok", ev
