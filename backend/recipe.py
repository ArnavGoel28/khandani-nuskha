"""Prompts for the model, and the checks that keep it honest. No AWS calls here, so it's all testable.

Rule: code decides, the model only words. Every number the model writes must be traceable to
something she said or something the quantity table computed. If not, the claim is flagged.
"""
import json, re

from andaaz import norm
from quantity import VESSELS, FILL, estimate

LOOK_PROMPT = """These {n} frames are from a home cooking video, around the moment the cook says: "{said}".
The cook is measuring by feel. Look at the cook's hands and any vessel or spoon.
The frames are one moment, a second or two apart: the same pour seen in several frames counts once.
A ladle (karchi) has a deep round cup on a long handle. A teaspoon or tablespoon is small and shallow.
A katori is a small bowl. Pick the smallest vessel that matches what you see.
Reply with JSON only, no prose:
{{"ingredient": "<short English name, or null>",
  "vessel": one of {vessels} or "none",
  "fill": one of {fills},
  "count": <separate pours or scoops you actually see; usually 1>,
  "caption": "<an amount printed on screen, copied exactly (e.g. "2 Laddle Mustard Oil"); null unless you can read it>",
  "caption_frame": <which frame (1 = first) shows that text, or null>,
  "seen": "<one short sentence of what is visible>",
  "confidence": "high" | "medium" | "low"}}"""

STATE_PROMPT = """These {n} frames are in time order from a cooking video. The cook says: "{said}".
The cook is cooking until something visible changes. Reply with JSON only:
{{"what": "<what is being cooked, short English>",
  "from": "<how it looks in the first frame, max 6 words>",
  "to": "<how it looks in the last frame, max 6 words>",
  "done_sign": "<the visible sign the cook is waiting for, max 10 words>",
  "confidence": "high" | "medium" | "low"}}"""

RECIPE_PROMPT = """You are writing down a family recipe from a cooking video, for a first-time cook.
Below is what the cook said (time in seconds: words), and FACTS measured from the video.
Write each step's "text" in the language the cook speaks, in its own script (Hindi in Devanagari),
in simple everyday words, as a grandmother would tell it. Retell, never copy: a step is a short instruction,
not the cook's sentence. Write the title and ingredient names in that language too.
Use ONLY quantities that appear in the cook's words or in FACTS. A fact's "caption" is the amount written
on screen in the video: use it as that ingredient's amount, with source "shown".
Each step is one action in one short sentence, never a paragraph: a cook does it, then reads the next
(a 6-minute video is usually 10-15 steps). Each step comes with "quote": the cook's exact words it is based on, copied from
WHAT THE COOK SAID. Write only what that quote says; add nothing the cook did not say. If an amount is unknown, write "as the cook judges it".
When the cook says an amount, use the cook's amount, never a FACTS estimate for the same ingredient.
Translate spoons exactly as said: छोटी चम्मच = teaspoon; बड़ा चम्मच or टेबलस्पून = tablespoon; plain चम्मच = spoon.
List each ingredient once. If it is used twice with different amounts, give both on that line,
e.g. "2 spoons (to cook) + 3 spoons (for the tadka)". Water, gravy and the mixture in the pan are not ingredients.
Keep Hindi names of Indian greens, spices and ingredients (bathua, kasuri methi, makki ka atta); never swap in
an English lookalike. An amount the cook implies but doesn't say (e.g. "as much as the sarson") has source "estimated".
Copy each "quote" in Devanagari letters, never as \\u escape codes (they use up the reply's length).
Names and amounts stay in English, with the cook's Hindi words in brackets, e.g. "3 spoons (तीन चम्मच)".
Reply with JSON only:
{{"title": "...",
  "ingredients": [{{"name": "...", "amount": "...", "source": "said" | "shown" | "estimated" | "unknown", "t": <seconds or null>,
                    "quote": "<the cook's exact words that give this amount, or null>"}}],
  "steps": [{{"text": "...", "quote": "<the cook's exact words>", "t": <seconds where it happens>, "cue": <FACTS index or null>}}]}}

WHAT THE COOK SAID:
{said}

FACTS:
{facts}"""

HINDI_NUMBERS = {"एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7,
                 "आठ": 8, "नौ": 9, "दस": 10, "पंद्रह": 15, "बीस": 20, "आधा": 0.5, "डेढ़": 1.5,
                 "ढाई": 2.5, "सौ": 100}
ENGLISH_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "half": 0.5}


