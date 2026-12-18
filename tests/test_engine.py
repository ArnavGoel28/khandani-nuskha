import sys, unittest, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

from andaaz import find_cues, frame_times, words_from_transcribe, norm, join_compounds
from quantity import estimate


def W(text, t=0.0, step=0.4):
    """Make timed words from a sentence."""
    out = []
    for w in text.split():
        out.append({"w": w, "start": round(t, 2), "end": round(t + step, 2), "conf": 0.9})
        t += step
    return out


class Cues(unittest.TestCase):
    def test_state_amount_taste(self):
        words = W("मावा को भून लेंगे जब तक कि कलर चेंज ना हो जाए फिर थोड़े से ड्राई फ्रूट चीनी अपनी पसंद के अनुसार")
        kinds = [(c["phrase"], c["kind"]) for c in find_cues(words)]
        self.assertEqual(kinds, [("जब तक", "state"), ("कलर चेंज", "state"),
                                 ("थोड़े से", "amount"), ("अपनी पसंद के अनुसार", "taste")])

    def test_longest_phrase_wins(self):
        c = find_cues(W("थोड़ा सा घी"))
        self.assertEqual([x["phrase"] for x in c], ["थोड़ा सा"])

    def test_nukta_and_punctuation_tolerant(self):
        # decomposed ड + nukta, trailing comma, romanized with capitals
        self.assertEqual(norm("थोड़ा,"), norm("थोड़ा"))
        self.assertEqual(find_cues(W("Thoda sa ghee"))[0]["kind"], "amount")

    def test_windows_clamped_to_video(self):
        c = find_cues(W("गाढ़ा होने तक पकाएंगे", t=100), duration=120)[0]
        self.assertEqual(c["look"], [100.0, 120])
        a = find_cues(W("चुटकी नमक", t=1.0))[0]
        self.assertEqual(a["look"][0], 0.0)

    def test_frame_times(self):
        state = find_cues(W("जब तक", t=10))[0]
        ts = frame_times(state)
        self.assertEqual(len(ts), 6)
        self.assertEqual(ts[0], 10.0)
        self.assertEqual(frame_times(find_cues(W("अपनी पसंद के अनुसार"))[0]), [])
        self.assertEqual(len(frame_times(find_cues(W("इतना घी", t=5))[0])), 3)

    def test_no_cues_in_plain_speech(self):
        self.assertEqual(find_cues(W("आज हम गाजर का हलवा बनायेंगे")), [])

    def test_transcribe_json(self):
        res = {"results": {"items": [
            {"type": "pronunciation", "start_time": "1.0", "end_time": "1.3",
             "alternatives": [{"confidence": "0.8", "content": "थोड़ा"}]},
            {"type": "pronunciation", "start_time": "1.3", "end_time": "1.5",
             "alternatives": [{"confidence": "0.6", "content": "सा"}]},
            {"type": "punctuation", "alternatives": [{"confidence": "0.0", "content": "।"}]}]}}
        words = words_from_transcribe(res)
        self.assertEqual(len(words), 2)
        c = find_cues(words)[0]
        self.assertEqual((c["start"], c["end"], c["heard"]), (1.0, 1.5, 0.6))


class RealVideoFixes(unittest.TestCase):
    """From the Shahi Paneer test: cinnamon read as dal, and a cue from the intro."""
    def test_split_cinnamon_is_joined(self):
        words = join_compounds(W("जली हुई दाल चीनी को कटोरी में"))
        self.assertIn("दालचीनी", [w["w"] for w in words])
        self.assertNotIn("दाल", [w["w"] for w in words])

    def test_intro_before_lets_start_is_skipped(self):
        words = W("थोड़ी सी कुकिंग नौलेज", t=12) + W("चलो फिर शुरू करते हैं", t=26) + W("थोड़ा सा तेल", t=40)
        self.assertEqual([c["start"] for c in find_cues(words, 450)], [40.0])

    def test_long_video_without_lets_start_skips_20s(self):
        words = W("थोड़ा सा नमक", t=5) + W("थोड़ा सा तेल", t=40)
        self.assertEqual([c["start"] for c in find_cues(words, 450)], [40.0])

    def test_katori_is_a_measure_only_with_an_amount(self):
        said = lambda t: [c["phrase"] for c in find_cues(W(t))]
        self.assertEqual(said("जली हुई दालचीनी को उस कटोरी में रखना"), [])
        self.assertEqual(said("आपने बस एक कटोरी लेनी है और एक दालचीनी"), [])
        self.assertEqual(said("एक कटोरी दही डालना"), ["कटोरी"])
        self.assertEqual(said("कटोरी भर चावल"), ["कटोरी"])

    def test_short_reel_keeps_early_cues(self):
        self.assertEqual(len(find_cues(W("थोड़ा सा नमक", t=2), 45)), 1)


class Quantity(unittest.TestCase):
    def test_spoons(self):
        self.assertEqual(estimate("tablespoon", "level")["label"], "about 2.4–3.2 tsp")
        self.assertEqual(estimate("katori", "half")["label"], "about 60–90 ml")
        self.assertEqual(estimate("pinch", "level")["unit"], "g")

    def test_rejects_unknown(self):
        self.assertIsNone(estimate("bucket", "full"))
        self.assertIsNone(estimate("cup", "overflowing"))
        self.assertIsNone(estimate("cup", "full", count=0))


if __name__ == "__main__":
    unittest.main()
