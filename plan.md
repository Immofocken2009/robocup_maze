# Plan: genaue Heimweg-Rechnung mit gelernten Kachelzeiten (Stand 2026-12-02)

Auftrag Projektinhaber: Den Lernalgorithmus verbessern (wie lange Kacheln brauchen), alles einrechnen, was möglich ist, damit die Rechnung „wann zurück zum Start“ so genau wie möglich ist
und keine Zeit verschwendet wird. Konzept hier, dann Umsetzung (Ergebnisse unten).

(Der frühere Plan „Ausfall eines einzelnen Ultraschallsensors“ ist erledigt und steht in `docs/projekt/sensoren.md`, Abschnitt „Einzelner Ultraschallsensor ausgefallen“.)

## 1. Ausgangslage (gemessen vor der Änderung)

Fahrphysik (Drift, Rauschen, Schlupf, Gyro), 8-Minuten-Limit, erzeugte Labyrinthe 8×7 / 9×8 (je 6 Seeds) und „gross“:

| | Wert |
|---|---|
| zu spät (Zeitende vor dem Exit) | 0 von 18 |
| am Ende ungenutzte Zeit | im Mittel 37 s (8×7, Seeds 100–105), 47 s (106–111), 67 s (9×8) |
| erwartetes Ende der letzten Zusage gegen tatsächliches Ende | −11 … +8 s (die Schätzung selbst ist brauchbar) |

Woher die ungenutzten Sekunden kommen:
1. **Pauschaler Puffer** `TIME_MARGIN_S` = 20 s, egal wie sicher die Schätzung ist.
2. **`F` wird zu hoch geschätzt**: `max(config 3,5 s, gemessenes Mittel ca. 3,1 s)`, das Mittel wirft Vorwärtsfahrten auf neue Kacheln, auf bekannte Kacheln mit Tempo ×1,3 und rückwärts zusammen. Der Heimweg läuft fast nur über bekannte Kacheln (schneller), geschätzt wird er mit dem Durchschnitt.
3. **Exit-Zeit** `EXIT_SIGNAL_S` 7 s, das Licht braucht 6 s.
4. **„Alles oder nichts“**: passt das nächstgelegene Ziel nicht, fährt er heim, obwohl ein anderes Ziel (näher am Start) noch hineinpasst.
5. **Keine Nachprüfung unterwegs**: auf einem langen Weg über bekannte Kacheln wird die Zeit nicht neu bewertet.
6. **Lücken**: kein Heimweg bekannt → „reicht“ ohne Prüfung; Zeit verfehlter Aktionen (blockiert, schwarz erkannt) fließt nirgends ein.

## 2. Konzept

### 2.1 Aktionsarten (Kontext) statt einem Mittel für alle Fahrten
| Art | Bedeutung |
|---|---|
| `N` | vorwärts auf eine **neue** (unbesuchte) Kachel: misst Boden und Wände neu |
| `F` | vorwärts auf eine besuchte Kachel, normales Tempo (inkl. Abgleichsmessung) |
| `K` | vorwärts auf eine besuchte Kachel mit `KNOWN_SPEED_FACTOR` (schnell; gleiche Bedingung wie in `Explorer._forward`) |
| `B` | rückwärts (nur besuchte Kacheln) |
| `T` | 90°-Drehung (inkl. Zentrieren davor, Stufendrehung) |
| Blau | `BLUE_WAIT_S` je Fahrt auf eine blaue Kachel (wie bisher getrennt) |

`estimate_time` bestimmt die Art jeder Aktion aus der Karte (Zielkachel besucht? schnelle Bedingung?) und nimmt dafür die jeweilige Zeit.

### 2.2 Lernen (je Art): laufende Statistik und Schrumpfung zum Startwert
- Je Art wird nach jeder **erfolgreichen** Aktion Anzahl `n`, Mittel und Streuung (Welford) fortgeführt.
- Erwartung = `(n · Mittel + k0 · Startwert) / (n + k0)` mit `k0` = `TIME_PRIOR_N` (2): wenige Messungen bleiben nahe am Startwert, viele bestimmen das Ergebnis.
  **Kann auch unter dem Startwert liegen** (bisher nie): die Sicherheit kommt nicht mehr aus einem zu hohen Mittel, sondern aus der Streuung (2.4).
- Streuung je Art ebenso geschrumpft (Startstreuung `TIME_PRIOR_SIGMA_FRAC` · Startwert).
- Startwerte: `N`, `F` = `MOVE_TIME_S`, `K` = `MOVE_TIME_S` − Fahrzeitanteil · (1 − 1/`KNOWN_SPEED_FACTOR`), `B` = `MOVE_BACK_TIME_S`, `T` = `TURN_TIME_S`.

### 2.3 Verlustzeit verfehlter Aktionen
Aktionen ohne Erfolg (blockiert, schwarz/rot erkannt, Position korrigiert und neu geplant) kosten Zeit, stehen aber in keiner Art. Ihre Gesamtzeit geteilt durch die Zahl
erfolgreicher Fahrten ergibt einen **Zuschlag je Fahrt** (Erwartung, nur Mittelwert).

