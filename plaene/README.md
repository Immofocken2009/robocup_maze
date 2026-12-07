# Pläne und Ziele

Hier liegen **Pläne** (Konzepte mit Stand, Arbeitspaketen und Abnahmekriterien) und die **Ziele** des Projekts. Der Ordner wurde am 2026-12-02 auf Anregung des Projektinhabers
angelegt („einen neuen Ordner, wo Pläne und Ziele hinterlegt werden“). Er ist von `docs/` getrennt: `docs/` beschreibt, **was gilt und was gemessen wurde**; `plaene/` beschreibt,
**was als Nächstes untersucht oder gebaut werden soll** und wer das tun kann.

| Datei / Ordner | Inhalt | Status |
|---|---|---|
| [ziele.md](ziele.md) | Übergeordnete Ziele mit Kennzahlen (woran wir merken, ob wir besser werden) | laufend |
| [kamera_fahrverhalten/](kamera_fahrverhalten/README.md) | Kamera nutzen, um das Fahrverhalten zu verbessern: Festfahren, Verhaken beim Abbiegen, Rutschen, Schrägstand erkennen und beheben; Experimente und Anleitung für eine Session **mit** Kamerazugriff | läuft: Prüfer, Bildauswertung, `SimCamera`, Versuchswerkzeug gebaut und (Stufen S1/S2, `CAM_ASSIST`, Standard 0) in den Fahrcode eingebaut (2026-12-03); Stufe 3 offen, keine echten Bilder ausgewertet, am Roboter nie gelaufen |
| [hindernisse_dosen.md](hindernisse_dosen.md) | Hindernisse (Dosen): Regeln, Geometrie aller Lagen, heutiges Verhalten, Strategien S0–S4 | Analyse 2026-12-07; S0 und S1 (Erkennen, Ausmessen, Karte, Anzeige) gebaut, nur in der Simulation geprüft; Vorbeifahren (S2) verworfen; Messung mit echter Dose offen |

## Regeln für diesen Ordner

1. **Ein Plan = ein Unterordner mit `README.md`.** Der Kopf der README nennt: Stand (Datum), Auftrag (wörtlich), Status (`Entwurf`, `läuft`, `erledigt`, `verworfen`), die Arbeitspakete mit
   Verantwortlichem (welche Art von Session) und Status, offene Entscheidungen des Projektinhabers.
2. **Pläne entscheiden nichts.** Alles, was nach `CLAUDE.md` Regel 3/4 der Projektinhaber entscheidet (Struktur, Algorithmus, Bibliothek, Hardware), steht als **`[ENTSCHEIDUNG]`** mit Optionen und
   einer Empfehlung. Erst die Antwort des Projektinhabers macht daraus eine Umsetzungsentscheidung, die dann in `docs/projekt/` (und bei Regeln in `CLAUDE.md`) steht.
3. **Prototypen sind keine Produktivcode.** Code in `plaene/<plan>/prototypen/` gehört nicht zur Testsuite (`python3 -m tests.parallel`) und wird nur nach Freigabe in `vision/`, `hardware/`
   oder `navigation/` übernommen (dann mit Tests, `pyflakes`, Regel „Nachrechnen bleibt 1:1“). Er hat eigene Tests im selben Ordner.
4. **Ergebnisse gehören ins Git.** Messungen und Auswertungen einer Session stehen als Textdateien in `plaene/<plan>/ergebnisse/` (Vorlage dort), Rohdaten (Aufzeichnungen, Kamerabilder) wie üblich
   verschlüsselt über `media/` (siehe `docs/projekt/programm.md`, „Aufzeichnungen verschlüsselt ins Repo“). Bilder werden nie einzeln ausgewertet, nur als Zahlen oder Kontaktbogen.
5. **Übergabe zwischen Sessions läuft über Dateien**, nicht über Gesprächsverlauf: wer weitermacht, liest zuerst die README des Plans (Status und „nächste Schritte“), dann die Ergebnisse.
   Wer fertig ist, trägt Status und nächste Schritte in der README nach und committet.
6. Neue Pläne bekommen eine Zeile in der Tabelle oben und, wenn sie dauerhaft sind, einen Eintrag in `CLAUDE.md` (Projektstruktur).