def look_prompt(said, n):
    return LOOK_PROMPT.format(n=n, said=said, vessels=sorted(VESSELS), fills=sorted(FILL))


def state_prompt(said, n):
    return STATE_PROMPT.format(n=n, said=said)


def parse_json(text):
    """Model text -> dict. Tolerates ```json fences and prose around one object; None if unusable."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def partial_recipe(text):
    """The parts of a recipe JSON still being written that are already whole: the title, and every
    ingredient and step object closed so far. Lets the diary show steps while Nova is still writing."""
    out = {}
    m = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.)*)"', text or "")
    if m:
        out["title"] = json.loads(f'"{m.group(1)}"')
    for key in ("ingredients", "steps"):
        at = (text or "").find(f'"{key}"')
        at = text.find("[", at) if at >= 0 else -1
        if at < 0:
            continue
        objs, depth, start, in_str, esc = [], 0, 0, False, False
        for p in range(at + 1, len(text)):
            c = text[p]
            if in_str:
                esc, in_str = (False, in_str) if esc else (c == "\\", c != '"')
                continue
            if c == '"':
                in_str = True
            elif c == "{":
                start = p if depth == 0 else start
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        objs.append(json.loads(text[start:p + 1]))
                    except json.JSONDecodeError:
                        pass
            elif c == "]" and depth == 0:
                break
        out[key] = objs
    return out


# Frames go in labelled "Frame 1:".. (unlabelled, Nova picked a frame of the cook eating).
FINALE_PROMPT = """These {n} frames, labelled Frame 1 to Frame {n}, are from the end of a cooking video for "{title}".
Pick the frame that shows the finished dish on its own: cooked, in a serving bowl, plate or the pot, filling much
of the picture. Not a frame of a person talking or eating, and not a frame of an ingredient still being added.
Reply with JSON only: {{"frame": <number, or null if none>}}"""


def finale_pick(look, n):
    """The model's choice as a 0-based index into the frames, or None."""
    k = (look or {}).get("frame")
    return k - 1 if isinstance(k, int) and not isinstance(k, bool) and 1 <= k <= n else None


OCR_PROMPT = "Copy the text printed on this image, exactly as written. If there is none, reply NONE."
TIME_WORDS = re.compile(r"\b(min|mins|minute|minutes|sec|secs|second|seconds|hour|hours|hr|hrs)\b|मिनट|सेकंड|घंटे", re.I)


def is_amount_caption(caption):
    """An on-screen amount: has a number, and isn't a timer like "5 Minutes"."""
    return isinstance(caption, str) and bool(numbers_in(caption)) and not TIME_WORDS.search(caption)


def caption_confirmed(caption, ocr_text):
    """Keep a caption only if a plain read of its frame shows the same numbers: the model can't invent one."""
    return bool(ocr_text) and numbers_in(caption) <= numbers_in(ocr_text)


# "A little": when the frames look bigger than this, trust the words and give no number.
# (Nova Lite and Pro both mistook a small ghee spoon for a ladle in a real video.)
LITTLE = {norm(w) for w in ("थोड़ा", "थोड़ा सा", "थोड़ी", "थोड़ी सी", "थोड़े", "थोड़े से", "चुटकी", "चुटकी भर", "thoda", "thoda sa")}
LITTLE_MAX_ML = 30.0   # 2 tablespoons

LIQUIDS = ("oil", "ghee", "water", "milk", "cream", "butter", "juice", "vinegar", "sauce")


def amount_fact(cue, look):
    """Combine a cue and the model's look into a fact. The quantity comes from the table, not the model."""
    fact = {"kind": "amount", "said": cue["phrase"], "t": cue["start"], "seen": None,
            "ingredient": None, "estimate": None, "confidence": "low"}
    if look:
        fact["seen"] = str(look.get("seen") or "")[:160] or None
        fact["ingredient"] = look.get("ingredient") if isinstance(look.get("ingredient"), str) else None
        conf = look.get("confidence")
        fact["confidence"] = conf if conf in ("high", "medium", "low") else "low"
        caption = look.get("caption")
        if is_amount_caption(caption):                           # the video says the amount itself (confirmed by app.py)
            fact["caption"] = caption.strip()[:60]
            return fact
        count = look.get("count", 1)
        fill = look.get("fill")
        if fill == "heaped" and any(w in (fact["ingredient"] or "").lower() for w in LIQUIDS):
            fill = "full"                                         # a liquid can't be heaped
        est = estimate(look.get("vessel"), fill, count if isinstance(count, int) else 1)
        if est and norm(cue["phrase"]) in LITTLE and est["unit"] == "ml" and est["low"] > LITTLE_MAX_ML:
            fact["note"] = f"the cook said a little; the frames looked like {est['label']}, so no number"
            fact["confidence"] = "low"
            est = None
        fact["estimate"] = est
    return fact


