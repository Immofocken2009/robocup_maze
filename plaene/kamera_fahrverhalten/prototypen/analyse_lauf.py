"""Eigenbewegung aus den Kamerabildern einer Aufzeichnung berechnen und mit Encodern, Gyro und Ultraschall vergleichen.

  python3 plaene/kamera_fahrverhalten/prototypen/analyse_lauf.py [Lauf.jsonl.gz] [--csv datei.csv] [--max-dt 0.5] [--judge]

Voraussetzung: der Lauf wurde mit Kamerabildern in **kleiner Größe und mindestens 10 Bildern je Sekunde** aufgezeichnet (`CAM_RECORD_MODE = "normal"`,
`CAM_REC_FPS = 15`, siehe Anleitung 05); der Debug-Modus (1 Bild je Sekunde, 2592x1944) ist für Bewegung zu langsam.

Ausgabe (nur Text, nie einzelne Bilder ansehen):
  1. Tabelle je Bildpaar (CSV, wenn --csv): t, dt, dx/dy (Pixel je Sekunde, auf 320 px Breite umgerechnet), Ausdehnung je Sekunde, Schärfe, Struktur,
     Encoder-Geschwindigkeit und -Drehrate, Gyro-Drehrate, Änderung des Abstands vorne, Abschnitt (fahren/drehen/stehen)
  2. Zusammenfassung je Abschnitt: wie oft ist die Kamera verlässlich, Mittelwerte, und die **Eichung der Kamera als Drehsensor**:
     Steigung Verschiebung gegen Gyro-Drehrate (erwartet −5,48 px je Grad plus Parallaxe) und Korrelation
  3. mit --judge: den Konsistenzprüfer (consistency.py) über den Lauf laufen lassen und die gemeldeten Zustände gegen die Ereignisse des Fahrcodes
     (Rutscht, Schleift, Kein Fortschritt, Rückzug, blockiert) halten: Treffer, verpasste Ereignisse, Meldungen ohne Ereignis
"""
import argparse
import bisect
import csv
import os
import sys
from pathlib import Path

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "..")))

import config  # noqa: E402
import consistency  # noqa: E402
import egomotion  # noqa: E402
from tools.cam_review import Run  # noqa: E402

ANALYSIS_SIZE = (160, 120)      # Bildgröße der Auswertung; Verschiebungen werden auf 320 px Breite zurückgerechnet
SCALE_TO_320 = 320 / ANALYSIS_SIZE[0]


class Series:
    """Zeitreihe aus io-Einträgen, linear interpoliert."""

    def __init__(self, points: list[tuple[float, float]]):
        points = sorted(points)
        self.t = [p[0] for p in points]
        self.v = [p[1] for p in points]

    def at(self, t: float) -> float | None:
        if not self.t or t < self.t[0] or t > self.t[-1]:
            return None
        i = bisect.bisect_left(self.t, t)
        if self.t[i] == t or i == 0:
            return self.v[i]
        t0, t1, v0, v1 = self.t[i - 1], self.t[i], self.v[i - 1], self.v[i]
        return v0 + (v1 - v0) * (t - t0) / (t1 - t0) if t1 > t0 else v1


def sensor_series(records: list[dict]) -> dict[str, Series]:
    cm, turn, gyro, us = [], [], [], []
    for r in records:
        if r.get("k") != "io":
            continue
        src, t, res = r.get("src"), r["t"], r.get("r")
        if src == "motors.positions" and res:
            l, rr = res
            cm.append((t, (l + rr) / 2 / config.MOTOR_DEG_PER_CM))
            turn.append((t, (l - rr) / 2 / config.MOTOR_DEG_PER_90 * 90))       # Grad, rechts +
        elif src == "gyro.poll" and res is not None and not isinstance(res, str):
            gyro.append((t, float(res)))
        elif src == "us.measure" and res is not None and r.get("a") and r["a"][0] == "front":
            us.append((t, float(res)))
    return {"cm": Series(cm), "turn": Series(turn), "gyro": Series(gyro), "us": Series(us)}


def gray_small(run: Run, frame: dict) -> np.ndarray:
    from PIL import Image
    img = run.image(frame).convert("L").resize(ANALYSIS_SIZE, Image.BOX)
    return np.asarray(img, dtype=np.float32)


def build_rows(run: Run, max_dt: float = 0.5) -> list[dict]:
    s = sensor_series(run.records)
    rows = []
    prev = None
    prev_frame = None
    for f in run.frames:
        img = gray_small(run, f)
        if prev is not None and 0 < f["ct"] - prev_frame["ct"] <= max_dt:
            dt = f["ct"] - prev_frame["ct"]
            m = egomotion.motion(prev, img)
            t0, t1 = prev_frame["ct"], f["ct"]
            row = {"t": round(t1, 3), "dt": round(dt, 3), "dx": m["dx"] * SCALE_TO_320 / dt, "dy": m["dy"] * SCALE_TO_320 / dt,
                   "zoom": m["zoom"] / dt, "peak": m["peak"], "energy": m["energy"], "n": m["n"]}
            for key, name in (("cm", "enc_cmps"), ("turn", "enc_dps"), ("gyro", "gyro_dps"), ("us", "us_front_cmps")):
                a, b = s[key].at(t0), s[key].at(t1)
                row[name] = None if a is None or b is None else (b - a) / dt
            row["front_cm"] = s["us"].at(t1)
            rows.append(row)
        prev, prev_frame = img, f
    return rows


