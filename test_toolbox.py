"""Check of the comparison in the ArcGIS Pro toolbox. Run with ArcGIS Pro's Python: python test_toolbox.py"""
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path

import numpy as np

path = str(Path(__file__).parent / "WaPOR Layer Status.pyt")
loader = SourceFileLoader("toolbox", path)
box = importlib.util.module_from_spec(importlib.util.spec_from_loader("toolbox", loader))
loader.exec_module(box)

old, new = np.array([[10, 20], [30, -9999]], "int16"), np.array([[10, 25], [34, 50]], "int16")
out, share, r = box.difference(old, new, -9999, -9999, 0.1, 0.5)
assert np.allclose(out[0], [0, 0.5]) and np.isclose(out[1, 0], 0.4) and np.isnan(out[1, 1])
assert np.isclose(share, 1 / 3) and 0.9 < r < 1
try:
    box.difference(np.full((1, 1), -9999), np.ones((1, 1)), -9999, None, 1, 1)
    raise SystemExit("empty layers must be refused")
except ValueError:
    print("ok")
