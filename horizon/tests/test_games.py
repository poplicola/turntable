import unittest
from pitch_routes import choose, amount


class PitchSelection(unittest.TestCase):
    def test_specific_games(self):
        for game, premise in [
            ("flightway", "Dive through rings and fly between the floating towers in a plane."),
            ("quest", "A quest with two guides and a monster over four grassy islands."),
            ("depths", "A first person haunted dungeon."),
            ("race", "A speedboat slalom through a freezing fjord."),
            ("slide", "A sliding puzzle in the snow."),
            ("golf", "Haunted miniature golf over nine holes."),
            ("tactics", "A tactical adventure in a canyon."),
            ("flight", "Fly through rings above a floating board with a crow."),
            ("vault", "A vault full of secrets underground in an abandoned garden."),
            ("gallery", "A gallery of five small arcade games on floating islands."),
        ]:
            with self.subTest(premise=premise):
                self.assertEqual(game,choose(premise))

    def test_island_count(self):
        self.assertEqual(amount("A quest with two guides over four grassy islands", "quest"),4)
        self.assertEqual(amount("3 missions", "flightway"),3)

    def test_scenery_is_not_a_genre(self):
        for premise in ["An island with a plane and two guides","A mountain with a snowy slope", "A boat, a plane and a golf ball","A train with a vault", "A port without a speedboat slalom"]:
            self.assertEqual(choose(premise),"island")
