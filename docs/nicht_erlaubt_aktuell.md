# Was am Roboter so, wie er jetzt ist, nach dem Regelwerk 2027 nicht erlaubt wäre

Stand 2026-12-01, geprüft gegen [regelwerk_2027.md](regelwerk_2027.md) (Abschnittsnummern wie im PDF) und gegen den Code (`main.py`, `hardware/`, `web/`) und die Hardwareliste in `CLAUDE.md`.
Drei Gruppen: **A** = verstößt nach dem Wortlaut, **B** = Pflichtausstattung fehlt oder ist unbekannt (Inspektion), **C** = Grauzone, vorher klären.
Nichts davon habe ich im Code geändert; die Vorschläge stehen jeweils dabei. Entscheiden muss der Projektinhaber (Regel 4 in `CLAUDE.md`).

## A. Verstößt nach dem Regelwerk

| # | Was jetzt ist | Regel | Warum nicht erlaubt | Vorschlag |
|---|---|---|---|---|
| A1 | **Vier Taster** K1–K4: K1 Start, K2 Stopp, K3 Lack of Progress, K4 frei; K1 doppelt = Start mit 40 s Kalibrierzeit | 4.2.8: **ein einziger** physischer binärer Taster/Schalter für Start **und** LoP; das LoP-Verfahren darf nur diesen Taster und höchstens einen weiteren Schalter zum Abschalten der Spannung enthalten | Start und LoP mit zwei verschiedenen Tastern (K1/K3) sowie ein Stopp-Taster, der den Lauf zurücksetzt (K2), gehören nicht zu den erlaubten Bedienelementen. Der Projektinhaber hat die Belegung am 2026-11-03 trotz Hinweis behalten, mit dem Regelwerk 2027 gilt der Wortlaut weiter | **Ein** Taster (K1) für alles: 1. Druck = Start; nach einem LoP erkennt der Roboter das Hochheben (Beschleunigungssensor des MPU-6050) und wartet, ein Druck auf denselben Taster setzt fort. „Doppeldruck für Kalibrierzeit“ entfällt oder wird zu langem Druck. K2 als **Spannungsschalter** (echt Strom aus), K3/K4 abklemmen |
| A2 | **Einstellungen können im Lauf über das WLAN geändert werden**: der Roboter liest `data/settings.json` vor **jeder Fahrt** neu (`RealRobot.apply_settings`), die Webseite schreibt die Datei (Reiter „Einstellungen“) | 4.1.1: keine Information an den Roboter, auch nicht drahtlos; 5.3.9: im Wertungslauf keine Änderung von Code/Codeauswahl | Eine Änderung während des Laufs ist eine Eingabe an den Roboter von außen | Einstellungen **einmal bei K1 lesen und einfrieren** (`apply_settings` nur beim Start des Laufs). Ändern nur vor dem Start |
| A3 | **Drahtlose Befehle an den Roboterdienst** (`/robot`-WebSocket): `viewers` (Zuschauerzahl, steuert nur die Kamera-Kodierung) und `red_mode` (nur im Zustand „Start“/„Fertig“, nicht im Lauf) | 4.1.1 | `red_mode` ist nur vor dem Lauf möglich (in Ordnung), `viewers` beeinflusst nichts am Fahren, ist aber eine Eingabe von außen | Während des Laufs alle eingehenden Nachrichten ignorieren; Zuschauerzahl nicht mehr senden (Kamerabild nur auf Anforderung vor dem Lauf) |

## B. Pflichtausstattung fehlt oder ist unbekannt

| # | Was | Regel | Stand | Maßnahme |
|---|---|---|---|---|
| B1 | **Identification Light** (eine eigene LED oder ein Display nur für Opfer und Exit-Bonus, für den Schiedsrichter gut sichtbar) | 4.2.11, 5.6.1, 5.6.12 | **fehlt**. `RealRobot.signal_exit` tut nichts („keine Blinkhardware“) | LED mit Vorwiderstand an einen freien GPIO oder einen BrickPi3-Anschluss, hell, oben am Roboter, Treiber `hardware/light.py`. Ohne sie: **kein Exit-Bonus**, keine Opferpunkte |
| B2 | **Griff** zum Anheben im Lauf | 4.2.7 | **unbekannt** (in `CLAUDE.md` nicht erwähnt) | prüfen, sonst anbauen; muss das Hochheben nach LoP ohne Anfassen der Sensoren erlauben |
| B3 | **Höhe ≤ 25 cm** | 4.2.9 | **unbekannt** (gemessen sind nur Länge 16,5 cm und Breite 19,5 cm) | messen: Pi, Kamera, Taster und Antenne mitzählen |
| B4 | Taster **für den Schiedsrichter gut sichtbar** und ein **Spannungsschalter** (Not-Aus) | 4.2.8, 1.3.2 | unbekannt (Taster sitzen auf dem Tastermodul) | Lage und Beschriftung prüfen |
| B5 | **Akku-Sicherheit**: Lithium-Akkus in Schutztasche, Messpunkte der Spannung abgedeckt, sichere Verkabelung, **Not-Aus-Funktion**; ≤ 48 V DC | 1.3.2, 4.2.6 | unbekannt (Akku 11,45 V gemessen, Art unbekannt) | Checkliste vor der Inspektion |
| B6 | **Rettungspaket-System** (Pakete ≥ 1,5 cm je Seite, ≥ 3,375 cm³, bleiben liegen) und **Opfererkennung** | 3.7, 5.6 | **fehlt** (aktuelle Phase: keine Opfer, siehe `CLAUDE.md`) | siehe [perfekter_lauf.md](perfekter_lauf.md) |
| B7 | **Quellcode vor dem Wettkampf abgeben**, Inspektion, Technische Beschreibung, Poster, Video | 4.4.7, 7.3 | offen | Quellcode liegt öffentlich auf GitHub (Aufzeichnungen verschlüsselt); Dokumente sind eine eigene Aufgabe |

