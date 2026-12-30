"""Pytest plug-in: nudge the maths library by one unit in the last place, as another computer's would.

macOS and Linux round sin, cos, exp and friends differently in the last digit. Tests that compare a rebuilt file
with a committed one must not care. This plug-in shows on one machine what the other would say:

    python3 -m pytest -p tests.libm_jitter
"""
import math

NAMES = ("sin", "cos", "tan", "asin", "acos", "atan", "atan2", "exp", "log", "log10", "log2", "pow", "sinh",
         "cosh", "tanh", "expm1", "log1p", "cbrt")


def _wrap(f):
    def nudged(*args):
        y = f(*args)
        if not math.isfinite(y) or y == int(y):
            return y  # exact answers are exact everywhere
        pick = hash(args) & 3  # hashes of numbers do not change from run to run
        return math.nextafter(y, (math.inf, -math.inf)[pick]) if pick < 2 else y
    return nudged


for _name in NAMES:
    if hasattr(math, _name):
        setattr(math, _name, _wrap(getattr(math, _name)))
