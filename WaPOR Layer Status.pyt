"""ArcGIS Pro toolbox; keep it next to the folder wapor_layer_status."""
import importlib.util
from pathlib import Path

import arcpy

_spec = importlib.util.spec_from_file_location("wapor_core", Path(__file__).parent / "wapor_layer_status" / "core.py")
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)


class Toolbox:
    def __init__(self):
        self.label, self.alias, self.tools = "WaPOR Layer Status", "waporstatus", [CheckLayers]


class CheckLayers:
    def __init__(self):
        self.label = "Check WaPOR layer versions"
        self.description = "Tells whether each dekadal WaPOR v3 layer on FAO's server is the near-real-time or the final version, and can keep a copy."

    def getParameterInfo(self):
        def p(name, label, kind="GPString", need="Required", way="Input", value=None):
            q = arcpy.Parameter(name=name, displayName=label, datatype=kind, parameterType=need, direction=way)
            if value:
                q.value = value
            return q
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
