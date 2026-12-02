import unittest

import config
from navigation.maze_map import Dir, TileType, step
from simulation.maze_generator import generate
from simulation.sim_robot import SimWorld, list_real_mazes


def world_for(seed: int, width=8, height=7, **kwargs) -> SimWorld:
    return SimWorld.from_dict(generate(width, height, seed=seed, **kwargs)[0])


class GeneratorTest(unittest.TestCase):
    def test_same_seed_same_maze(self):
        self.assertEqual(generate(8, 7, seed=5)[0], generate(8, 7, seed=5)[0])
        self.assertNotEqual(generate(8, 7, seed=5)[0], generate(8, 7, seed=6)[0])

    def test_counts(self):
        for seed in range(20):
            data, warnings = generate(8, 7, black=2, blue=3, silver=2, zones=1, seed=seed)
            floors = [t["floor"] for t in data["tiles"]]
            with self.subTest(seed=seed):
                self.assertEqual(warnings, [])
                self.assertEqual(floors.count("black"), 2)
                self.assertEqual(floors.count("blue"), 3)
                self.assertEqual(floors.count("silver"), 2)
                self.assertEqual(floors.count("red"), 1)

    def test_everything_reachable_except_black(self):
        for w, h in config.FIELD_SIZES_2026:
            for seed in range(10):
                world = world_for(seed, w, h, black=3, zones=2)
                not_black = {p for p, k in world.tiles.items() if k is not TileType.BLACK}
                with self.subTest(size=(w, h), seed=seed):
                    self.assertEqual(world.reachable_tiles(), not_black)
                    self.assertIsNot(world.tiles[world.start], TileType.BLACK)

    def test_dangerous_zone_only_through_red_tile(self):
        for seed in range(20):
            world = world_for(seed, zones=1)
            red = next(p for p, k in world.tiles.items() if k is TileType.RED)
            outside = world.reachable_tiles(frozenset({TileType.BLACK, TileType.RED}))
            zone = world.reachable_tiles() - outside
            with self.subTest(seed=seed):
                self.assertIn(red, zone)
                self.assertNotIn(world.start, zone)
                self.assertGreaterEqual(len(zone), 4)
                # Von außen führt genau eine offene Verbindung in die Zone: zur roten Kachel
                doors = [(p, d) for p in outside for d in Dir
                         if not world.wall(p, d) and step(p, d) in zone]
                self.assertEqual(len(doors), 1)
                self.assertEqual(step(*doors[0]), red)

    def test_floating_tiles_occur(self):
        with_floating = sum(
            1 for seed in range(30)
            if world_for(seed, 9, 8).reachable_tiles() - world_for(seed, 9, 8).linear_tiles())
        self.assertGreater(with_floating, 10)

    def test_too_small_field_warns(self):
        data, warnings = generate(2, 2, black=5, zones=1, seed=1)
        self.assertTrue(warnings)
        SimWorld.from_dict(data)   # trotzdem gültig


class DifficultyTest(unittest.TestCase):
    """Schwerere Labyrinthe müssen weiter regelkonform sein (lösbar, Gefahrenzone ummauert, Start nicht darin)."""

    def test_levels_are_legal(self):
        for difficulty in (1, 2):
            for w, h in config.FIELD_SIZES_2026:
                for seed in range(6):
                    data, warnings = generate(w, h, seed=seed, difficulty=difficulty)
                    world = SimWorld.from_dict(data)
                    not_black = {p for p, k in world.tiles.items() if k is not TileType.BLACK}
                    with self.subTest(difficulty=difficulty, size=(w, h), seed=seed):
                        self.assertEqual(world.reachable_tiles(), not_black)
                        self.assertIsNot(world.tiles[world.start], TileType.BLACK)
                        self.assertEqual(data["params"]["difficulty"], difficulty)
                        reds = [p for p, k in world.tiles.items() if k is TileType.RED]
                        outside = world.reachable_tiles(frozenset({TileType.BLACK, TileType.RED}))
                        zone = world.reachable_tiles() - outside
                        self.assertGreaterEqual(len(reds), 1)
                        self.assertNotIn(world.start, zone)
                        for red in reds:
                            doors = [(p, d) for p in outside for d in Dir
                                     if not world.wall(p, d) and step(p, d) == red]
                            self.assertEqual(len(doors), 1)        # nur über die rote Kachel

    def test_deterministic_and_different_from_normal(self):
        self.assertEqual(generate(8, 7, seed=4, difficulty=2)[0], generate(8, 7, seed=4, difficulty=2)[0])
        self.assertNotEqual(generate(8, 7, seed=4, difficulty=2)[0]["tiles"], generate(8, 7, seed=4)[0]["tiles"])

    def test_harder_has_more_dead_ends(self):
        def dead_ends(difficulty):
            total = 0
            for seed in range(25):
                world = world_for(seed, 8, 7, difficulty=difficulty)
                reach = world.reachable_tiles()
                total += sum(1 for p in reach if sum(1 for d in Dir if not world.wall(p, d) and step(p, d) in reach) == 1)
            return total / 25
        self.assertGreater(dead_ends(2), dead_ends(0))

    def test_more_black_than_official_is_kept(self):
        # Wer ausdrücklich mehr als 3 schwarze Kacheln will, bekommt sie auch in den schweren Stufen (vorher wurden bei
        # „extrem“ aus 4 gewünschten 3)
        for difficulty in (0, 1, 2):
            data, _ = generate(9, 8, black=4, zones=0, seed=3, difficulty=difficulty)
            self.assertEqual(data["params"]["black"], 4, difficulty)

    def test_black_tiles_stay_within_official_range(self):
        for seed in range(15):
            for difficulty in (1, 2):
                data, _ = generate(8, 7, black=2, seed=seed, difficulty=difficulty)
                self.assertLessEqual([t["floor"] for t in data["tiles"]].count("black"), 3)

    def test_extreme_is_roughly_mirror_symmetric(self):
        def similarity(data):
            world = SimWorld.from_dict(data)
            w, h = data["width"], data["height"]
            same = total = 0
            for x in range(w // 2):
                for y in range(h):
                    for d in (Dir.N, Dir.S):
                        mirror = (w - 1 - x, y)
                        if (x, y) in world.tiles and mirror in world.tiles:
                            total += 1
                            same += world.wall((x, y), d) == world.wall(mirror, d)
            return same / total
        extreme = sum(similarity(generate(8, 7, seed=s, difficulty=2)[0]) for s in range(15)) / 15
        normal = sum(similarity(generate(8, 7, seed=s)[0]) for s in range(15)) / 15
        self.assertGreater(extreme, normal + 0.05)


class RealFieldsTest(unittest.TestCase):
    """Die echten Wettkampffelder 2023-2026 (simulation/mazes/real/) sind gültig und vollständig erkundbar."""

    def test_real_fields_load_and_have_special_tiles(self):
        fields = list_real_mazes()
        self.assertGreaterEqual(len(fields), 30)
        for item in fields:
            world = SimWorld.load(item["id"])
            with self.subTest(field=item["id"]):
                self.assertGreaterEqual(len(world.reachable_tiles()), 20)
                self.assertIn(TileType.SILVER, set(world.tiles.values()))
                self.assertIsNot(world.tiles[world.start], TileType.BLACK)

    def test_real_field_labels_unique(self):
        labels = [m["label"] for m in list_real_mazes()]
        ids = [m["id"] for m in list_real_mazes()]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertTrue(all(labels))


if __name__ == "__main__":
    unittest.main()
