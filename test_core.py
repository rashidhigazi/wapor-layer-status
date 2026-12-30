"""python test_core.py   (no network: the store is replaced by a small copy of its answers)"""
import base64
import hashlib
import io
import json
import tempfile
from pathlib import Path

from wapor_layer_status import core

RASTER = {"old": b"near-real-time layer", "new": b"final layer"}
STORE = {"2026-10-D2": ("2026-10-23T18:00:00Z", "old"), "2026-10-D3": ("2026-11-04T18:00:00Z", "old")}
QUALITY = set()


def fake_open(url):
    if "/o?" not in url:
        return io.BytesIO(RASTER[STORE[url[-14:-4]][1]])
    kind = "QUAL-NDVI" if "QUAL" in url else "AETI"
    items = [dict(name=f"DATA/x/WAPOR-3.L3-{kind}-D.GEZ.{d}.tif", timeCreated=t, size="20", md5Hash=base64.b64encode(hashlib.md5(RASTER[v]).digest()).decode())
             for d, (t, v) in STORE.items() if kind == "AETI" or d in QUALITY]
    return io.BytesIO(json.dumps({"items": items}).encode())


core._open = fake_open
assert [core.dekad_end(d).isoformat() for d in ("2026-12-D3", "2027-02-D3", "2028-02-D3", "2026-04-D1")] == ["2026-12-31", "2027-02-28", "2028-02-29", "2026-04-10"]
assert [core.status(*x) for x in ((4, False), (68, True), (3, True), (90, False), (45, True))] == [core.NRT, core.FINAL] + [core.UNCLEAR] * 3
for bad in (("L3-AETI-D", "", "2026-10-D1", "2026-10-D2"), ("L3-AETI-D", "GEZ", "2026-13-D1", "2026-13-D2"), ("L3-AETI-D", "GEZ", "2026-10-D3", "2026-10-D1"), ("L3-AETI-M", "GEZ", "2026-10-D1", "2026-10-D2")):
    try:
        core.check(*bad)
    except ValueError:
        continue
    raise AssertionError(f"accepted {bad}")

with tempfile.TemporaryDirectory() as folder:
    run = lambda: core.check("L3-AETI-D", "gez", "2026-10-D2", "2026-10-D2")
    first = run()
    assert len(first) == 1 and first[0]["status"] == core.NRT and core.keep(first[0], folder) and not core.keep(run()[0], folder)
    STORE["2026-10-D2"] = ("2026-12-28T19:12:17Z", "new"); QUALITY.add("2026-10-D2")      # FAO replaces the file under the same name
    second = run()
    assert second[0]["status"] == core.FINAL and core.keep(second[0], folder)
    assert sorted(p.read_bytes() for p in Path(folder).iterdir()) == sorted(RASTER.values())      # both versions are kept
    broken = dict(second[0], md5="0" * 32, written_utc="2026-12-29T00:00:00")
    try:
        core.keep(broken, folder); raise AssertionError("a broken download was accepted")
    except OSError:
        assert len(list(Path(folder).iterdir())) == 2
print("all tests passed")
