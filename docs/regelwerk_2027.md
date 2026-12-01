# Regelwerk RoboCupJunior Rescue Maze 2027 – Analyse

> **Maßgeblich ist die Final-Fassung vom 2026-11-25** ([RCJRescueMaze2027-final.pdf](https://junior.robocup.org/wp-content/uploads/2026/11/RCJRescueMaze2027-final.pdf), 29 Seiten,
> Text: [quellen/RCJRescueMaze2027-final.txt](quellen/RCJRescueMaze2027-final.txt)). Der zuerst genannte **Draft vom 2026-09-08** (32 Seiten,
> [quellen/RCJRescueMaze2027-draft.txt](quellen/RCJRescueMaze2027-draft.txt)) ist überholt. Die Final-Fassung wurde am 2026-12-01 von einem Recherche-Agenten gefunden
> (Verweis auf https://junior.robocup.org/rcj-rescue-maze/, Meldung vom 2026-11-13) und danach von mir **selbst im PDF nachgelesen** (Kachel 26–32 cm, Absatz 4.1.2).
> Die Final-Fassung ist ein Neuschrieb mit geänderten Begriffen („Hazard Zone“ statt „Dangerous Zone“, „Field Judge“, „Designated Team Member“) und neuen Abschnittsnummern.
> **Die Abschnitt 1 bis 7 unten beschreiben den Draft (Nummern des Drafts); wo die Final-Fassung abweicht, steht es in Abschnitt 0.** Abschnitt 0 gilt vor allem anderen.

## 0. Final-Fassung 2027 (2026-11-25): maßgebliche Regeln und Abweichungen vom Draft

Liste der **einzigen echten Regeländerungen gegenüber 2026** laut Final-Fassung (Seite 2): Buchstaben → Smileys · **Kachel 26–32 cm ohne Messtoleranz** · **Wände 12,5 cm** ·
Rampen in der Hazard Zone bis 30° · Rettungspakete ohne Mengenbegrenzung, mindestens 1,5 cm je Seite und 3,375 cm³ · Exit-Bonus verlangt 5 s **Dauerlicht** statt Blinken ·
Exit-Bonus auf der falschen Kachel und jede andere Benutzung der Identification Light zählt als Fehlidentifikation · „Dangerous Zone“ → „Hazard Zone“.

**Abweichungen Final gegenüber Draft (nach Abschnittsnummern der Final-Fassung):**

| Thema | Draft (Abschnitt 1–7 unten) | **Final (maßgeblich)** | Folge |
|---|---|---|---|
| **Kachelmaß** (4.1.2) | „28 cm × 28 cm“ | **Quadrate mit Seiten zwischen 26 und 32 cm (einschließlich), 0 % Toleranz.** Alle übrigen Maße ±10 % (4.1.1). Der Boden besteht aus ganzen Kacheln, Höhenversatz und Spalten bis 3 mm (4.1.5). Kein Satz mehr über die Gangbreite 28 cm | Die Kachelgröße ist je Feld **nicht festgelegt**: der Roboter darf nicht von 30 cm ausgehen (siehe Abschnitt 0.2). Alte Felder mit 30 cm bleiben erlaubt |
| Wandhöhe (4.1.3) | ≥ 12,5 cm | ≥ 12,5 cm, gemessen vom Feldboden, Länge der Kachel | gleich |
| Lichte Höhe (4.1.4) | 25 cm unter Brücken, Roboter ≤ 25 cm (4.2.9) | **„Der Mindestabstand zwischen Boden und jeder Decke beträgt 25 cm“**; eine ausdrückliche Roboterhöhe steht in der Final-Fassung nicht (der Roboter muss unter 25 cm durchpassen) | Höhe messen bleibt nötig, aber als Durchfahrtsmaß |
| Zufallsplatzierung der Farbkacheln per Würfel, Kacheln erst nach Fahrtbeginn gelegt (5.3.7, 5.3.11) | ja | **steht nicht mehr** in dieser Form; 4.1.6: Wände, Feldelemente **und Kacheln** dürfen vor dem Lauf geändert werden, solange Punkte und Schwierigkeit gleich bleiben | Weiter nichts vorab wissen (5.1.2) |
| **Taster/Schalter** (4.2.8) | **ein** physischer binärer Taster für Start und LoP, höchstens ein Spannungsschalter | **entfällt**. Dafür 6.4: Das **LoP-Verfahren** wird dem Field Judge **vor jedem Spiel erklärt und gezeigt** (6.1.2), muss **gleichbleibend, einfach und für den Judge leicht nachzuvollziehen** sein (6.4.3), und **nur das gezeigte Verfahren** darf ohne Änderung benutzt werden, **auch keine Einstellungen ändern** (6.4.4). Neustart am letzten Checkpoint **in beliebiger Richtung** (6.4.1) | Mehrere Taster sind nicht mehr verboten, **das Verfahren muss aber einfach, wiederholbar und vorgeführt sein** |
| Griff (4.2.7) | ja | ja (5.2.5) | gleich |
| Identification Light (4.2.11) | dediziert für Opfer und Exit | 5.2.7: **muss vorhanden und für den Field Judge gut sichtbar sein**; 6.5.1: **jede Benutzung, die kein Opfer und keinen Exit-Bonus punktet, ist eine Fehlidentifikation (−5)** | Light nie für Status/Debug benutzen |
| Fehlidentifikation (5.6.14) | Opfer außerhalb 15 cm gemeldet, oder Exit auf falscher Kachel | 6.5: **Licht benutzt, aber weder Opfer noch Exit-Bonus gewertet**; dasselbe Opfer mehrfach zu melden ist keine Fehlidentifikation (6.5.2) | |
| Erkennungsbereich (3.6, 5.6.1) | „innerhalb 15 cm“ | **Halbkreis mit Radius 15 cm vor dem Opfer** (4.4.6.5); gewertet wird, wenn der Roboter **im Bereich bleibt, still steht und 5 s lang 500 ms an / 500 ms aus blinkt** (4.4.6.7) | |
| Rettungspaket gewertet (3.7) | innerhalb 15 cm abgeworfen | 5.3.3: **nachdem der Roboter den Bereich ganz verlassen hat, das Paket still liegt, ganz im Bereich liegt und das Opfer identifiziert ist** | |
| **Generative KI** | nicht geregelt | **1.4.6: Teams müssen jedes generative KI-Werkzeug, das sie für Inhalte in Code oder Dokumentation genutzt haben, offenlegen, jedes System nennen und kurz erklären, wie sie es benutzt haben** (Korrektur, Grammatik, Übersetzung ins Englische muss nicht genannt werden) | **Pflicht für dieses Projekt**: der Roboter-Code entstand mit Claude. Siehe [nicht_erlaubt_aktuell.md](nicht_erlaubt_aktuell.md) |
| Kommunikation (1.3.1) | nur 2,4 GHz, ≤ 100 mW EIRP zwischen Robotern | gleich; „Wireless-Ausrüstung muss die Gesetze des Gastlandes einhalten“ | |
| Not-Aus (1.3.2) | „Not-Aus-Funktion“ | „jeder Roboter muss eine **leicht erreichbare Möglichkeit haben, die Spannung sofort abzuschalten**“ | Spannungsschalter nötig |
| Besuchte Kachel (Glossar) | mehr als die Hälfte des Roboters in der Kachel | gleich; **„Successfully visits“**: die Kachel zählt nur, wenn der Roboter danach weiterfahren kann (umgekippt auf die nächste Kachel zählt nicht) | |
| Wertung Rampe/Treppe (4.4.4.6, 4.4.5.7) | ganz in der oberen horizontalen Kachel | gewertet, wenn der Roboter nach der Rampe/Treppe eine **horizontale Kachel erfolgreich besucht, von der er nicht gestartet ist**; Rampen/Treppen enden immer mit einer horizontalen Kachel | |
| Bodenwelle gewertet (4.4.1.5) | je Kachel mit Bodenwelle | gewertet, wenn der Roboter nach der Bodenwelle **erfolgreich eine Kachel ohne Bodenwelle besucht** | |
| Blau (4.3.1) | 5 s stehen | 5 aufeinanderfolgende Sekunden still, **bevor** er eine andere Kachel betritt, sonst LoP; gewertet, wenn danach eine andere Kachel erfolgreich besucht wird | |
| Schwarz (4.3.2) | Besuch = LoP; virtuelle Wand für linear/floating | gleich | |
| Silber (4.3.3) | Checkpoint | **zuletzt besuchte Silberkachel = aktueller Checkpoint**; gewertet bei erfolgreichem Besuch | |
| Hindernisse (4.4.2) | ≥ 15 cm, ≥ 20 cm von Wänden | gleich | |
| Treppen (4.4.5) | Oberseite ≥ 15 cm | Oberseite **≥ 15 cm, aber kürzer als eine Kachel**; Neigung ≤ 25° (Hazard 30°); Stufenhöhe ≤ 2 cm; enden mit horizontaler Kachel | |
| Spielstart (6.1) | Start zur angesetzten Zeit | der Field Judge zählt herunter und startet die Zeit; Kalibrierung darf übersprungen werden; **nach Beginn des Wertungslaufs keine Änderung an Code/Codeauswahl** (6.1.4) | wie bisher |
| Start (6.3.2) | – | **Der Roboter darf in beliebiger Richtung auf der Startkachel starten** | Der Roboter darf nicht von „Norden“ ausgehen müssen (tut er nicht: Karte relativ) |
| Spielende (6.6) | 8 min, Kapitän, Exit | zusätzlich **der Field Judge kann das Spielende erklären** | |
| Lack of Progress (6.4.5) | Kapitän, schwarz, blau, Feld beschädigt, Berührung | Designated Team Member erklärt, Berührung ohne Erlaubnis, **Field Judge erklärt**; schwarz/blau stehen in 4.3 | |

### 0.1 Was die Final-Fassung für die früheren Aussagen in diesem Ordner ändert

- **Ein einziger Taster ist nicht mehr vorgeschrieben.** Die frühere Einstufung „verstößt“ in [nicht_erlaubt_aktuell.md](nicht_erlaubt_aktuell.md) (A1) ist damit **hinfällig**, es bleibt die Pflicht, ein **einfaches, vorgeführtes, immer gleiches LoP-Verfahren** zu haben.
- **Kachelmaß:** offen war „28 oder 30“. Die Final-Fassung löst es anders: **26 bis 32 cm, je Feld**. Der Roboter darf `TILE_SIZE_CM = 30` nicht als Konstante annehmen, siehe 0.2.
- **KI-Offenlegung (1.4.6)** ist neu und gilt für dieses Projekt.

### 0.2 Folge der Kachelspanne 26–32 cm für den Roboter

**Erledigt am 2026-12-01: der Roboter misst die Kachelgröße am Start** (siehe [simulation_regelcheck.md](simulation_regelcheck.md) Abschnitt 4). Hintergrund: Im Code steckte das Raster 30 cm im Halteraster (Abstand vorne = Kachelmitte + n · Kachelgröße), im Wandabstandsraster der Lenkung (Wand 5,25 + n · 30), in der Positionszählung und in den Zeitschätzungen. Bei 26 cm Kachel liegt die
nächste Wand 4 cm früher, bei 32 cm 2 cm später. Das Ergebnis eines Simulationsversuchs mit abweichendem Raster steht in [simulation_regelcheck.md](simulation_regelcheck.md) Abschnitt 4.

---

# Teil 1 bis 7: Analyse des Drafts vom 2026-09-08

Quelle: [RCJRescueMaze2027-draft.pdf](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf), „Last updated: 2026-09-08“, 32 Seiten
(Text: [quellen/RCJRescueMaze2027-draft.txt](quellen/RCJRescueMaze2027-draft.txt)). **Überholt, wo Abschnitt 0 abweicht.**

Abschnittsnummern in Klammern wie im PDF. **Stand dieses Dokuments: 2026-12-01.**

## 1. Änderungen gegenüber 2026 (Seite 4 des PDFs)

| Was | 2026 | 2027 | Folge für Roboter/Simulation |
|---|---|---|---|
| Opfer „Buchstaben“ | Buchstaben H/S/U (Φ Ψ Ω) | **Smileys** (Emoji) traurig/neutral/glücklich, in einer von der Wand **unterscheidbaren Farbe**, Durchmesser **4 cm** (3.6.4) | Opfererkennung muss Gesichter erkennen statt Buchstaben (noch nicht gebaut) |
| Kachel | „30 cm × 30 cm“ | **„A Tile is a space of 28 cm × 28 cm“** (3.1.2) | **Unklar**, siehe 3. Der Gang zwischen zwei Wänden ist weiter 28 cm breit (3.3.3) |
| Wände | mindestens 15 cm hoch, 30 cm lang | **mindestens 12,5 cm hoch**, „die Länge einer Kachel“ (3.1.3); Stützen/Profile an den Enden zählen zur Wand (3.1.4) | Niedrigere Wände: Sensoren und Kamera dürfen nicht über die Wand sehen (4.2.10) |
| Rettungspaket | mindestens 1 cm je Seite, 1 cm³, höchstens 8 Stück | **mindestens 1,5 cm je Seite, 3,375 cm³**, **keine Höchstzahl** (3.7.3) | Größerer Auswurfschacht |
| Exit-Bonus | am Start 10 s mit der Opfer-LED blinken (1 s an, 1 s aus) | **am Start stehen bleiben und die „Identification Light“ mindestens 5 s einschalten** (5.6.12) | Der Roboter braucht die Identification Light (fehlt) |
| Exit-Bonus woanders | – | Der Exit-Bonus-Vorgang **auf einer anderen Kachel als der Startkachel zählt als Fehlidentifikation** (−5, 5.6.14) | Nur auf der Startkachel auslösen |
| Identification Light | „LED oder Display“ | **dediziert nur für Opfer und Exit-Bonus**, vom Schiedsrichter gut zu sehen (4.2.11) | Eigene LED, nicht mit Status-LEDs teilen |

Alles andere am Spielablauf und an der Punktevergabe ist laut Änderungsliste gleich geblieben.

## 2. Feld (Abschnitt 3)

- **Kacheln/Wände** (3.1): horizontaler Boden, Randwand, Rampen, Wände im Feld. Wände ≥ 12,5 cm hoch. Rampen sind Kacheln, **höchstens 25°** Steigung, immer gerade;
  **keine Abbruchkante direkt hinter dem Anstieg** (kein Gipfel, 3.1.5–6).
- **Boden** (3.2): glatt oder rau (Linoleum/Teppich), **bis 3 mm Höhenversatz** zwischen Kacheln, **Löcher ca. 5 mm** für die Wandbefestigung. Farbkacheln liegen zu Spielbeginn,
  können sich leicht verschieben (3.2.2). **Schwarz = Loch** (meiden). **Silber = Checkpoint.** **Blau = Pfütze: 5 s am Stück stehen bleiben, bevor die nächste Kachel betreten wird.**
  **Rot = Eingang der Gefahrenzone.**
- **Brücken** (3.2.7): Kacheln über anderen Kacheln, von Wänden getragen; **lichte Höhe mindestens 25 cm**. Der Roboter muss darunter durchfahren können (Roboterhöhe ≤ 25 cm, 4.2.9).
- **Pfad** (3.3): „Linear tiles“ = Kacheln, die man vom Start aus an der linkesten oder rechtesten Wand entlang erreicht; „floating tiles“ = der Rest (freistehende Wände, Inseln).
  **Schwarze Kacheln zählen dabei als virtuelle Wände** (3.3.2): sie machen Kacheln zu Floating Tiles. Gänge sind 28 cm breit, sie können in größere Räume („Foyers“) münden.
  Genau **eine Startkachel**, beliebig im Feld. **Wände dürfen vor dem Lauf entfernt, ergänzt oder geändert werden** (3.3.6), gegen Vorab-Kartierung.
- **Bodenwellen, Hindernisse, Treppen** (3.4): Bodenwellen **≤ 1 cm**, nie auf Rampen/Treppen. **Hindernisse ≥ 15 cm hoch**, beliebig schwer/geformt, ggf. am Boden befestigt;
  Platzierung: **mindestens 20 cm von jeder Wand** oder **an einer Wand und mindestens 20 cm von der gegenüberliegenden Kachelkante und von anderen Hindernissen**.
  Umgestoßene oder verschobene Hindernisse bleiben liegen. **Treppen**: so breit wie der Gang, **höchstens 2 cm hoch**, Oberseite **mindestens 15 cm** lang, Neigung der Platte **< 25°**
  (in der Gefahrenzone **< 30°**), immer zwischen Wänden, ändern die Ebene wie eine Rampe.
- **Gefahrenzone** (3.5): schwieriger, mit roter Kachel am Eingang und **komplett von Wänden umgeben**; sie blockiert nichts (der Rest ist auch ohne sie komplett lösbar); darin:
  Bodenwellen auf Rampen erlaubt, **Bodenwellen bis 2 cm**, **Geröll (nicht befestigt) bis 1 cm**, Treppen < 30°. Die Startkachel liegt nicht darin.
- **Opfer** (3.6): ca. **7 cm über dem Boden**. **Nie an Wänden, die zu schwarzen/silbernen/blauen/roten Kacheln, Kacheln mit Hindernissen/Bodenwellen/Treppen oder Rampen zeigen.**
  Zwei Arten: **Smiley-Opfer** (Ø 4 cm, traurig = verletzt „harmed“, neutral = stabil „stable“, glücklich = unverletzt „unharmed“, evtl. gedreht) und **Cognitive Targets**
  (Kreis Ø 5 cm aus 5 Ringen mit Ø 1/2/3/4/5 cm; Farbwerte schwarz −2, rot −1, gelb 0, grün +1, blau +2; **Summe der 5 Ringe einzeln**, gleiche Nachbarfarben werden nicht zusammengefasst;
  **Summe 2 = verletzt, 1 = stabil, 0 = unverletzt**). Es kann **Attrappen** geben (andere Symbole/Farben, Targets mit anderer Summe), die **nicht** gemeldet werden dürfen.
- **Rettungspakete** (3.7): bleiben nach dem Abwurf beim Opfer (kein Wegrollen), je Seite ≥ 1,5 cm, ≥ 3,375 cm³, Abwurf für den Schiedsrichter eindeutig sichtbar.
  Das Team bringt und lädt die Pakete selbst.
- **Umgebung** (3.8): Licht- und Magnetfelder (Kabel unter dem Boden, Metall) können abweichen, Kamerablitze von Zuschauern möglich.

## 3. Unklarheit: Kachelmaß 28 oder 30 cm?

2027 steht „A Tile is a space of 28 cm × 28 cm“ (3.1.2) **und** weiter „der Gang zwischen zwei gegenüberliegenden Wänden ist 28 cm breit, weil die Wände nicht beliebig dünn sind“ (3.3.3).
Am wahrscheinlichsten bleibt das Raster **30 cm** (28 cm freie Fläche + Wanddicke ca. 2 cm), die Formulierung nennt jetzt die freie Fläche. Absicherung nicht aus dem Text möglich:
**vor dem Wettkampf im Forum klären** bzw. mit dem Veranstalter. Der Roboter misst Wände mit Ultraschall und regelt auf die Mitte, `TILE_SIZE_CM` (30) steckt aber im Halteraster
(Abstand vorne = Mitte + n · 30 cm), in der Kartenzählung und in der Simulation. Bei Raster 28 würde das Halteraster nicht mehr passen. Das ist ein offener Punkt für den Projektinhaber.

## 4. Roboter (Abschnitt 1.3 und 4)

- **Steuerung** (4.1): vollständig autonom; **keine Fernsteuerung, keine Information an den Roboter** (Sensoren außerhalb, Kabel, drahtlos); Start **von Hand durch den Teamkapitän**;
  **Vorab-Kartierung verboten** (programmierte Bewegungen nach bekannten Positionen); der Roboter darf das Feld nicht beschädigen.
- **Bau** (4.2): Baukasten erlaubt, wenn die Konstruktion wesentlich eigene Arbeit ist; **keine käuflichen Kits/Sensoren, die speziell für eine Hauptaufgabe von Rescue gemacht sind** (sofortige Disqualifikation);
  nur Laser Klasse 1 und 2 (Datenblatt); keine Drohnen/Hovercrafts. **Griff** zum Anheben im Lauf (4.2.7). **Ein einziger physischer binärer Schalter/Taster**, für den Schiedsrichter gut sichtbar, **zum Starten am Anfang
  und nach einem Lack of Progress**; das Verfahren nach einem LoP darf **nur diesen Taster und höchstens einen weiteren Schalter zum Abschalten der Spannung** enthalten und muss dem Schiedsrichter **vor jedem Lauf** genannt werden (4.2.8).
  **Höhe ≤ 25 cm** (4.2.9). **Keine Sensoren, die über die Wände sehen** (4.2.10). **Identification Light** (4.2.11). **Nichts am Feld markieren** (4.2.12).
- **Akku/Strom** (1.3.2): kein Netzstrom, höchstens 48 V DC; Lithium-Akkus in Schutztaschen, Ladung beaufsichtigt, Messpunkte abgedeckt, Not-Aus.
- **Kommunikation** (1.3.1): Roboter untereinander nur im 2,4-GHz-Band mit höchstens 100 mW EIRP; Kommunikation zwischen Teilen desselben Roboters erlaubt. Während des Laufs darf **keine Information an den Roboter** gehen (4.1.1).
- **Team** (4.3/4.4): ein Roboter, Quellcode vor dem Wettkampf abgeben, Inspektion, Roboter ähnlich dem eines anderen Teams ist verboten.

## 5. Spiel (Abschnitt 5)

- **8 Minuten pro Spiel inklusive Kalibrierung** (5.3.1); das Spiel beginnt zur angesetzten Zeit, ob das Team bereit ist oder nicht. Kalibrieren heißt Messwerte nehmen und das Programm anpassen, ist keine Vorab-Kartierung;
  der Roboter darf beim Kalibrieren nicht selbst fahren. **Nach Beginn des Wertungslaufs keine Kalibrierung und kein Wechsel von Code/Codeauswahl mehr** (5.3.9). Man darf ohne Kalibrierung starten (5.3.10).
- **Zufallsplatzierung**: Der Schiedsrichter würfelt (oder anderes Zufallsverfahren), wo die schwarzen, blauen, roten und silbernen Kacheln liegen; das Team erfährt sie erst bei Laufbeginn; die Kombination der schwarzen Kacheln
  muss **lösbar** sein. **Erst wenn der Roboter losfährt, legt der Schiedsrichter die Farbkacheln** (5.3.7, 5.3.11). Wände dürfen vorher geändert werden (5.3.8).
- **Besuchte Kachel** (5.4.4): mehr als die Hälfte des Roboters (von oben) ist in der Kachel.
- **Lack of Progress** (5.5): wenn (a) der Kapitän LoP erklärt, (b) der Roboter eine schwarze Kachel besucht, (c) er nach einer blauen Kachel eine andere betritt, ohne 5 s am Stück gestanden zu haben, (d) er das Feld beschädigt,
  (e) ein Teammitglied ohne Erlaubnis Feld oder Roboter berührt. Danach kommt der Roboter **zum zuletzt besuchten Checkpoint** (oder zur Startkachel) und darf **in beliebiger Richtung** eingesetzt werden (5.5.2). Nur das vorab genannte LoP-Verfahren ist erlaubt.
- **Ende** (5.7): 8 Minuten um, Kapitän ruft das Ende, oder der Roboter ist auf der Startkachel und bekommt den Exit-Bonus.

## 6. Punkte (5.6) – ohne Rampen/Treppen/Opfer in Klammern

| Punkte | Wert |
|---|---|
| Opfer erkannt (Roboter stoppt **≤ 15 cm** vor dem Opfer und blinkt die Identification Light **5 s lang im Stand**, **500 ms an / 500 ms aus**) | Smiley auf linearer Kachel 5, Cognitive Target 10; **auf Floating Tile 15 bzw. 30** |
| Rettungspaket (komplett innerhalb 15 cm, nur für erkannte Opfer) | 10 für ein Paket, **30 für zwei** am selben Opfer. Verletzt: 2 Pakete, stabil: 1, unverletzt: 0 |
| Blaue Kachel (SBV) | **30** beim ersten Besuch, **−10 je weiteren Besuch derselben Kachel**, nicht unter 0 |
| Checkpoint | **10 je besuchtem Checkpoint** |
| Bodenwelle | 5 je Kachel mit Bodenwellen (einmal je Kachel) |
| Rampe | 10 je Rampe (hoch oder runter, ganz in der horizontalen Kachel, ohne Umkippen) |
| Treppe | 10 je Treppe (hoch oder runter) |
| Zuverlässigkeitsbonus | `SVI × 10 + SRD × 10 + SBV × 10 − LoP × 15`, nicht negativ |
| Exit-Bonus (Startkachel, ≥ 5 s still mit Identification Light) | `SVI × 10 + SBV × 10 + SSN × 5 + SRN × 5` |
| Fehlidentifikation | **−5** (Opfer gemeldet außerhalb 15 cm, oder Exit-Vorgang nicht auf der Startkachel), Gesamtpunkte nie unter 0 |

Keine doppelten Belohnungen (5.6.13). Die Wertung der Runde: normalisiert auf den besten Lauf, schlechteste Runde(n) werden gestrichen; Gesamt = 0,6 · Feld + 0,2 · Rubrics (TDP 0,6 / Video 0,2 / Poster 0,2) + 0,2 · Technical Challenge (6.1).

## 7. Was daraus für die Strategie folgt

1. **Schwarze Kacheln verschieben Punkte**: Opfer auf Floating Tiles zählen das Dreifache (15/30 statt 5/10); schwarze Kacheln erzeugen solche Kacheln. Gezielt die Kacheln hinter freistehenden Wänden absuchen.
2. **Blau** ist lohnend (30), aber jede Wiederholung kostet 10; zusammen mit 10 je blau in Zuverlässigkeits- und Exit-Bonus ist **eine blaue Kachel genau einmal besuchen** am besten (30 + 10 + 10 = 50).
3. **Exit-Bonus** kann hoch sein (alle Opfer × 10 + alle blauen × 10 + Treppen/Rampen × 5) und braucht **Identification Light und 5 s still auf der Startkachel**. Ohne Light entfällt er.
4. Ein **LoP** kostet 15 Punkte im Zuverlässigkeitsbonus **und** die Zeit; schwarz betreten ist ein LoP.
5. **Kein Zusatzbonus für Geschwindigkeit**; der Lauf endet beim Exit-Bonus, das Zeitlimit zwingt aber zum rechtzeitigen Heimweg (die Heimzeit wird im Explorer laufend geschätzt).


## Nachtrag 2026-12-01: „navigable space“ geklärt
Forum (Komitee, Wiktor_L): *„The tile is defined as the navigable area for the robot so the wall structures should not be considered for the width.“* → 26–32 cm = Gang, Raster 28–34 cm. Details und Quelle: `drehstrategien.md`. Folge im Code: `TILE_RANGE_CM` = (28, 34).
