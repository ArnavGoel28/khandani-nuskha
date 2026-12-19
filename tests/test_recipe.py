import sys, unittest, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

from recipe import finale_pick, check_steps, complete_ingredients, tidy_ingredients, caption_confirmed, is_amount_caption, parse_json, amount_fact, state_fact, numbers_in, check_recipe, look_prompt

CUE = {"phrase": "थोड़ा सा", "kind": "amount", "start": 42.0, "end": 42.6, "look": [40, 44.6]}


class Parse(unittest.TestCase):
    def test_fenced_and_prose(self):
        self.assertEqual(parse_json('Sure!\n```json\n{"a": 1}\n```'), {"a": 1})
        self.assertIsNone(parse_json("no json here"))
        self.assertIsNone(parse_json("{broken"))


class Facts(unittest.TestCase):
    def test_amount_quantity_from_table_not_model(self):
        f = amount_fact(CUE, {"vessel": "tablespoon", "fill": "level", "count": 1,
                              "ingredient": "ghee", "confidence": "high", "seen": "a spoon of ghee"})
        self.assertEqual(f["estimate"]["label"], "about 2.4–3.2 tsp")
        self.assertEqual(f["ingredient"], "ghee")

    def test_caption_on_screen_wins(self):
        f = amount_fact(CUE, {"vessel": "ladle", "fill": "full", "count": 3, "ingredient": "mustard oil",
                              "caption": "2 Laddle Mustard Oil", "confidence": "high"})
        self.assertEqual(f["caption"], "2 Laddle Mustard Oil")
        self.assertIsNone(f["estimate"])
        r, problems = check_recipe({"ingredients": [{"name": "mustard oil", "amount": "2 ladles", "source": "shown"}]}, "", [f])
        self.assertEqual(problems, [])

    def test_caption_without_amount_is_ignored(self):
        f = amount_fact({**CUE, "phrase": "इतना"}, {"vessel": "ladle", "fill": "full", "count": 1, "caption": "Shahi Paneer"})
        self.assertNotIn("caption", f)
        self.assertIsNotNone(f["estimate"])

    def test_timer_is_not_an_amount(self):
        self.assertFalse(is_amount_caption("5 Minutes"))
        self.assertFalse(is_amount_caption("Shahi Paneer"))
        self.assertTrue(is_amount_caption("1 tsp Sugar"))
        f = amount_fact(CUE, {"vessel": "teaspoon", "fill": "level", "count": 1, "caption": "5 Minutes"})
        self.assertNotIn("caption", f)

    def test_invented_caption_is_not_confirmed(self):
        self.assertTrue(caption_confirmed("2 Laddle Mustard Oil", "2 Laddle Mustard Oil"))
        self.assertFalse(caption_confirmed("1 Laddle Tomatoes", "NONE"))
        self.assertFalse(caption_confirmed("1 Laddle Tomatoes", "3 Onions"))

    def test_a_little_beats_a_ladle_seen_in_frames(self):
        cue = {**CUE, "phrase": "थोड़ा सा"}
        f = amount_fact(cue, {"vessel": "ladle", "fill": "full", "count": 1, "ingredient": "ghee", "confidence": "high"})
        self.assertIsNone(f["estimate"])
        self.assertIn("a little", f["note"])
        f = amount_fact(cue, {"vessel": "tablespoon", "fill": "level", "count": 1, "ingredient": "ghee"})
        self.assertIsNotNone(f["estimate"])                     # a spoonful fits "a little"
        f = amount_fact(cue, {"vessel": "ladle", "fill": "full", "count": 2, "caption": "2 Laddle Mustard Oil"})
        self.assertEqual(f["caption"], "2 Laddle Mustard Oil")  # a confirmed caption still wins

    def test_liquid_is_never_heaped(self):
        f = amount_fact({**CUE, "phrase": "इतना"}, {"vessel": "ladle", "fill": "heaped", "count": 1, "ingredient": "Ghee"})
        self.assertEqual((f["estimate"]["low"], f["estimate"]["high"]), (40.0, 70.0))

    def test_amount_bad_model_output_is_unknown(self):
        f = amount_fact(CUE, {"vessel": "bucket", "fill": "lots", "count": "two", "confidence": "sure"})
        self.assertIsNone(f["estimate"])
        self.assertEqual(f["confidence"], "low")
        self.assertIsNone(amount_fact(CUE, None)["estimate"])

    def test_state_keeps_measured_colours(self):
        f = state_fact({**CUE, "kind": "state"}, {"to": "x" * 200, "confidence": "medium"}, [[200, 90, 30]])
        self.assertEqual(f["colours"], [[200, 90, 30]])
        self.assertEqual(len(f["to"]), 80)

    def test_prompt_lists_allowed_values(self):
        self.assertIn("tablespoon", look_prompt("थोड़ा सा घी", 3))


