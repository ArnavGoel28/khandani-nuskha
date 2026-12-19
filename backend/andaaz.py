"""Find andaaz (by-feel) cues in a timed transcript.

Plain code, no model: the words decide *where* to look in the video.
  amount -> a quantity shown by hand or vessel ("thoda sa", "chutki"): look closely at a few frames
  state  -> cook until something visible ("jab tak", "gaadha hone tak"): watch the pan's colour over time
  taste  -> left to the cook ("apni pasand ke anusaar"): say so honestly, never invent a number
"""
import unicodedata

# Longer phrases first, so "थोड़ा सा" wins over "थोड़ा".
LEXICON = [
    ("अपनी पसंद के अनुसार", "taste"), ("स्वाद अनुसार", "taste"), ("स्वादानुसार", "taste"),
    ("अंदाज से", "taste"), ("andaaz se", "taste"), ("to taste", "taste"),
    ("गाढ़ा होने तक", "state"), ("कलर चेंज", "state"), ("रंग बदल", "state"),
    ("जब तक", "state"), ("होने तक", "state"), ("हल्का सा", "state"), ("सुनहरा", "state"),
    ("jab tak", "state"), ("golden", "state"),
    ("थोड़ा सा", "amount"), ("थोड़े से", "amount"), ("थोड़ी सी", "amount"), ("चुटकी भर", "amount"),
    ("चुटकी", "amount"), ("मुट्ठी भर", "amount"), ("मुट्ठी", "amount"), ("इतना", "amount"),
    ("इतनी", "amount"), ("कटोरी", "amount"), ("थोड़ा", "amount"), ("थोड़े", "amount"),
    ("thoda sa", "amount"), ("thode se", "amount"), ("chutki", "amount"), ("mutthi", "amount"),
    ("itna", "amount"), ("katori", "amount"),
]

# Words Transcribe splits in two but cooks mean as one: "दाल चीनी" is cinnamon, not dal.
COMPOUNDS = {("दाल", "चीनी"): "दालचीनी", ("दाल", "चिनी"): "दालचीनी"}

# "Let's start": cues before this are the intro (talk, montage), not cooking.
STARTS = ["शुरू करते हैं", "शुरू करते है", "शुरू करते", "शुरू करें", "शुरू करिए", "lets start", "let's start", "start करते"]
START_WITHIN_S = 120.0  # only an early "let's start" counts
INTRO_S = 20.0          # no "let's start" heard: skip the first 20 s of a long video
INTRO_MIN_VIDEO_S = 180.0  # short reels start cooking at once: skip nothing

# A katori is a measure only in "एक कटोरी दही" or "कटोरी भर"; in "उस कटोरी में" it's just the bowl.
VESSEL_WORDS = {"कटोरी", "katori"}
# "एक कटोरी लेनी है" / "कटोरी में": the bowl itself is being taken or used
BOWL_USE = {"लेनी", "लेना", "लें", "लो", "लीजिए", "लीजिये", "में", "मे", "पर", "को", "लेकर"}
COUNT_WORDS = {"एक", "दो", "तीन", "चार", "आधी", "आधा", "डेढ़", "ढाई", "पूरी", "ek", "do", "aadhi", "half", "one", "two"}

STATE_WINDOW_S = 90.0  # how long after "jab tak..." we keep watching the pan
AMOUNT_PAD_S = 2.0     # frames just before and after the words


def norm(text):
    """NFC, drop nukta and danda/punctuation, lowercase: so ड़ / ड़ and 'Thoda,' all match."""
    t = unicodedata.normalize("NFD", text).replace("\u093c", "")
    t = unicodedata.normalize("NFC", t).lower()
    return "".join(c for c in t if c.isalnum() or c.isspace() or unicodedata.category(c).startswith("M"))


_PHRASES = [(norm(p).split(), kind, p) for p, kind in LEXICON]


def words_from_transcribe(result):
    """Amazon Transcribe batch JSON -> [{w, start, end, conf}] (pronunciations only)."""
    out = []
    for it in result["results"]["items"]:
        if it.get("type") != "pronunciation":
            continue
        alt = it["alternatives"][0]
        out.append({"w": alt["content"], "start": float(it["start_time"]),
                    "end": float(it["end_time"]), "conf": float(alt.get("confidence", 0) or 0)})
    return join_compounds(out)


def join_compounds(words):
    out = []
    for w in words:
        if out and (out[-1]["w"], w["w"]) in COMPOUNDS:
            out[-1] = {**out[-1], "w": COMPOUNDS[(out[-1]["w"], w["w"])], "end": w["end"],
                       "conf": min(out[-1]["conf"], w["conf"])}
        else:
            out.append(w)
    return out


_STARTS = [norm(p).split() for p in STARTS]
_COUNTS = {norm(w) for w in COUNT_WORDS}
_BOWL_USE = {norm(w) for w in BOWL_USE}


def cooking_starts(words, duration=None):
    """When the cooking begins: end of an early "let's start", else INTRO_S on long videos."""
    toks = [norm(w["w"]) for w in words]
    for i, w in enumerate(words):
        if w["start"] > START_WITHIN_S:
            break
        for p in _STARTS:
            if toks[i:i + len(p)] == p:
                return words[i + len(p) - 1]["end"]
    return INTRO_S if (duration or 0) >= INTRO_MIN_VIDEO_S else 0.0


def find_cues(words, duration=None, intro=True):
    """Return cues in time order. Each: phrase, kind, start, end, said (context), look=[t0, t1]."""
    toks = [norm(w["w"]) for w in words]
    begin = cooking_starts(words, duration) if words and intro else 0.0   # only the first part has an intro
    cues, i = [], 0
    while i < len(words):
        if words[i]["start"] < begin:
            i += 1
            continue
        hit = None
        for ptoks, kind, phrase in _PHRASES:
            n = len(ptoks)
            if toks[i:i + n] == ptoks:
                hit = (n, kind, phrase)
                break
        if not hit:
            i += 1
            continue
        n, kind, phrase = hit
        if phrase in VESSEL_WORDS:
            before, after = toks[i - 1] if i else "", toks[i + 1] if i + 1 < len(toks) else ""
            if after in _BOWL_USE or not (before.isdigit() or before in _COUNTS or after == norm("भर")):
                i += 1
                continue
        start, end = words[i]["start"], words[i + n - 1]["end"]
        if kind == "state":
            look = [start, start + STATE_WINDOW_S]
        else:
            look = [max(0.0, start - AMOUNT_PAD_S), end + AMOUNT_PAD_S]
        if duration is not None:
            look[1] = min(look[1], duration)
        said = " ".join(w["w"] for w in words[max(0, i - 6): i + n + 6])
        cues.append({"phrase": phrase, "kind": kind, "start": start, "end": end,
                     "said": said, "look": look,
                     "heard": min(w["conf"] for w in words[i:i + n]) if "conf" in words[i] else None})
        i += n
    return cues


def frame_times(cue, n_state=6):
    """Timestamps the browser should capture for a cue. amount: 3 close frames; state: n evenly spaced."""
    t0, t1 = cue["look"]
    if cue["kind"] == "taste":
        return []
    if cue["kind"] == "amount":
        return [round(t0, 2), round((cue["start"] + cue["end"]) / 2, 2), round(t1, 2)]
    step = (t1 - t0) / (n_state - 1)
    return [round(t0 + k * step, 2) for k in range(n_state)]
