"""ArcGIS Pro toolbox; keep it next to the folder wapor_layer_status."""
import importlib.util
from pathlib import Path

import arcpy
import numpy as np

_spec = importlib.util.spec_from_file_location("wapor_core", Path(__file__).parent / "wapor_layer_status" / "core.py")
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)


class Toolbox:
    def __init__(self):
        self.label, self.alias, self.tools = "WaPOR Layer Status", "waporstatus", [CheckLayers, CompareVersions]


def _param(name, label, kind="GPString", need="Required", way="Input", value=None):
    q = arcpy.Parameter(name=name, displayName=label, datatype=kind, parameterType=need, direction=way)
    if value is not None:
        q.value = value
    return q


class CheckLayers:
    def __init__(self):
        self.label = "Check WaPOR layer versions"
        self.description = "Tells whether each dekadal WaPOR v3 layer on FAO's server is the near-real-time or the final version, and can keep a copy."

    def getParameterInfo(self):
        p = _param
        params = [p("product", "Product", value=core.PRODUCTS[0]), p("area", "Level 3 area code (empty for levels 1 and 2)", need="Optional", value="GEZ"),
                  p("first", "First dekad (for example 2026-10-D1)"), p("last", "Last dekad"),
                  p("table", "Table of versions (.csv)", "DEFile", way="Output"), p("archive", "Keep copies in this folder", "DEFolder", "Optional")]
        params[0].filter.list = core.PRODUCTS
        params[4].filter.list = ["csv"]
        return params

    def execute(self, parameters, messages):
        product, area, first, last, table, archive = (q.valueAsText for q in parameters)
        try:
            rows = core.check(product, area, first, last)
            for row in rows:
                if archive:
                    core.keep(row, archive)
                messages.addMessage(core.line(row))
            core.write_csv(rows, table)
        except (ValueError, OSError) as error:
            messages.addErrorMessage(str(error))
            raise arcpy.ExecuteError from error
        messages.addMessage(core.summary(rows))


def difference(old, new, old_empty, new_empty, scale, limit):
    """Newer minus older in map units (NaN where either is empty), share of pixels changed by the limit or more, correlation."""
    good = np.ones(old.shape, bool)
    for a, empty in ((old, old_empty), (new, new_empty)):
        good &= np.isfinite(a) & (True if empty is None else a != empty)
    if not good.any():
        raise ValueError("The two layers have no pixels in common.")
    a, b = old[good].astype("float64") * scale, new[good].astype("float64") * scale
    out = np.full(old.shape, np.nan, "float32")
    out[good] = b - a
    r = float(np.corrcoef(a, b)[0, 1]) if a.std() and b.std() else float("nan")
    return out, float((np.abs(b - a) >= limit - 1e-9).mean()), r


class CompareVersions:
    def __init__(self):
        self.label = "Compare two versions of a layer"
        self.description = "Subtracts an older copy of a layer from a newer copy and reports how many pixels changed. Needs no extension."

    def getParameterInfo(self):
        p = _param
        return [p("older", "Older copy", "GPRasterLayer"), p("newer", "Newer copy", "GPRasterLayer"),
                p("scale", "Scale factor (0.1 for WaPOR evapotranspiration)", "GPDouble", value=0.1),
                p("limit", "Count a pixel as changed from (map units)", "GPDouble", value=0.5),
                p("out", "Difference raster (newer minus older)", "DERasterDataset", way="Output")]

    def execute(self, parameters, messages):
        try:
            a, b = (arcpy.Raster(q.valueAsText) for q in parameters[:2])
            same = lambda r: (r.width, r.height, round(r.extent.XMin, 3), round(r.extent.YMin, 3), r.spatialReference.factoryCode)
            if a.bandCount != 1 or b.bandCount != 1 or same(a) != same(b):
                raise ValueError("The two copies must have one band, the same extent, pixel size and coordinate system.")
            # shortcut: both rasters are read into memory, read in blocks before using it on level 1 and 2 layers
            out, share, r = difference(arcpy.RasterToNumPyArray(a), arcpy.RasterToNumPyArray(b), a.noDataValue, b.noDataValue,
                                       parameters[2].value, parameters[3].value)
            raster = arcpy.NumPyArrayToRaster(np.where(np.isnan(out), -9999, out).astype("float32"), arcpy.Point(a.extent.XMin, a.extent.YMin),
                                              a.meanCellWidth, a.meanCellHeight, -9999)
            arcpy.management.DefineProjection(raster, a.spatialReference)
            raster.save(parameters[4].valueAsText)
        except (ValueError, MemoryError) as error:
            messages.addErrorMessage(str(error) or "The layers are too large to compare in memory.")
            raise arcpy.ExecuteError from error
        messages.addMessage(f"Pixels compared: {int(np.isfinite(out).sum()):,}")
        messages.addMessage(f"Changed by {parameters[3].value:g} or more: {share:.1%}")
        messages.addMessage(f"Mean difference (newer minus older): {float(np.nanmean(out)):.2f}")
        messages.addMessage(f"Correlation: {r:.3f}")
