import os, pathlib, sys, types, unittest
from unittest import mock

sys.modules.setdefault("boto3", types.SimpleNamespace(client=lambda *a, **k: mock.MagicMock()))
sys.modules.setdefault("botocore", types.ModuleType("botocore"))
sys.modules.setdefault("botocore.config", types.SimpleNamespace(Config=mock.MagicMock()))
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.update({"ISSUER": "https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_ours",
                   "CLIENT_ID": "ourclient", "TABLE": "t", "BUCKET": "b"})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
import app  # noqa: E402
from app import part_words  # noqa: E402
from recipe import partial_recipe  # noqa: E402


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


class Streaming(unittest.TestCase):
    full = ('```json\n{"title": "Saag", "ingredients": [{"name": "Ghee", "amount": "2 spoons"}], '
            '"steps": [{"text": "Heat {the} ghee", "quote": "घी \\"गरम\\" करें"}, {"text": "Add saag", "quote": "साग डालें"}]}\n```')

    def test_only_whole_objects_while_writing(self):
        cut = self.full.index('"Add saag"') + 4                 # Nova is in the middle of step 2
        r = partial_recipe(self.full[:cut])
        self.assertEqual(r["title"], "Saag")
        self.assertEqual([s["text"] for s in r["steps"]], ["Heat {the} ghee"])   # braces inside text don't count
        self.assertEqual(r["steps"][0]["quote"], 'घी "गरम" करें')
        self.assertEqual(len(r["ingredients"]), 1)

    def test_whole_text_and_nothing_yet(self):
        self.assertEqual(len(partial_recipe(self.full)["steps"]), 2)
        self.assertEqual(partial_recipe('{"title": "Sa'), {})


class Forget(unittest.TestCase):
    def test_removes_everything_of_that_recipe(self):
        listed = {"uploads/j1/": ["uploads/j1/part0.wav"], "jobs/j1/": ["jobs/j1/meta.json", "jobs/j1/cues0.json"],
                  "recipes/j1": ["recipes/j1.json"]}
        fake = mock.MagicMock()
        fake.get_paginator.return_value.paginate.side_effect = \
            lambda Bucket, Prefix: [{"Contents": [{"Key": k} for k in listed[Prefix]]}]
        with mock.patch.object(app, "s3", fake):
            self.assertEqual(app.forget("j1")["deleted"], 4)
        gone = [o["Key"] for o in fake.delete_objects.call_args.kwargs["Delete"]["Objects"]]
        self.assertEqual(sorted(gone), sorted(sum(listed.values(), [])))
