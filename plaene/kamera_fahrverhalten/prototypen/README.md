# Prototypen (getestet, nicht Teil des Produktivcodes)

Alle Dateien laufen ohne Kamera und ohne Hardware; die Tests nutzen **synthetische Bilder** und eine künstliche Aufzeichnung. Sie belegen, dass die Rechnung stimmt, **nicht**, dass echte Bilder genug Struktur haben (Plan 01, §1.5).

```bash
python3 plaene/kamera_fahrverhalten/prototypen/test_prototypen.py     # 22 Tests, ca. 1 s
python3 plaene/kamera_fahrverhalten/prototypen/geometry.py            # Tabellen der Abbildungsrechnung
python3 plaene/kamera_fahrverhalten/prototypen/analyse_lauf.py [Lauf.jsonl.gz] --csv out.csv --judge
```

| Datei | Zweck |
|---|---|
| `geometry.py` | Lochkamera-Rechnung: Wandfuß-Zeile ↔ Abstand, Sichtbereiche je Einbauhöhe/Neigung, Auflösung, Gierwinkel in Pixeln (Tabellen in Plan 01) |
| `egomotion.py` | Eigenbewegung aus zwei Graubildern: Phasenkorrelation (grob) + Lucas-Kanade mit Verschiebung und Ausdehnung (fein), Strukturmaß und Schärfe (Plan 03, V1) |
| `consistency.py` | Konsistenzprüfer `MotionJudge`: Befehl, Encoder, Gyro, Kamera, Ultraschall → Zustand mit Hysterese; Schwellen in `Params` (Plan 04, §4.3) |
| `analyse_lauf.py` | Aufzeichnung (`.jsonl.gz` + `.cam`) → Bildpaare, Eichung gegen Gyro/Encoder, Prüfer gegen die Ereignisse des Fahrcodes (Treffer, verpasst, Fehlalarm) |
| `kante_voraus.py` + `test_kante_voraus.py` | (2026-12-15) „sehr nahes Hindernis direkt vor der Linse“ aus der senkrechten Kantenstärke der Bildmitte (`vedge_ratio` ≥ 1,15, nur beim Vorwärtsfahren): 5 von 5 Ereignisbildern, 1 Fehlalarm bei 85 Kontrollen, **nur 2 Hindernisse in einem Lauf**; Bericht `../ergebnisse/2026-12-15_kante_voraus.md` |
| `test_prototypen.py` | Tests: Verschiebung/Ausdehnung auf künstlichen Texturen, Geometrie, Prüferszenarien, Ende-zu-Ende mit künstlichem Lauf |

**Übernahme in den Produktivcode** nur nach Freigabe des Projektinhabers (Regel 3/4, Plan 04 §4.2, D5), dann mit Tests in `tests/`, `pyflakes` und ohne Änderung der Reihenfolge der Hardware-Aufrufe.
Bekannte Grenzen: der Prüfer nutzt feste Startschwellen (`Params`), die mit echten Daten bestimmt werden müssen; `egomotion.motion` nimmt nur **globale** Bewegung an (keine Zonen).