## C. Grauzone, vor dem Wettkampf klären (Forum oder Schiedsrichter)

| # | Was | Regel | Einschätzung |
|---|---|---|---|
| C1 | **WLAN und Webseite im Lauf** (der Roboter sendet Zustand, Karte und Kamerabild an Browser) | 1.3.1, 4.1.1 | Nur Ausgabe, nichts an den Roboter: nach dem Wortlaut nicht verboten (4.1.1 verbietet Information **an** den Roboter). Der Veranstalter kann WLAN im Wettkampfbereich trotzdem sperren. **Der Roboter darf nie von der Verbindung abhängen** (heute schon so). Die Regel für Roboter untereinander (2,4 GHz, ≤ 100 mW EIRP) betrifft nur Roboter-zu-Roboter-Verbindungen |
| C2 | **Kamerabilder und Aufzeichnungen** (Rohbilder, 1 Bild/s, im Lauf auf die SD-Karte, danach verschlüsselt auf GitHub) | 4.2.10 (nicht über Wände sehen), 1.4.3 | Die Kamera sitzt 4,5 cm hoch und sieht nur Wandflächen vor dem Roboter, nicht über die Wände: unkritisch. Aufzeichnen ist nicht verboten |
| C3 | **Pi AI Camera** für Opfer (geplant) und **BrickPi3/Raspberry Pi** | 4.2.3 | Verboten sind Kits oder Sensoren, die **speziell** für eine Hauptaufgabe von Rescue gemacht sind. Eine allgemeine KI-Kamera ist nach dem Wortlaut erlaubt. Im Zweifel vorher das Komitee fragen |
| C4 | **Lernende Parameter und Karte nach LoP im Speicher** | 5.5.2, 3 (Zusammenfassung) | Der Roboter behält die Karte (K3 setzt nur fort). Das Regelwerk erwähnt, dass ein Roboter die Karte „auf einem nichtflüchtigen Medium“ sichern kann, um nach einem Neustart weiterzumachen. Wenn der LoP-Ablauf einen **Neustart** (Spannungsschalter) enthält, würde die Karte verloren gehen: Kartensicherung am Checkpoint auf die SD-Karte wäre dann nötig |
| C5 | **Kachelmaß 28 oder 30 cm** | 3.1.2, 3.3.3 | siehe [regelwerk_2027.md](regelwerk_2027.md) Abschnitt 3, Raster im Code ist 30 cm |
| C6 | **Aufgabenteilung/Mentoren**: der Code entstand zum großen Teil mit KI-Unterstützung | 1.5.3, 2.4, 2.5 | Regeln verlangen, dass die Schüler ihre Arbeit **selbst erklären** können („nicht nur was, sondern wie“) und dass nichts die Arbeit des Wettbewerbs übernimmt. Kein technisches Verbot, aber Thema für Interview und Inspektion (4.4.4): Der Projektinhaber muss jeden Teil erklären können |

## D. Nicht verboten, aber ein Regelfehler wäre teuer

- `signal_exit` darf **nur auf der Startkachel** ausgelöst werden (sonst −5, 5.6.14), nie nach einer Positionskorrektur ohne Prüfung, ob die Position stimmt.
- **Schwarz betreten = LoP** (−15 im Zuverlässigkeitsbonus + Zeit): der Farbsensor ist **noch nicht kalibriert** (alle Böden gelten als „normal“, `CLAUDE.md`). Vor dem Wettkampf zwingend `python3 call.py --rgb`.
- **Blau: 5 s am Stück stehen**: der Explorer wartet `BLUE_WAIT_S`; geprüft nur in der Simulation.
- **Keine Vorab-Kartierung** (4.1.3, 5.2.5): nichts Labyrinthspezifisches im Code oder in den Daten. Die historischen Labyrinthe liegen nur in `simulation/mazes/`, der Roboterdienst liest sie nicht.
