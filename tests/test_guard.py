import base64, json, os, pathlib, struct, sys, types, unittest
from unittest import mock

# A stand-in for boto3: these tests must never reach AWS (and boto3 only exists inside Lambda).
sys.modules.setdefault("boto3", types.SimpleNamespace(client=lambda *a, **k: mock.MagicMock()))

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.update({"ISSUER": "https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_ours",
                   "CLIENT_ID": "ourclient", "TABLE": "t"})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
import guard  # noqa: E402
from media import BadAudio, wav_seconds  # noqa: E402


def wav(seconds, rate=16000, channels=1, bits=16):
    data = rate * channels * bits // 8 * seconds
    return (b"RIFF" + struct.pack("<I", 36 + data) + b"WAVEfmt " +
            struct.pack("<IHHIIHH", 16, 1, channels, rate, rate * channels * bits // 8, channels * bits // 8, bits) +
            b"data" + struct.pack("<I", data)), 44 + data


class AudioLength(unittest.TestCase):
    def test_length_comes_from_the_size(self):
        self.assertEqual(wav_seconds(*wav(407)), 407.0)

    def test_other_formats_refused(self):
        for bad in (wav(60, rate=44100), wav(60, channels=2), wav(60, bits=8), (b"\0" * 44, 1000), (b"RIFF", 1000)):
            with self.assertRaises(BadAudio):
                wav_seconds(*bad)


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
