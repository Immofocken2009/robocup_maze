# Ziele des Projekts (Stand 2026-12-02)

Übergeordnete Ziele für den Roboter (RoboCup Junior Rescue Maze 2027, 8 Minuten, Erkunden ohne Opfer/Rampen in der aktuellen Phase), mit **Kennzahlen**, damit ein Plan sagen kann, was er
besser macht. Zahlen sind Stand der Doku; „Sim“ = Fahrphysik-Simulation mit dem echten Fahrcode, „echt“ = Läufe auf dem Roboter (bisher 3 ausgewertete Läufe vom 2026-12-01 und einzelne
frühere). Quellen: `docs/projekt/`, `docs/perfekter_lauf.md`.

| Nr | Ziel | Kennzahl (heute) | Wo anpacken |
|---|---|---|---|
| Z1 | **Die ganze erreichbare Karte erkunden und sicher heimkehren** | Sim: gespeicherte Labyrinthe 12/12 fertig, „gross“ 12/12 (mit Gyro); echt: 18 Kacheln in 132 s und 157 s, beide „fertig“ | Erkundung, Fahrcode |
| Z2 | **Keine Zeit verschwenden** | Sim: ungenutzte Zeit am Ende Median 23 s von 480 s; echt: Standzeit je Kachel 0,33 s, Drehung 2,15 s, Fahrt 3,0–3,5 s | Zeitrechnung (erledigt, 2026-12-02), Tempo, weniger Anhalten |
| Z3 | **Kein Festfahren, kein Lack of Progress** | LoP kostet −15 Punkte; echt: Rückzüge 2 im Lauf 15:10 (beide gelöst), Sim: „Rutscht“/„Schleift“ selten | **Plan Kamera/Fahrverhalten** |
| Z4 | **Position und Karte stimmen** | Sim: 0 Kartenwidersprüche bei den Standard-Labyrinthen; echt: Lauf 15:13 verlor die Orientierung (Position um eine Kachel verrutscht), seitdem Wandmuster-Abgleich (nur Sim geprüft) | Fahrcode, Kamera (Naht-/Wandfuß-Zähler) |
| Z5 | **Ausfälle einzelner Teile dürfen nichts kaskadieren** | alle Sensoren, Motoren, Kamera starten sich einzeln neu; einzelner Ultraschallausfall wird erkannt; vorderer Ultraschall tot ist nicht gelöst (0/4) | Ausfallsicherheit, **Kamera als zweiter Sinn** |
| Z6 | **Regelkonform und erklärbar** | Regelwerk 2027 Final, generative KI offenlegen (1.4.6), jede Funktion erklärbar | `docs/nicht_erlaubt_aktuell.md` |
| Z7 | **Spätere Aufgaben vorbereiten**: Bodenwellen (≤ 1 cm), Brücken, Hindernisse (≥ 15 cm), Rampen/Treppen, Opfer | nichts gebaut; Kamera ist das vorgesehene Mittel für Bodenwellen und Brücken (Vorgabe 2026-12-01) | **Plan Kamera/Fahrverhalten** (Boden-Vorausschau) |

## Wie ein Plan an ein Ziel anknüpft

Jeder Plan nennt am Anfang, **welches Ziel** er verbessert und **mit welcher Kennzahl** er das belegt (vorher/nachher, gleiche Seeds in der Simulation, bei echten Läufen mindestens
die Zahl der Läufe und der Ereignisse dazuschreiben). Ein Plan gilt erst als erledigt, wenn die Kennzahl gemessen und in `ergebnisse/` oder `docs/projekt/` festgehalten ist.
