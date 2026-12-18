"""Code decides the quantity. The model only names what it sees (a vessel or hand, and how full).

Ranges are deliberately wide and always shown as estimates, with the frame they came from.
"""

# vessel -> (low, high, unit) when level/full
VESSELS = {
    "pinch": (0.3, 0.6, "g"),        # chutki
    "teaspoon": (4, 6, "ml"),
    "tablespoon": (12, 16, "ml"),
    "ladle": (40, 70, "ml"),         # karchi
    "katori": (120, 180, "ml"),
    "cup": (200, 250, "ml"),
    "glass": (200, 300, "ml"),
    "fistful": (25, 40, "g"),        # mutthi
    "palmful": (10, 20, "g"),
}
FILL = {"quarter": 0.25, "half": 0.5, "level": 1.0, "full": 1.0, "heaped": 1.5}

TSP_ML = 5


def estimate(vessel, fill, count=1):
    """-> {'low','high','unit','label'} or None when the look was inconclusive."""
    if vessel not in VESSELS or fill not in FILL or not isinstance(count, int) or not 1 <= count <= 10:
        return None
    lo, hi, unit = VESSELS[vessel]
    f = FILL[fill] * count
    lo, hi = round(lo * f, 1), round(hi * f, 1)
    return {"low": lo, "high": hi, "unit": unit, "label": _label(lo, hi, unit)}


def _label(lo, hi, unit):
    if unit == "ml" and hi <= 30:  # small amounts read better in spoons
        return f"about {_spoons(lo)}–{_spoons(hi)} tsp"
    return f"about {lo:g}–{hi:g} {unit}"


def _spoons(ml):
    return f"{ml / TSP_ML:.1f}".rstrip("0").rstrip(".")
