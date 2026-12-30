"""Which version of a dekadal FAO WaPOR v3 layer is on the server now: near-real-time or final?

FAO first releases a dekad a few days after it ends and later replaces the file under the same name.
Neither the file name nor its metadata says which version it is. This module reads two signs from FAO's public store:
  1. how long after the end of the dekad the file was written;
  2. whether the NDVI quality layer of that dekad exists (FAO writes it with the final version).
If the two signs agree the status is "near-real-time" or "final", otherwise "unclear".
Standard library only, Python 3.9 or later. Command line:  python core.py L3-AETI-D GEZ 2026-10-D1 2026-12-D2 --csv status.csv --keep archive
"""
import argparse
import base64
import csv
import hashlib
import json
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

BUCKET = "fao-gismgr-wapor-3-data"
PRODUCTS = [f"L{level}-{name}-D" for level in (3, 2, 1) for name in ("AETI", "T", "E", "I", "NPP", "RSM")]
NRT, FINAL, UNCLEAR = "near-real-time", "final", "unclear"
FIELDS = ["product", "area", "dekad", "dekad_end", "written_utc", "days_after_dekad", "quality_layer", "status", "size_mb", "md5", "url", "kept_as"]


def dekad_end(dekad):
    """'2026-10-D2' -> date(2026, 10, 20)"""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])-D[123]", dekad):
        raise ValueError(f"'{dekad}' is not a dekad such as 2026-10-D2")
    year, month, part = int(dekad[:4]), int(dekad[5:7]), int(dekad[-1])
    return date(year, month, 10 * part) if part < 3 else date(year + month // 12, month % 12 + 1, 1) - timedelta(1)


def status(days, quality):
    """days between the end of the dekad and the writing of the file; quality: does the NDVI quality layer exist?"""
    if days < 30 and not quality:
        return NRT
    if days >= 60 and quality:
        return FINAL
    return UNCLEAR


def _open(url):
    # every address starts with https://storage.googleapis.com
    return urllib.request.urlopen(url, timeout=120)  # nosec B310


def _list(product, area):
    """{dekad: object} for one product; one area of level 3, or the whole level 1 or 2 layer"""
    folder = "MOSAICSET" if product.startswith("L3") else "MAPSET"
    name = f"WAPOR-3.{product}." + (f"{area}." if area else "")
    query = {"prefix": f"DATA/WAPOR-3/{folder}/{product}/{name}", "fields": "nextPageToken,items(name,timeCreated,size,md5Hash)"}
    found = {}
    while True:
        with _open(f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o?{urllib.parse.urlencode(query)}") as reply:
            page = json.load(reply)
        for item in page.get("items", []):
            match = re.search(r"\.(\d{4}-\d\d-D[123])\.tif$", item["name"])
            if match:
                found[match[1]] = item
        if not page.get("nextPageToken"):
            return found
        query["pageToken"] = page["nextPageToken"]


def check(product, area, first, last):
    """one row (dict) per dekad from first to last that FAO has released"""
    area = (area or "").strip().upper()
    if product not in PRODUCTS:
        raise ValueError(f"'{product}' is not one of {', '.join(PRODUCTS)}")
    if product.startswith("L3") and not re.fullmatch(r"[A-Z0-9]{3}", area):
        raise ValueError("Level 3 products need the three-letter code of an area, for example GEZ")
    if not product.startswith("L3"):
        area = ""
    if dekad_end(first) > dekad_end(last):
        raise ValueError("The first dekad is later than the last one")
    layers, quality = _list(product, area), _list(f"{product[:2]}-QUAL-NDVI-D", area)
    if not layers:
        raise ValueError(f"FAO's store has no layer of {product} {area}".strip())
    rows = []
    for dekad in sorted(d for d in layers if first <= d <= last):
        item, end = layers[dekad], dekad_end(dekad)
        days = (date.fromisoformat(item["timeCreated"][:10]) - end).days
        rows.append(dict(product=product, area=area, dekad=dekad, dekad_end=end.isoformat(), written_utc=item["timeCreated"][:19],
                         days_after_dekad=days, quality_layer="yes" if dekad in quality else "no", status=status(days, dekad in quality),
                         size_mb=round(int(item["size"]) / 1e6, 1), md5=base64.b64decode(item["md5Hash"]).hex(),
                         url=f"https://storage.googleapis.com/{BUCKET}/{item['name']}", kept_as=""))
    return rows


def keep(row, folder):
    """save the version that is on the server now; its name holds status and date, so a later version never replaces it"""
    stamp = datetime.fromisoformat(row["written_utc"]).strftime("%Y%m%dT%H%M%S")
    out = Path(folder) / f"{Path(row['url']).stem}.{row['status']}.{stamp}.tif"
    # the status of one and the same file can change when FAO adds the quality layer: look for the date only
    held = list(out.parent.glob(f"{Path(row['url']).stem}.*.{stamp}.tif"))
    if held:
        row["kept_as"] = held[0].name
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    part, md5 = out.with_suffix(".part"), hashlib.md5(usedforsecurity=False)
    with _open(row["url"]) as reply, open(part, "wb") as file:
        while block := reply.read(1 << 20):
            file.write(block)
            md5.update(block)
    if md5.hexdigest() != row["md5"]:
        part.unlink()
        raise OSError(f"{out.name}: the download differs from the listed file (broken, or FAO has just replaced it). Run again.")
    part.rename(out)
    row["kept_as"] = out.name
    return True


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def summary(rows):
    counts = {s: sum(r["status"] == s for r in rows) for s in (NRT, FINAL, UNCLEAR)}
    return f"{len(rows)} layers: " + ", ".join(f"{n} {s}" for s, n in counts.items())


def line(row):
    return f"{row['product']} {row['area']} {row['dekad']}  written {row['written_utc'][:10]} ({row['days_after_dekad']} days after)  {row['status']}".replace("  ", " ")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("product", choices=PRODUCTS, metavar="product", help=", ".join(PRODUCTS))
    parser.add_argument("area", help="three-letter code of a level 3 area, for example GEZ; '-' for levels 1 and 2")
    parser.add_argument("first", help="first dekad, for example 2026-10-D1")
    parser.add_argument("last", help="last dekad")
    parser.add_argument("--csv", help="write the table to this file")
    parser.add_argument("--keep", metavar="FOLDER", help="also download every listed layer; older versions stay")
    a = parser.parse_args(argv)
    try:
        rows = check(a.product, a.area, a.first, a.last)
        for row in rows:
            if a.keep:
                keep(row, a.keep)
            print(line(row))
        if a.csv:
            write_csv(rows, a.csv)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(summary(rows))


if __name__ == "__main__":
    main()