class Numbers(unittest.TestCase):
    def test_digits_and_words(self):
        self.assertEqual(numbers_in("15-20 cashews, 1.5 kg"), {15.0, 20.0, 1.5})
        self.assertEqual(numbers_in("एक कप दूध"), {1.0})
        self.assertEqual(numbers_in("डेढ़ किलो"), {1.5})

    def test_check_flags_invented_amounts(self):
        said = "कढ़ाई में चार टेबल स्पून घी डाल दे 250 ग्राम मावा एक कप दूध"
        facts = [{"ingredient": "salt", "estimate": {"low": 12, "high": 16, "label": "about 2.4–3.2 tsp"}}]
        recipe = {"ingredients": [
            {"name": "ghee", "amount": "4 tbsp", "quote": "चार टेबल स्पून घी डाल दे"},
            {"name": "mawa", "amount": "250 g", "quote": "डाल दे 250 ग्राम मावा"},
            {"name": "milk", "amount": "1 cup", "quote": "250 ग्राम मावा एक कप दूध"},
            {"name": "salt", "amount": "about 2.4–3.2 tsp"},
            {"name": "sugar", "amount": "300 g"},           # in her description, not her words
            {"name": "dry fruits", "amount": "as the cook judges it"}]}
        out, problems = check_recipe(recipe, said, facts)
        verified = {i["name"]: i["verified"] for i in out["ingredients"]}
        self.assertEqual(verified, {"ghee": True, "mawa": True, "milk": True, "salt": True,
                                    "sugar": False, "dry fruits": True})
        self.assertEqual(out["ingredients"][4]["source"], "unverified")
        self.assertEqual(len(problems), 1)


class Steps(unittest.TestCase):
    SAID = "388: जली हुई दाल चीनी को आप उस कटोरी में रखना और उसके ऊपर घी\n392: डाल देना थोड़ा सा और इसको ढक कर 5 मिनट तक स्मोक करना"

    def test_step_without_the_cooks_words_is_dropped(self):
        r = {"steps": [{"text": "Put the burnt cinnamon in a katori and pour a little ghee on it.",
                        "quote": "जली हुई दाल चीनी को आप उस कटोरी में रखना और उसके ऊपर घी डाल देना थोड़ा सा"},
                       {"text": "Drizzle the smoked ghee over the paneer.", "quote": "smoked ghee drizzle"},
                       {"text": "Cover and smoke for 5 minutes.", "quote": None}]}
        problems = check_steps(r, self.SAID)
        self.assertEqual(len(r["steps"]), 1)
        self.assertEqual(len(problems), 2)

    def test_quote_spanning_two_lines_counts(self):
        r = {"steps": [{"text": "Cover and smoke 5 min.", "quote": "और उसके ऊपर घी डाल देना थोड़ा सा और इसको ढक कर"}]}
        self.assertEqual(check_steps(r, self.SAID), [])


class Sources(unittest.TestCase):
    """From the Shahi Paneer run: Nova marked a frame estimate as 'said'."""
    def test_code_decides_the_badge(self):
        facts = [{"ingredient": "ghee", "estimate": {"low": 40.0, "high": 70.0, "unit": "ml", "label": "about 40–70 ml"}},
                 {"ingredient": "mustard oil", "caption": "2 Laddle Mustard Oil", "estimate": None},
                 {"ingredient": "Onion", "caption": "3 Onions", "estimate": None}]
        r = {"ingredients": [{"name": "Ghee", "amount": "about 40–70 ml", "source": "said"},
                             {"name": "Mustard Oil", "amount": "2 Laddle", "source": "said"},
                             {"name": "Tomato", "amount": "3", "source": "shown", "quote": "एक प्याज के लिए तीन टमाटर"},
                             {"name": "Paneer", "amount": "as the cook judges it", "source": "said"},
                             {"name": "Cardamom", "amount": "6 pods", "source": "said"}]}
        r, problems = check_recipe(r, "एक प्याज के लिए तीन टमाटर", facts)
        self.assertEqual([i["source"] for i in r["ingredients"]],
                         ["estimated", "shown", "said", "unknown", "unverified"])
        self.assertEqual(len(problems), 1)


class Finale(unittest.TestCase):
    def test_pick_is_checked(self):
        self.assertEqual(finale_pick({"frame": 3}, 8), 2)
        self.assertIsNone(finale_pick({"frame": None}, 8))
        self.assertIsNone(finale_pick({"frame": 9}, 8))
        self.assertIsNone(finale_pick({"frame": True}, 8))
        self.assertIsNone(finale_pick(None, 8))


