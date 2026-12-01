# Difficulty features of RCJ Rescue Maze fields and rule-legal bounds for a hard-maze generator

Scope note: searches (about 8 tool calls) found NO team description papers, forum threads, or committee notes that name specific layout features as failure causes, and no published difficulty metric. The "documented" material is therefore the rules text, the 2026 forum rule-change thread, and the rescue.rcj.cloud field table. Everything about which layouts hurt robots is marked as inference. Reading source texts: the 2027 draft PDF and the 2026/2025 final PDFs were text-extracted locally and quoted from.

## What layout features cause failures or lost time (TDPs, forums, committee notes)

### Takeaway
No source found attributes failures to named layout patterns (dead-end chains, mirror symmetry, black tiles by walls, etc.). The only documented difficulty levers are in the rules (floating-tile scoring, black tiles as virtual walls, foyers, per-run wall changes). Every specific failure pattern below is inference from the rules and from our own run logs.

### Cited Findings
- The task is to explore as much of the maze as possible, not to find the fastest path; dead-end handling and coverage are central. Black floor must be avoided. — [RCJ Rescue Maze page](https://junior.robocup.org/rcj-rescue-maze/)
- Pathways "may open into foyers more expansive than the pathways" (foyers are explicitly legal). — [2027 draft, 3.3.4](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf); same text in [2026 final, 3.3.4](https://junior.robocup.org/wp-content/uploads/2026/02/RCJRescueMaze2026-final.pdf)
- Organisers state the intent behind per-run wall changes: "to prevent teams from pre-mapping the layout of the fields. Organizers will do their best not to change the maze's length or difficulty." — [2027 draft, 3.3.6](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf)
- Floating tiles (tiles not leading to start by consistently following the leftmost/rightmost wall) score triple: smiley victims 15 vs 5, cognitive targets 30 vs 10. This is the organisers' own marker of "hard to reach" (wall followers cannot reach them). — [2027 draft, 5.6.2](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf)
- Black tiles count as virtual walls when deciding linear vs floating, so moving black tiles changes which tiles are floating; the field designer must keep this in mind and may change black tiles by dice roll "to keep the maximum score consistent". — [2027 draft, 3.3.2 and note after 5.6.2](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf)
- Real 2026 practice fields (RoboCup2026) range in the tile counts of black/red/blue/checkpoint; field #05 has 1 checkpoint, 1 black, 6 blue; #01 and #03 have 3 black, 2 red, 3 checkpoints. No difficulty text is given. — [rescue.rcj.cloud 2026 practice](https://rescue.rcj.cloud/events/2026/RoboCup2026/maze/practice)
- Beginner material names turn calibration as the key wall-following issue and describes simple wall following as the basic approach (weak against floating tiles). — [RCJA/NSW resources](https://sites.google.com/education.nsw.gov.au/robocup-links/rescue-maze) (search snippet only, page not read in full)

### Inferences
- Floating tiles/islands defeat wall following, so a generator that raises the floating-tile share defeats the simplest strategies. (Basis: scoring rule above.)
- Black tiles placed so that they turn a through-corridor into a long dead end, or cut a loop into a tree, change linear/floating status and force an explorer to revisit. (Basis: virtual-wall rule.)
- Repeated or mirror-symmetric sections and loops hurt dead-reckoning and map matching. Evidence from our own robot, not from the community: run 15:13 on 2026-11-18 failed because the sensors showed a mirrored wall pattern on a revisited tile (see /home/immo/robocup/CLAUDE.md, "Befund Debug-Lauf"). Per-run wall changes (3.3.6) mean maps cannot be reused, which makes loop closure the only correction.
- Long featureless corridors let drift accumulate (our measured drift ~4% / 10 deg per 98.5 cm) and narrow gaps next to foyers lose the side wall references that the wall-centering steering depends on (our steering code falls back to encoder/gyro when a side wall disappears). Both are plausible high-yield difficulty features but undocumented externally.
- Blue tiles in dead ends or in corridors that must be crossed repeatedly cost 5 s per crossing and, under 2026/2027 scoring, lose 10 points per revisit; I found no source stating organisers intentionally do this.

### Gaps
- No TDP, GitHub repo, forum thread or committee note found that lists failure causes by layout. The forum search tool returned only the rule-changes thread; the forum index was not browsable.
- No information on wall changes between rounds beyond the rule text (how many walls, how often).
- Not checked: individual team TDPs on rescue.rcj.cloud, Erebus (simulation) docs, RoboCup 2024/2025 field tables.

## Numbers real fields and the rules give

### Takeaway
Official practice fields (RoboCup2026) are 4x12 to 9x8 with 44 tiles (one with 50, 3 levels), 1-4 checkpoints, 1-3 black, 1-2 red, 2-6 blue. The rules text itself gives no counts of tiles or special tiles; those come from field designs.

### Cited Findings
Table from [rescue.rcj.cloud 2026 practice fields](https://rescue.rcj.cloud/events/2026/RoboCup2026/maze/practice) (size, tiles, levels, checkpoints/black/red/blue):
- #01 8x7, 44, 2 levels, 3/3/2/2
- #02 8x7, 44, 2, 3/2/1/2
- #03 8x7, 44, 2, 3/3/2/2
- #04 8x8, 44, 2, 4/2/2/3
- #05 9x8, 44, 2, 1/1/1/6
- #06 7x8, 50, 3, 2/1/2/2
- #07 7x8, 44, 2, 2/2/1/2
- #08 4x12, 44, 2, 2/1/2/2
- Derived ranges over these 8 fields: checkpoints 1-4, black 1-3, red 1-2, blue 2-6; tile count 44 (7 of 8) or 50; levels 2 (7 of 8) or 3. Note "tiles" is the page's count (apparently including all levels, since 8x7 = 56 grid cells but 44 tiles; interpretation uncertain).
- Speed bumps 0-5 per field, steps 0-2 (same page). Not relevant to a flat-maze generator but shows ramps/levels are always present in official fields.
- The page's cognitive-victim sub-counts do not add up to totals for several fields (tool-side observation); treat victim figures as unreliable.
- Dangerous zone: marked by a red entrance tile, completely surrounded by walls; no size given in the rules. — [2027 draft, 3.5](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf)
- Dimension rules: 2026 final says tile 30 x 30 cm, walls at least 15 cm high and 30 cm long on tile edges, path between opposite walls 28 cm. — [2026 final, 3.1, 3.3.3](https://junior.robocup.org/wp-content/uploads/2026/02/RCJRescueMaze2026-final.pdf). Committee on the forum: tile size still 30 x 30 cm; the 28 cm figure has a +-10% tolerance (a commenter notes this gives 25.2-30.8 cm; not clarified). — [forum thread](https://junior.forum.robocup.org/t/2026-rcj-rescue-maze-rule-changes/5010)
- **2027 draft changes this**: "A Tile is a space of 28 cm x 28 cm"; walls at least 12.5 cm high, the length of a Tile, mounted on tile edges. — [2027 draft, 3.1 and change list](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf). Our robot code assumes 30 cm tiles (`TILE_SIZE_CM`); this matters for the real robot, not for graph generation.

### Inferences
- The generator can use the official practice-field table as "realistic" presets: e.g. 8x7 with 2-3 black, 2-3 blue, 2-3 checkpoints, 1-2 red. A "hard" setting can sit at the top of each range (3 black, 6 blue as in #05, but 1 checkpoint as in #05).
- The 44-tile figure suggests designers limit the flat footprint; the exact share of floating tiles, dead ends, longest corridor and foyer size are NOT published.

### Gaps
- No published numbers for floating-tile share, number of dead ends, longest corridor length, foyer size, or dangerous zone dimensions. The rules specify only constraints, not statistics. Older fields (2023-2025 events) were not examined. The 2027 draft's section on field counts, if any, was not found in the extracted text (searched: "foyer", "dangerous", "floating").

## Constraints a legal maze must satisfy (2027 draft, with 2026 final as comparison)

### Takeaway
Legal = tile-length walls on tile edges, 28 cm paths, dangerous zone (red entrance, fully walled, not blocking, start outside), black/blue/red/silver tile positions randomised at run time and checked 'solvable' by the referee, walls changeable per run, victims never on walls facing special tiles.

### Cited Findings
All from [2027 draft](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf) unless noted (same wording in the [2026 final](https://junior.robocup.org/wp-content/uploads/2026/02/RCJRescueMaze2026-final.pdf) except where flagged):
- 3.1.2-3: tile 28 x 28 cm; walls at least 12.5 cm high, tile length, on tile edges. (2026 final: 30 x 30, 15 cm.)
- 3.3.1-2: linear vs floating tiles; black tiles act as virtual walls for this classification.
- 3.3.3: path between two opposite walls 28 cm wide. 3.3.4: pathways may open into foyers.
- 3.3.5: the start tile can be anywhere in the field.
- 3.3.6: walls may be removed, added or changed just before a scoring run; organisers try not to change length or difficulty.
- 3.2.3-6: black = hole, silver = checkpoint, blue = stop 5 consecutive seconds before visiting another tile (else Lack of Progress), red = entrance to the dangerous zone.
- 3.5.2-3, 3.5.8: dangerous zone marked by a red tile at the entrance, completely surrounded by walls, the rest of the field can be completed without entering it, start tile not inside.
- 5.3.7: before a scoring run the referee rolls a standard 6-sided dice "or another method of randomization set by the organizers" to determine the location of the black, blue, red and silver tiles; positions are hidden until the team is ready; "Referees will ensure the combination of black tile placements in a field layout is 'solvable' before a robot begins a scoring run." Same text in the [2025 final](https://junior.robocup.org/wp-content/uploads/2025/02/RCJRescueMaze2025-final-1.pdf) and 2026 final.
- 5.3.8: before a run the referee can change any walls. 5.3.11: coloured tiles are actually placed by the referee after the robot starts moving.
- 3.6.3: organisers never place victims on walls facing black/silver/blue/red tiles, tiles with obstacles/speed bumps/stairs, or ramps.
- 3.2.2: coloured tiles are fixed by organisers, but teams should expect slight movement.
- 5.5: Lack of Progress when black tile is visited (more than half the robot on it), blue left early, etc.; the robot returns to the last visited checkpoint or start. 5.4.4 defines "visited".
- Wall-end supports (pillars, profiles) count as part of walls (3.1.4); this matters for the Ultrasonic cone behaviour near wall ends (inference).

### Inferences
- "Solvable" is not defined in the text found; the natural reading is that every non-black tile stays reachable from start without crossing black (our generator already enforces this). Whether "solvable" also requires that tiles beyond a blue/silver tile remain reachable is not stated.
- Dangerous zone "does not block the path for completing the entire map" implies the zone is a dead-end pocket with exactly one entrance (red tile) and cannot lie on the only path to other tiles. Its interior may have any layout; the tiles inside are not red except the entrance.
- Because dice choose black/blue/red/silver locations per run, a fair generator should produce a wall layout plus a set of candidate special-tile positions and sample them, rather than one fixed assignment.

### Gaps
- No explicit rule on minimum distance of black tiles from start or walls; none found. No rule that black tiles must not be in dead ends or corridors (they may make tiles unreachable only if 'solvable' is violated).
- Maximum dangerous-zone size not specified.

## Published community metrics or heuristics for maze difficulty

### Takeaway
None found for Rescue Maze. Only the organisers' implicit metric (floating vs linear tile, scoring x3) exists.

### Cited Findings
- Floating-tile scoring (x3 for victims) is the only official difficulty weighting. — [2027 draft, 5.6.2](https://junior.robocup.org/wp-content/uploads/2026/09/RCJRescueMaze2027-draft.pdf)
- Organisers say wall changes should not alter "length or difficulty" but give no measure. — same draft, 3.3.6
- Related but non-RCJ: flood-fill and Micromouse literature exist for solving mazes, not for rating difficulty. — [UCI Micromouse flood fill](https://ieee.ics.uci.edu/micromouse/floodfill.html) (snippet only)

### Inferences
- Reasonable computable proxies (none published, our design): number of decision points (tiles with 3+ openings), dead-end count and depth, cycle count (E - V + 1 of the open-edge graph), floating-tile share (BFS from start with leftmost-wall rule, black as walls), longest straight corridor, share of tiles without side walls (foyer area), number of special-tile revisit forced crossings, repeated local wall patterns (aliasing score), tour length of a full-exploration route.

### Gaps
- No academic or thesis-style RCJ Rescue Maze difficulty metrics found.

## Generator difficulty knobs (suggested ranges; bounding rule)

Ranges are the generator's own proposals, anchored on the 2026 practice-field table where possible. Flat single-level fields only.

1. **Field size**: 4x12 up to 9x8 (about 32-72 cells; official 8x7, 8x8, 9x8, 7x8, 4x12). Bound: no size rule found; practice fields at rescue.rcj.cloud.
2. **Black tile count**: 1-3 (hard end 3). Bound: practice fields; 'solvable' requirement 5.3.7; black counts as virtual wall 3.3.2.
3. **Blue tile count**: 2-6 (hard end 5-6). Bound: practice fields (#05 has 6); 5 s stop rule 3.2.5.
4. **Silver/checkpoint count**: 1-4; harder = fewer (1-2) and far from start. Bound: practice fields.
5. **Dangerous zone**: 1-2 zones (red entrance), fully walled, single entrance, start outside, never on the only path. Bound: 3.5.2-3.5.8.
6. **Floating-tile share** (after black tiles as virtual walls): 0-40% of tiles (hard 25-40%). Bound: 3.3.1-3.3.2; no published share.
7. **Dead-end count and depth**: 2-10 dead ends, chains of 2-4 tiles for hard. Bound: none (any layout with 28 cm paths is legal); keep every tile reachable (5.3.7).
8. **Loop count (cycles)**: 0-6 independent cycles; hard = several similar loops of equal length (odometry ambiguity). Bound: none; solvability only.
9. **Foyer area**: 0-30% of cells with no wall within one tile of the path; hard = narrow 1-tile corridor entering a foyer of 3x3 or more. Bound: 3.3.4 allows foyers.
10. **Longest straight corridor**: 3-9 tiles (limited by field size). Bound: field size.
11. **Pattern repetition / symmetry**: 0-100% share of mirrored or repeated local wall patterns. Bound: none; walls tile-length on tile edges (3.1.3).
12. **Special-tile placement style**: black next to walls or at corridor entries (turns corridors into virtual dead ends), blue in dead ends or on the only corridor, silver far from start; sampled by dice per run (5.3.7). Bound: 5.3.7 solvable; 3.6.3 (victims never on walls facing special tiles; not needed for flat generator without victims).

Generator checks to apply after each draw (all derive from rules above): all non-black tiles reachable from start without black; dangerous-zone interior reachable only through the red tile and not needed for connectivity; start tile outside zone; wall segments only on tile edges; path width constant (28 cm). Consider emitting a seed plus a per-run "wall change" variant (3.3.6) that keeps path length similar.

## Source reliability note
Primary sources only for rule statements (official PDFs). The rescue.rcj.cloud table is organiser-hosted but its victim sub-counts are internally inconsistent. Search-engine snippets were used for the RCJA/NSW resource and UCI Micromouse links and were not read in full.
