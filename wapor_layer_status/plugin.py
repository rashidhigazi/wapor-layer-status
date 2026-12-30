from qgis.core import (QgsApplication, QgsProcessingAlgorithm, QgsProcessingException, QgsProcessingParameterEnum,
                       QgsProcessingParameterFileDestination, QgsProcessingParameterFolderDestination, QgsProcessingParameterString,
                       QgsProcessingProvider)

from . import core


class CheckLayers(QgsProcessingAlgorithm):
    def name(self): return "checklayers"
    def displayName(self): return "Check WaPOR layer versions"
    def createInstance(self): return CheckLayers()

    def shortHelpString(self):
        return ("Tells for each dekad whether the WaPOR v3 layer on FAO's server is the near-real-time or the final version, and can keep "
                "a copy of the present version.\n\nFAO replaces a near-real-time layer under the same file name about two months later. "
                "The final layer is smoothed with images taken after the dekad, so a study of early warning must not use it as if it had been known at the time.\n\n"
                "Status is derived from two signs (date of the file, existence of the NDVI quality layer). It is not a statement by FAO.\n\n"
                "Level 1 and 2 layers are large (up to 2 GB each): keep copies of a few dekads only.")

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterEnum("PRODUCT", "Product", core.PRODUCTS, defaultValue=0))
        self.addParameter(QgsProcessingParameterString("AREA", "Level 3 area code (for example GEZ; empty for levels 1 and 2)", "GEZ", optional=True))
        self.addParameter(QgsProcessingParameterString("FIRST", "First dekad (for example 2026-10-D1)"))
        self.addParameter(QgsProcessingParameterString("LAST", "Last dekad"))
        self.addParameter(QgsProcessingParameterFileDestination("TABLE", "Table of versions", "CSV files (*.csv)"))
        self.addParameter(QgsProcessingParameterFolderDestination("ARCHIVE", "Keep copies in this folder", optional=True, createByDefault=False))

    def processAlgorithm(self, parameters, context, feedback):
        def text(key):
            return self.parameterAsString(parameters, key, context).strip()

        table, archive = self.parameterAsFileOutput(parameters, "TABLE", context), text("ARCHIVE")
        try:
            rows = core.check(core.PRODUCTS[self.parameterAsEnum(parameters, "PRODUCT", context)], text("AREA"), text("FIRST"), text("LAST"))
            for i, row in enumerate(rows):
                if feedback.isCanceled():
                    break
                if archive:
                    core.keep(row, archive)
                feedback.pushInfo(core.line(row))
                feedback.setProgress(100 * (i + 1) / len(rows))
            core.write_csv(rows, table)
        except (ValueError, OSError) as error:
            raise QgsProcessingException(str(error)) from error
        feedback.pushInfo(core.summary(rows))
        return {"TABLE": table, "ARCHIVE": archive or None}


class Provider(QgsProcessingProvider):
    def id(self): return "waporlayerstatus"
    def name(self): return "WaPOR Layer Status"
    def loadAlgorithms(self): self.addAlgorithm(CheckLayers())


class WaporLayerStatusPlugin:
    provider = None

    def initProcessing(self):
        self.provider = Provider()
        QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self): self.initProcessing()
    def unload(self): QgsApplication.processingRegistry().removeProvider(self.provider)
