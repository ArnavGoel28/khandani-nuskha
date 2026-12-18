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
    return out


def find_cues(words, duration=None):
    """Return cues in time order. Each: phrase, kind, start, end, said (context), look=[t0, t1]."""
    toks = [norm(w["w"]) for w in words]
    cues, i = [], 0
    while i < len(words):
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
