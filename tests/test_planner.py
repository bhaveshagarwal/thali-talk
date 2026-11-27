import unittest

from app.planner import RECIPES, interpret, recipe_card


class PlannerTests(unittest.TestCase):
    def test_paneer_and_spinach(self):
        turn = interpret("Dinner for two. We have paneer and palak. No onion or garlic.")
        self.assertEqual(turn["kind"], "options")
        self.assertEqual(turn["servings"], 2)
        self.assertEqual(turn["pantry"], ["paneer", "spinach"])
        self.assertEqual(turn["excluded"], ["garlic", "onion"])
        self.assertEqual([o["id"] for o in turn["options"]],
                         ["palak-bhurji", "palak-paneer-besan", "palak-paneer"])

    def test_second_request_and_scaled_recipe(self):
        turn = interpret("Dinner for four. We have potatoes and chickpeas. No garlic.")
        self.assertEqual(turn["options"][0]["id"], "chana-aloo")
        card = recipe_card(turn["options"][0]["id"], turn["servings"])
        chickpeas = next(i for i in card["ingredients"] if i["name"] == "chickpeas")
        self.assertEqual(chickpeas["grams"], 440)
        self.assertIn("cooked", chickpeas["prep"])

    def test_hinglish_and_devanagari_aliases(self):
        for text in (
            "Aaj paneer aur palak. Bina pyaaz aur lehsun.",
            "दो लोगों के लिए पनीर और पालक। बिना प्याज और लहसुन।",
            "We have paneer and palak, pyaaz aur lehsun mat daalna.",
        ):
            with self.subTest(text=text):
                turn = interpret(text)
                self.assertEqual(turn["excluded"], ["garlic", "onion"])
                self.assertEqual(turn["pantry"], ["paneer", "spinach"])

    def test_exclusions_are_strict(self):
        turn = interpret("I have spinach and lentils, no garlic.")
        candidates = {r["id"]: r for r in RECIPES}
        self.assertTrue(turn["options"])
        self.assertTrue(all("garlic" not in candidates[o["id"]]["ingredients"] for o in turn["options"]))
        self.assertEqual(interpret("I have yogurt. No rice.")["kind"], "no_matches")

    def test_unhandled_restrictions_require_clarification(self):
        cases = [
            "I have paneer. No peanut or garlic.",
            "Dinner for one using paneer. No.",
            "We have paneer. My guest is allergic to dairy.",
            "An Ekadashi dinner with potatoes.",
            "Dinner for zero. We have chickpeas.",
            "Dinner for 10. We have potatoes.",
            "Dinner for two people or four people. We have paneer.",
            "Dinner tonight",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(interpret(text)["kind"], "clarify")

    def test_whisper_hinglish_punctuation(self):
        turn = interpret("Today, for dinner, I have paneer & paalak, without onion & garlic.")
        self.assertEqual(turn["kind"], "options")
        self.assertEqual(turn["excluded"], ["garlic", "onion"])

    def test_chained_exclusions(self):
        turn = interpret("I have paneer and palak, skip onion and garlic, and also no tomato")
        self.assertEqual(turn["kind"], "options")
        self.assertEqual(turn["excluded"], ["garlic", "onion", "tomato"])
        self.assertEqual(interpret("Paneer, skip peanuts and also no tomato")["kind"], "clarify")

    def test_fractional_servings_need_clarification(self):
        for text in ("1.5 servings paneer", "Dinner for 1.5 with paneer", "पनीर १.५ लोगों के लिए"):
            with self.subTest(text=text):
                self.assertIn("whole serving count", interpret(text)["message"])

    def test_named_recipe_nutrition(self):
        self.assertEqual(interpret("How many calories in Palak Paneer?"),
                         {"kind": "nutrition", "recipe_id": "palak-paneer"})
        self.assertEqual(interpret("What is the protein in Palak Paneer Bhurji?"),
                         {"kind": "nutrition", "recipe_id": "palak-bhurji"})
        self.assertEqual(interpret("Palak Paneer calories"),
                         {"kind": "nutrition", "recipe_id": "palak-paneer"})
        self.assertEqual(interpret("What can I cook with palak paneer ingredients and more protein?")["kind"], "options")
        self.assertEqual(interpret("I have paneer and palak and want more protein")["kind"], "options")

    def test_ingredient_grams_preserve_fractional_amounts(self):
        two = recipe_card("palak-paneer-besan", 2)
        self.assertIsInstance(two["ingredients"][0]["grams"], int)
        one = recipe_card("palak-paneer-besan", 1)
        self.assertTrue(any(i["grams"] % 1 for i in one["ingredients"]))

    def test_nutrition_totals_scale_and_match_suggestions(self):
        turn = interpret("Dinner for four. We have paneer and palak. No onion or garlic.")
        item = turn["options"][1]
        card = recipe_card(item["id"], 4)
        two = recipe_card(item["id"], 2)
        self.assertEqual(item["nutrition"], card["nutrition"])
        self.assertEqual(two["nutrition"]["kcal_per_serving"], card["nutrition"]["kcal_per_serving"])
        self.assertAlmostEqual(two["nutrition"]["kcal_total"] * 2, card["nutrition"]["kcal_total"], delta=1)
        self.assertGreater(card["nutrition"]["protein_g_per_serving"], 0)
        self.assertEqual(interpret("What will be the total calorie count of this dish?"), {"kind": "nutrition"})

    def test_outside_catalog_explains_limit(self):
        for text in ("I have cornflakes", "okay, something gibberish"):
            turn = interpret(text)
            self.assertEqual(turn["kind"], "clarify")
            self.assertIn("recipe list is small", turn["message"])

    def test_selection_and_reset(self):
        for text in ("Option two.", "doosra option", "ऑप्शन दो", "I choose option 2", "2"):
            self.assertEqual(interpret(text), {"kind": "choice", "number": 2})
        self.assertEqual(interpret("option 4"), {"kind": "choice", "number": 4})
        self.assertEqual(interpret("start over"), {"kind": "reset"})
        self.assertIsNone(recipe_card("missing", 2))
        self.assertIsNone(recipe_card("palak-paneer", 0))


if __name__ == "__main__":
    unittest.main()