def segment(row: dict) -> str:
    v, w = row.get("enc_cmps"), row.get("enc_dps")
    if v is None or w is None:
        return "?"
    if abs(w) > 15:
        return "drehen"
    if abs(v) > 4:
        return "fahren"
    return "stehen"


def summary(rows: list[dict], p: consistency.Params) -> str:
    if not rows:
        return "Keine Bildpaare (zu wenige Bilder oder Abstand über --max-dt): Lauf mit 15 Bildern je Sekunde in kleiner Größe aufzeichnen."
    out = [f"{len(rows)} Bildpaare, {rows[0]['t']:.1f} … {rows[-1]['t']:.1f} s"]
    for name in ("fahren", "drehen", "stehen", "?"):
        sel = [r for r in rows if segment(r) == name]
        if not sel:
            continue
        valid = [r for r in sel if r["energy"] >= p.cam_energy_min and r["peak"] >= p.cam_peak_min]
        med = lambda key, rs=valid: float(np.median([abs(r[key]) for r in rs])) if rs else float("nan")
        out.append(f"  {name:7s} Paare {len(sel):4d}  verlässlich {len(valid) / len(sel):5.0%}  Struktur (Median) "
                   f"{float(np.median([r['energy'] for r in sel])):6.2f}  |Verschiebung| {med('dx'):6.1f} px/s  |Ausdehnung| {med('zoom'):5.2f} /s")
    pairs = [(r["gyro_dps"], r["dx"]) for r in rows if r.get("gyro_dps") is not None and segment(r) == "drehen"
             and r["energy"] >= p.cam_energy_min and r["peak"] >= p.cam_peak_min]
    if len(pairs) >= 8:
        g, d = np.array(pairs).T
        slope = float(np.dot(g, d) / np.dot(g, g))
        corr = float(np.corrcoef(g, d)[0, 1])
        out.append(f"  Eichung Drehsensor (nur beim Drehen): Verschiebung = {slope:.2f} px je Grad (erwartet {-p.cam_yaw_px_per_deg:.2f}), "
                   f"Korrelation {corr:+.2f}, Paare {len(pairs)}")
    zs = [(r["enc_cmps"], r["zoom"]) for r in rows if segment(r) == "fahren" and r["energy"] >= p.cam_energy_min and r["peak"] >= p.cam_peak_min]
    if len(zs) >= 8:
        v, z = np.array(zs).T
        out.append(f"  Ausdehnung gegen Encoder-Geschwindigkeit (beim Fahren): Korrelation {float(np.corrcoef(v, z)[0, 1]):+.2f}, "
                   f"Anteil mit Ausdehnung unter der Schwelle {p.cam_still_zoom_rate}: {float(np.mean(np.abs(z) < p.cam_still_zoom_rate)):.0%}")
    return "\n".join(out)


def judge_run(rows: list[dict], events: list[tuple[float, str]], p: consistency.Params) -> str:
    judge = consistency.MotionJudge(p)
    episodes: list[tuple[float, float, str]] = []
    cur = None
    for r in rows:
        w, v = r.get("enc_dps"), r.get("enc_cmps")
        if w is None or v is None:
            continue
        cmd = "turn" if abs(w) > 15 else "forward" if v > 4 else "backward" if v < -4 else "idle"
        cam = {"dx": r["dx"], "dy": r["dy"], "zoom": r["zoom"], "peak": r["peak"], "energy": r["energy"]}
        verdict = judge.update(consistency.Sample(t=r["t"], cmd=cmd, enc_cmps=v, enc_dps=w, gyro_dps=r.get("gyro_dps"), cam=cam,
                                                  us_front_cmps=r.get("us_front_cmps"), front_cm=r.get("front_cm")))
        if verdict.state not in ("ok", "unbekannt"):
            if cur is None or cur[2] != verdict.state:
                if cur is not None:
                    episodes.append(cur)
                cur = (verdict.since, r["t"], verdict.state)
            else:
                cur = (cur[0], r["t"], cur[2])
        elif cur is not None:
            episodes.append(cur)
            cur = None
    if cur is not None:
        episodes.append(cur)
    out = [f"Prüfer: {len(episodes)} Meldungen, {len(events)} Ereignisse des Fahrcodes"]
    for a, b, state in episodes:
        near = [what for t, what in events if a - 1.0 <= t <= b + 1.0]
        out.append(f"  {a:7.1f}–{b:7.1f} s {state:14s} {'Ereignis: ' + ', '.join(near) if near else 'KEIN Ereignis (Fehlalarm?)'}")
    missed = [(t, what) for t, what in events if not any(a - 1.0 <= t <= b + 1.0 for a, b, _ in episodes)]
    for t, what in missed:
        out.append(f"  {t:7.1f} s {what}: von der Kamera NICHT gemeldet")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", nargs="?")
    ap.add_argument("--csv")
    ap.add_argument("--max-dt", type=float, default=0.5)
    ap.add_argument("--judge", action="store_true")
    a = ap.parse_args(argv)
    from hardware.run_log import list_runs
    path = Path(a.run) if a.run else (list_runs() or [None])[0]
    if path is None or not path.exists():
        raise SystemExit("Keine Aufzeichnung gefunden")
    run = Run(path)
    rows = build_rows(run, a.max_dt)
    p = consistency.Params()
    print(summary(rows, p))
    if a.judge:
        print(judge_run(rows, run.events, p))
    if a.csv and rows:
        with open(a.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]) + ["segment"])
            w.writeheader()
            for r in rows:
                w.writerow({**r, "segment": segment(r)})
        print("CSV:", a.csv)


if __name__ == "__main__":
    sys.exit(main())