### 2.4 Dynamischer Puffer statt 20 s
Der Heimweg-Test lautet

```
jetzt + hin + heim + Exit + Puffer <= Limit
Puffer = TIME_MARGIN_S (Mindestpuffer für Unvorhergesehenes) + z · σ_gesamt
σ_gesamt² = Σ (Streuung der einzelnen Aktion)²                 (zufällig, unabhängig)
          + Σ_Arten (Anzahl · Streuung der Art / √(n + k0))²    (systematisch: das Mittel einer Art kann insgesamt daneben liegen)
```
`z` = `TIME_SAFETY_Z` (1,64 = 95 % einseitig). Viele Messungen und kurze Wege geben einen kleinen Puffer, wenige Messungen, lange Wege und starke Streuung einen großen.

### 2.5 Exit
`EXIT_SIGNAL_S` = `EXIT_LIGHT_S` + 0,5 s (6,5 statt 7).

### 2.6 Entscheidungen
1. **Alternativen** (`Explorer._alternative`): passt das nächstgelegene Ziel nicht, werden die übrigen Grenzkacheln (nach Entfernung, höchstens `TIME_ALT_MAX` = 12) einzeln geprüft; gewählt wird das passende mit der kleinsten Summe hin + heim. Erst wenn keines passt, geht es heim („Zeit knapp“).
2. **Nachprüfung unterwegs**: im Modus „erkunden“ prüft `_execute` nach jeder Aktion den Rest des Plans neu (mit den inzwischen gelernten Zeiten); passt er nicht mehr, bricht der Plan ab und `_explore` entscheidet neu (Alternative oder heim).
3. **Kein Heimweg bekannt** vom Ziel: Rückweg = Hinweg rückwärts gerechnet plus Heimweg von jetzt (statt „reicht“); ist auch von jetzt keiner bekannt, gilt „reicht“ wie bisher.
4. Trace `zeit` bekommt `puffer`, `sigma`, `zuschlag`, `arten` (Erwartung je Art); neuer Trace `alternative`.

### 2.7 Bewusst nicht gemacht
- **Lernwerte über Läufe hinweg speichern**: die Entscheidung fällt am Ende des Laufs, dann hat jede Art längst viele Messungen; der Vorteil wäre nur in den ersten Fahrten, dafür ein versteckter Zustand zwischen Läufen.
- **Kachelmaß in die Startwerte**: wirkt nur in den ersten zwei Aktionen, die Statistik übernimmt schnell.
- **Zeitoptimale Heimwegplanung** (reine Zeit statt Kosten mit Aufschlägen): Unterschied ca. 1 s je Drehung, bleibt wie es ist.
- **Zeit für Lack of Progress** (Umsetzen von Hand): nicht vorhersehbar.

## 3. Prüfung (vorher/nachher gleiche Seeds)
- Kennzahlen: Zahl „zu spät“ (muss bei 0 bleiben bzw. ≤ 1 von ca. 40), ungenutzte Zeit am Ende, besuchte Kacheln.
- Zusätzlich ein Lauf mit unerwarteten Störungen (zufällig Verzögerungen), damit der dynamische Puffer nicht nur im Idealfall besteht.
- Tests: Statistik, Arten in `estimate_time`, Puffer, Alternative, Nachprüfung, Heimweg unbekannt, ganze Suite.

## 4. Umsetzung und Ergebnis (2026-12-02)

Umgesetzt wie in 2.1–2.6 (Code: `navigation/pathfinding.py` `action_kinds`, `estimate_time`, `TimeModel`; `navigation/explorer.py` `_known_fast`, `_time_check`, `_enough_time_for`, `_alternative`, Nachprüfung in `_execute`; `config.py`). Beschreibung, Werte und Messung: `docs/projekt/explorer.md`, Abschnitt „Zeitschätzung aus dem Lauf lernen, Heimweg-Rechnung“.

| 36 Läufe (8×7 und 9×8), Fahrphysik | vorher | nachher |
|---|---|---|
| ungenutzte Zeit am Ende, Median | 42 s | 23 s |
| ungenutzte Zeit, Mittel | 54 s | 39 s |
| besuchte Kacheln, Mittel | 44,7 | 46,6 |
| zu spät (Exit verpasst) | 0 | 1 (Positionsfehler-Schleife auf dem Heimweg) |
| mit Störungen: ungenutzt Median / zu spät | 41 s / 1 | 31 s / 1 (Wand auf dem Heimweg blockiert) |

Offen (eigene Entscheidung, nicht Teil der Zeitrechnung):
- Schleife „schwarze Kachel auf besuchter, als normal geführter Kachel“: derselbe Plan wird bis zum Zeitende wiederholt. Idee: bei Wiederholung die Position über das Wandmuster prüfen (`_check_tile`) oder die Kante sperren.
- Heimweg durch Wand-Fehlmeldung blockiert: Umweg erst nach Zeitverlust.
- Startwerte `MOVE_TIME_S`, `TURN_TIME_S` am echten Roboter einmessen (dann stimmt auch die Schätzung der ersten Fahrten).
