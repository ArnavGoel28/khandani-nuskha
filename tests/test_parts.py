import os, pathlib, sys, types, unittest
from unittest import mock

sys.modules.setdefault("boto3", types.SimpleNamespace(client=lambda *a, **k: mock.MagicMock()))
sys.modules.setdefault("botocore", types.ModuleType("botocore"))
sys.modules.setdefault("botocore.config", types.SimpleNamespace(Config=mock.MagicMock()))
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.update({"ISSUER": "https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_ours",
                   "CLIENT_ID": "ourclient", "TABLE": "t", "BUCKET": "b"})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
from app import combine_parts, part_words  # noqa: E402


def w(start, word="x"):
    return {"w": word, "start": start, "end": start + 0.4}


class Overlap(unittest.TestCase):
    def test_each_word_kept_once(self):
        # part 0 hears 0-102 s, part 1 hears 100-202 s; a word at 100.5 s is in both
        p0 = part_words([w(5), w(100.5, "a"), w(101.5, "b")], 0, 3)
        p1 = part_words([w(0.5, "a"), w(1.5, "b"), w(50)], 1, 3)
        kept = [x["w"] for x in p0 + p1 if x["w"] in "ab"]
        self.assertEqual(kept, ["a", "b"])
        self.assertEqual([x["start"] for x in p1], [101.5, 150])   # on the video's clock

    def test_last_part_keeps_its_tail(self):
        self.assertEqual(len(part_words([w(105)], 2, 3)), 1)   # last part may run past 100 s


class Combine(unittest.TestCase):
    def part(self, title, ings, steps, facts):
        return {"title": title, "ingredients": ings, "steps": steps, "facts": facts, "problems": [],
                "metrics": {"calls": 2, "look_s": 5}}

    def test_parts_join_in_order_with_cues_moved(self):
        saved = []
        p0 = self.part("Saag", [{"name": "Ghee", "amount": "2 spoons", "source": "said"}],
                       [{"text": "a", "cue": 0}], [{"t": 1}])
        p1 = self.part("Part two", [{"name": "Ghee", "amount": "3 spoons", "source": "said"}],
                       [{"text": "b", "cue": 0}, {"text": "c", "cue": None}], [{"t": 150}])
        r = combine_parts("j", 200, 2, {1: p1}, saved.append)
        self.assertEqual((r["title"], r["done"], saved), ("Part two", [1], []))   # not all in: not saved
        r = combine_parts("j", 200, 2, {0: p0, 1: p1}, saved.append)
        self.assertEqual(r["title"], "Saag")
        self.assertEqual([s["cue"] for s in r["steps"]], [0, 1, None])
        self.assertEqual([s["part"] for s in r["steps"]], [0, 1, 1])
        self.assertEqual(r["facts"][r["steps"][1]["cue"]]["t"], 150)
        self.assertEqual(r["ingredients"][0]["amount"], "2 spoons + 3 spoons")
        self.assertEqual((r["metrics"]["calls"], r["metrics"]["look_s"]), (4, 5))
        self.assertEqual(saved, [r])