def state_fact(cue, look, colours):
    """colours: [[r,g,b], ...] the browser measured across the window. The model only describes."""
    f = {"kind": "state", "said": cue["phrase"], "t": cue["start"], "look": cue["look"],
         "colours": colours or [], "what": None, "from": None, "to": None, "done_sign": None,
         "confidence": "low"}
    if look:
        for k in ("what", "from", "to", "done_sign"):
            if isinstance(look.get(k), str):
                f[k] = look[k][:80]
        if look.get("confidence") in ("high", "medium", "low"):
            f["confidence"] = look["confidence"]
    return f


def numbers_in(text):
    """All numbers in a string: digits (incl. 1.5, 15-20) and Hindi/English number words."""
    found = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text or "")}
    low = (text or "").lower()
    for word, val in {**HINDI_NUMBERS, **ENGLISH_NUMBERS}.items():
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", low):
            found.add(float(val))
    return found


NOT_INGREDIENTS = {"water", "gravy", "mixture", "curry", "paste", "batter"}
SOURCE_RANK = {"said": 0, "shown": 0, "estimated": 1, "unknown": 2, "unverified": 3}


def tidy_ingredients(ings):
    """One line per ingredient, in first-seen order; drop things that are the dish, not what goes in.
    Duplicates keep the best-sourced amount, or both amounts when both are real ("2 spoons + 3 spoons")."""
    rank = lambda i: (SOURCE_RANK.get(i.get("source"), 9), not numbers_in(str(i.get("amount", ""))))
    best = {}                                                  # dicts keep insertion order
    for ing in ings:
        key = re.sub(r"[^a-z\u0900-\u097f ]", "", str(ing.get("name", "")).lower()).strip()   # Hindi names too
        key = re.sub(r"(es|s)$", "", key)                      # "tomatoes" and "tomato" are one
        if not key or key in NOT_INGREDIENTS:
            continue
        old = best.get(key)
        if old is None or rank(ing) < rank(old):
            best[key] = ing
        elif rank(ing) == rank(old) and not rank(ing)[1] and ing.get("amount") != old.get("amount"):
            best[key] = {**old, "amount": f"{old.get('amount')} + {ing.get('amount')}"}
    return list(best.values())


# Ingredients a step may name. Longer names first, so "kashmiri red chili" isn't read as "chili".
PANTRY = sorted("""paneer, cream, malai, fresh cream, cinnamon, cardamom, green cardamom, black cardamom, clove,
bay leaf, cumin, cumin seeds, mustard seeds, fennel, garam masala, turmeric, coriander powder, coriander leaves,
coriander stems, red chili powder, kashmiri red chili, kasuri methi, fenugreek, asafoetida, hing, salt, sugar,
jaggery, ghee, butter, oil, mustard oil, onion, tomato, garlic, ginger, green chili, milk, curd, yogurt, cashew,
almond, raisin, khoya, mawa, besan, flour, atta, rice, lemon, potato, peas, carrot, saffron""".replace("\n", " ").split(", "),
                key=len, reverse=True)


def _stem(text):
    words = []
    for w in re.sub(r"[^a-z ]", " ", text.lower()).split():
        if w.endswith("ies"):
            w = w[:-3] + "i"                      # chilies -> chili
        elif w.endswith("oes"):
            w = w[:-2]                            # tomatoes -> tomato
        elif w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]                            # onions -> onion
        words.append(w)
    return " " + " ".join(words) + " "


def complete_ingredients(recipe):
    """Every pantry item a step uses gets a line, so the list matches the method."""
    have = [_stem(str(i.get("name", ""))) for i in recipe.get("ingredients", [])]
    for step in recipe.get("steps", []):
        text = _stem(str(step.get("text", "")))
        for item in PANTRY:
            key = _stem(item)
            if key not in text:
                continue
            text = text.replace(key, " ")         # "mustard oil" used up, so "oil" won't match again
            if any(key in h or h in key for h in have):
                continue
            recipe.setdefault("ingredients", []).append(
                {"name": item.capitalize(), "amount": "as the cook judges it", "source": "unknown", "t": step.get("t")})
            have.append(key)
    return recipe


def _names_overlap(a, b):
    return bool(set(_stem(a or "").split()) & set(_stem(b or "").split()))


