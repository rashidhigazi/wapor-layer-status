# WaPOR Layer Status

A free tool for QGIS, ArcGIS Pro and the command line. It tells whether a dekadal (ten-day) layer of [FAO WaPOR](https://www.fao.org/in-action/remote-sensing-for-water-productivity/en) version 3 is the **near-real-time** or the **final** version, and it can keep a copy of both.

![Two versions of one layer](docs/two_versions.png)

## The problem

FAO releases each layer a few days after the dekad ends. About two months later it replaces the layer with a final version **under the same file name**. FAO says so in its catalogue ("a higher quality version of the same data layer is uploaded after 6 dekads have passed"), but the name does not tell you which version you have.

This matters when you

- compare a recent dekad with the same dekad of past years: one is near-real-time, the others are final;
- test whether a layer could have *warned* of something: the final version is smoothed with images taken after the dekad, which nobody had at the time;
- want others to be able to repeat your work: they may download a different file under the same name.

In the example above (Gezira Scheme, Sudan, 11-20 October 2026) the two versions correlate at 0.996 and look alike, yet 12% of the pixels differ by 0.5 mm per day or more.

## Install

**QGIS 3.26 or later:** download the ZIP from *Releases*, then *Plugins > Manage and Install Plugins > Install from ZIP*. The tool appears in the Processing Toolbox under *WaPOR Layer Status*.

**ArcGIS Pro 3:** download the repository and add `WaPOR Layer Status.pyt` in the Catalog pane (*Toolboxes > Add Toolbox*). Keep it next to the folder `wapor_layer_status`. No extension is needed.

**Command line:** Python 3.9 or later, nothing to install.

## Use

1. Choose a product, for example `L3-AETI-D` (actual evapotranspiration, 20 m).
2. For level 3 give the three-letter code of the area, for example `GEZ`.
3. Give the first and the last dekad, for example `2026-10-D1` and `2026-12-D2` (`D1` = days 1-10, `D2` = 11-20, `D3` = 21 to the end of the month).
4. Optional: choose a folder to keep copies. Run the tool again later: a new version is saved beside the old one.

```
> python wapor_layer_status/core.py L3-AETI-D GEZ 2026-10-D1 2026-11-D1 --csv status.csv --keep archive
L3-AETI-D GEZ 2026-10-D1 written 2026-12-15 (66 days after) final
L3-AETI-D GEZ 2026-10-D2 written 2026-12-28 (69 days after) final
L3-AETI-D GEZ 2026-10-D3 written 2026-11-04 (4 days after) near-real-time
L3-AETI-D GEZ 2026-11-D1 written 2026-11-15 (5 days after) near-real-time
4 layers: 2 near-real-time, 2 final, 0 unclear
```

The table also holds the size, the MD5 checksum and the address of each file, so you can state exactly which files a study used.

Products: AETI, T, E, I, NPP and RSM of levels 1, 2 and 3, dekadal.

### Compare two versions (ArcGIS Pro)

The toolbox also has *Compare two versions of a layer*. It subtracts an older copy from a newer one, saves the difference as a raster and reports the correlation, the mean difference and the share of pixels that changed. It works with any two single-band rasters of the same extent, pixel size and coordinate system; both are read into memory, so do not use it on whole level 1 and 2 layers. Two copies of one layer to try it on are in `sample_data.zip` under *Releases*; expected result: 11.9% of the pixels changed by 0.5 mm per day or more, correlation 0.996.

## How it decides, and how far to trust it

FAO's files carry no version flag, so the status is derived from two signs:

| | near-real-time | final |
|---|---|---|
| file written after the end of the dekad | less than 30 days | 60 days or more |
| NDVI quality layer of the dekad | missing | present |

If the signs do not agree the tool says `unclear`. On 30 December 2026 they agreed for 11,251 of the 11,271 AETI layers of the three levels; the other 20 are level 3 layers of three areas (NAJ, SAN, THR).

- The rule was derived from the files on the server. It is not a statement by FAO, and it fails if FAO changes its way of working.
- The tool sees only the version that is on the server now. A near-real-time version that FAO has already replaced cannot be recovered.
- Level 1 and 2 layers are large (up to about 2 GB each).

## Test

`python test_core.py` (no network needed). For the comparison: `python test_toolbox.py` with ArcGIS Pro's Python.

## Licence and data

Code: MIT. The code contains no WaPOR data; the picture above and `sample_data.zip` are FAO WaPOR v3 data (CC BY 4.0). Not made or endorsed by FAO.

Author: Rashid Hegazi, [ORCID 0009-0003-1063-0372](https://orcid.org/0009-0003-1063-0372)
