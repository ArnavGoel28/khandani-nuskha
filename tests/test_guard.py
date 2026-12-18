import base64, json, os, pathlib, struct, sys, types, unittest
from unittest import mock

# A stand-in for boto3: these tests must never reach AWS (and boto3 only exists inside Lambda).
sys.modules.setdefault("boto3", types.SimpleNamespace(client=lambda *a, **k: mock.MagicMock()))

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.update({"ISSUER": "https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_ours",
                   "CLIENT_ID": "ourclient", "TABLE": "t"})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
import guard  # noqa: E402
from media import NotAVideo, video_info  # noqa: E402


def box(kind, body):
    return struct.pack(">I4s", 8 + len(body), kind) + body


def mvhd(timescale, duration, version=0):
    if version:
        return box(b"mvhd", bytes([1, 0, 0, 0]) + b"\0" * 16 + struct.pack(">IQ", timescale, duration) + b"\0" * 80)
    return box(b"mvhd", bytes(4) + b"\0" * 8 + struct.pack(">II", timescale, duration) + b"\0" * 80)


def reader(data):
    return (lambda off, n: data[off:off + n]), len(data)


class VideoLength(unittest.TestCase):
    def test_mp4_with_moov_after_media(self):            # how phones usually write files
        data = box(b"ftyp", b"isom" + b"\0" * 12) + box(b"mdat", b"x" * 5000) + box(b"moov", mvhd(1000, 407_000))
        self.assertEqual(video_info(*reader(data)), (407.0, "mp4"))

    def test_mov_from_an_iphone(self):
        data = box(b"ftyp", b"qt  " + b"\0" * 8) + box(b"wide", b"") + box(b"moov", mvhd(600, 600 * 95)) + box(b"mdat", b"y" * 100)
        self.assertEqual(video_info(*reader(data)), (95.0, "mov"))

    def test_64bit_header_and_version_1(self):
        big_mdat = struct.pack(">I4sQ", 1, b"mdat", 16 + 300) + b"z" * 300
        data = box(b"ftyp", b"mp42" + b"\0" * 4) + big_mdat + box(b"moov", mvhd(90000, 90000 * 610, version=1))
        self.assertEqual(video_info(*reader(data))[0], 610.0)

    def test_not_a_video(self):
        with self.assertRaises(NotAVideo):
            video_info(*reader(b"RIFF" + b"\0" * 100))     # e.g. a WAV renamed to .mp4

    def test_no_length_inside(self):
        with self.assertRaises(NotAVideo):
            video_info(*reader(box(b"ftyp", b"isom") + box(b"mdat", b"x" * 10)))


def token(claims):
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{enc({'alg': 'RS256'})}.{enc(claims)}.sig"


class SignIn(unittest.TestCase):
    def test_missing_token(self):
        with self.assertRaises(guard.Unauthorized):
            guard.user_from({})

    def test_token_from_another_pool_is_refused_before_asking_cognito(self):
        t = token({"iss": "https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_theirs",
                   "client_id": "ourclient", "token_use": "access"})
        with self.assertRaises(guard.Unauthorized):
            guard.user_from({"authorization": f"Bearer {t}"})

    def test_id_token_is_refused(self):
        t = token({"iss": os.environ["ISSUER"], "client_id": "ourclient", "token_use": "id"})
        with self.assertRaises(guard.Unauthorized):
            guard.user_from({"authorization": f"Bearer {t}"})

    def test_garbage_token(self):
        with self.assertRaises(guard.Unauthorized):
            guard.user_from({"authorization": "Bearer not-a-jwt"})


class Limits(unittest.TestCase):
    def test_too_long_is_refused_before_touching_the_database(self):
        with self.assertRaises(guard.OverLimit):
            guard.reserve("u", guard.LIMITS["video_s"] + 1)

    def test_limits_fit_the_budget(self):
        # Transcribe is $0.024 a minute; the month's minutes must stay under the $5 budget.
        self.assertLess(guard.LIMITS["all_month_s"] / 60 * 0.024, 5)


if __name__ == "__main__":
    unittest.main()