class SaagFixes(unittest.TestCase):
    """From the Sarson da Saag run."""
    def test_ghee_used_twice_keeps_both_amounts(self):
        ings = [{"name": "Ghee", "amount": "2 spoons", "source": "said"},
                {"name": "ghee", "amount": "3 spoons", "source": "said"}]
        self.assertEqual([i["amount"] for i in tidy_ingredients(ings)], ["2 spoons + 3 spoons"])

    def test_inferred_amount_stays_estimated(self):
        r = {"ingredients": [{"name": "Spinach", "amount": "500 g (as much as the sarson)", "source": "estimated"},
                             {"name": "Sarson", "amount": "500 g", "source": "said", "quote": "500 ग्राम सरसों"}]}
        r, _ = check_recipe(r, "500 ग्राम सरसों", [])
        self.assertEqual([i["source"] for i in r["ingredients"]], ["estimated", "said"])


class SaagStream(unittest.TestCase):
    """From the streamed Saag run: spoons became tablespoons, and bathua took the sarson's 500 g."""
    said = "500 ग्राम सरसों के पत्ते लेने हैं उतना ही बथुआ डाल दीजिए दो चम्मच घी गरम करें एक छोटी चम्मच नमक"

    def test_spoon_sizes_only_as_said(self):
        r = {"ingredients": [{"name": "Ghee", "amount": "2 tablespoons", "quote": "दो चम्मच घी गरम करें"},
                             {"name": "Salt", "amount": "1 teaspoon", "quote": "एक छोटी चम्मच नमक"}],
             "steps": [{"text": "Heat 2 tablespoons of ghee.", "quote": "दो चम्मच घी गरम करें"}]}
        r, _ = check_recipe(r, self.said, [])
        self.assertEqual([i["amount"] for i in r["ingredients"]], ["2 spoons", "1 teaspoon"])   # she did say छोटी चम्मच
        self.assertEqual(r["steps"][0]["text"], "Heat 2 spoons of ghee.")

    def test_borrowed_number_is_not_said(self):
        r = {"ingredients": [{"name": "Sarson", "amount": "500 grams", "source": "said", "quote": "500 ग्राम सरसों के पत्ते"},
                             {"name": "Bathua", "amount": "500 grams", "source": "said", "quote": "उतना ही बथुआ डाल दीजिए"}]}
        r, problems = check_recipe(r, self.said, [])
        self.assertEqual([i["source"] for i in r["ingredients"]], ["said", "estimated"])   # "as much as the sarson"
        self.assertEqual(problems, [])


class HindiNames(unittest.TestCase):
    def test_hindi_ingredients_are_kept(self):
        r, _ = check_recipe({"ingredients": [{"name": "घी", "amount": "2 चम्मच", "quote": "दो चम्मच घी गरम करें"},
                                             {"name": "घी", "amount": "3 चम्मच", "quote": "तीन चम्मच घी डालें"}]},
                            "दो चम्मच घी गरम करें फिर तीन चम्मच घी डालें", [])
        self.assertEqual([i["name"] for i in r["ingredients"]], ["घी"])
        self.assertIn("+", r["ingredients"][0]["amount"])


class Complete(unittest.TestCase):
    def test_steps_ingredients_end_up_in_the_list(self):
        r = {"ingredients": [{"name": "Mustard Oil", "amount": "2 Laddle"}, {"name": "Green chilies", "amount": "4"},
                             {"name": "Tomatoes", "amount": "3"}],
             "steps": [{"t": 202, "text": "Add the tomatoes, salt, and Kashmiri red chili powder."},
                       {"t": 349, "text": "Add paneer and fresh cream, then cook for 10 minutes. Heat the oil."},
                       {"t": 388, "text": "Heat ghee in a bowl, add a cinnamon stick. Add slit green chilies."}]}
        names = [i["name"] for i in complete_ingredients(r)["ingredients"]]
        self.assertEqual(names, ["Mustard Oil", "Green chilies", "Tomatoes", "Kashmiri red chili", "Salt",
                                 "Fresh cream", "Paneer", "Cinnamon", "Ghee"])


class Tidy(unittest.TestCase):
    def test_duplicates_merge_and_non_ingredients_go(self):
        ings = [{"name": "sugar", "amount": "as the cook judges it", "source": "estimated"},
                {"name": "Tomatoes", "amount": "3", "source": "said"},
                {"name": "gravy", "amount": "about 40-70 ml", "source": "estimated"},
                {"name": "water", "amount": "about 40-70 ml", "source": "estimated"},
                {"name": "Sugar", "amount": "about 0.8-1.2 tsp", "source": "estimated"},
                {"name": "tomato", "amount": "as the cook judges it", "source": "unknown"}]
        self.assertEqual([(i["name"], i["amount"]) for i in tidy_ingredients(ings)],
                         [("Sugar", "about 0.8-1.2 tsp"), ("Tomatoes", "3")])


if __name__ == "__main__":
    unittest.main()