def _fact_numbers(f):
    est = f.get("estimate") or {}
    nums = numbers_in(est.get("label", ""))
    return nums | {float(est[k]) for k in ("low", "high") if isinstance(est.get(k), (int, float))}


def _grams(toks, n=3):
    return {tuple(toks[i:i + n]) for i in range(len(toks) - n + 1)}


TABLESPOON_WORDS = ["टेबलस्पून", "टेबल स्पून", "tablespoon", "tbsp", "बड़ा चम्मच", "बड़े चम्मच", "बड़ी चम्मच"]
TEASPOON_WORDS = ["टीस्पून", "टी स्पून", "teaspoon", "tsp", "छोटी चम्मच", "छोटा चम्मच", "छोटे चम्मच"]


def spoons_as_said(recipe, said_text):
    """A spoon size the cook never said becomes a plain spoon: Nova turns चम्मच into "tablespoon"."""
    said = norm(said_text or "")
    for words, pattern in ((TABLESPOON_WORDS, r"\b(?:table ?spoon|tbsp)(s?)\b"), (TEASPOON_WORDS, r"\b(?:tea ?spoon|tsp)(s?)\b")):
        if any(norm(w) in said for w in words):
            continue
        fix = lambda text: re.sub(pattern, r"spoon\1", str(text), flags=re.I)
        for ing in recipe.get("ingredients", []):
            ing["amount"] = fix(ing.get("amount", ""))
        for step in recipe.get("steps", []):
            step["text"] = fix(step.get("text", ""))


def quote_found(quote, said_text):
    """The step's quote is really in the transcript: most of its words, including a 3-word run in order."""
    q = norm(str(quote or "")).split()
    s = norm(re.sub(r"^\s*\d+:", "", said_text or "", flags=re.M)).split()
    if len(q) < 3:
        return False
    covered = sum(w in set(s) for w in q) / len(q)
    return covered >= 0.7 and bool(_grams(q) & _grams(s))


def check_steps(recipe, said_text):
    """Drop any step the model can't back with the cook's own words. Returns the problems found."""
    kept, problems = [], []
    for step in recipe.get("steps", []):
        if quote_found(step.get("quote"), said_text):
            kept.append(step)
        else:
            problems.append(f"left out a step not backed by the cook's words: \"{str(step.get('text', ''))[:80]}\"")
    recipe["steps"] = kept
    return problems


def check_recipe(recipe, said_text, facts):
    """Code, not the model, decides each ingredient's source, from where its numbers really are:
    shown   - a confirmed on-screen caption that names this ingredient
    estimated - our frame estimate for this ingredient
    said    - the cook's words
    unverified - nowhere: flagged as a problem.
    Returns the recipe with 'verified' set per ingredient and a list of problems."""
    spoons_as_said(recipe, said_text)
    said = numbers_in(said_text)
    problems = []
    for ing in recipe.get("ingredients", []):
        name, amount = str(ing.get("name", "")), str(ing.get("amount", ""))
        claimed = ing.get("source")
        nums = numbers_in(amount)
        mine = [f for f in facts if _names_overlap(f.get("ingredient") or f.get("caption"), name)]
        if not nums:   # words only ("a handful", "as the cook judges it"): nothing numeric to trace
            ing["source"] = "unknown" if "judge" in amount.lower() else "said"
        elif any(nums <= numbers_in(f.get("caption", "")) for f in mine if f.get("caption")):
            ing["source"] = "shown"
        elif any(nums <= _fact_numbers(f) for f in mine if f.get("estimate")):
            ing["source"] = "estimated"
        elif nums <= said and quote_found(ing.get("quote"), said_text) and nums <= numbers_in(ing.get("quote")):
            ing["source"] = "said"                 # the number is in the cook's own words about this ingredient
        elif claimed in ("estimated", "said") and nums <= said:
            ing["source"] = "estimated"            # worked out from what was said ("as much as the sarson")
        else:
            ing["source"] = "unverified"
            missing = sorted(nums - said) or sorted(nums)
            problems.append(f"{name}: {missing} not found in the cook's words about it, or in measurements")
        if claimed == "estimated" and ing["source"] in ("said", "shown"):
            ing["source"] = "estimated"          # the model may say less than code can prove, never more
        ing["verified"] = ing["source"] != "unverified"
    problems += check_steps(recipe, said_text)
    recipe["ingredients"] = tidy_ingredients(recipe.get("ingredients", []))
    complete_ingredients(recipe)
    return recipe, problems
