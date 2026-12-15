# SPDX-License-Identifier: GPL-2.0-or-later
import math
from qgis.core import (Qgis, QgsCoordinateTransform, QgsDistanceArea, QgsFeature,
                       QgsField, QgsGeometry, QgsPalLayerSettings, QgsProject,
                       QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes,
                       QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsWkbTypes)
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtGui import QColor
from .style import marker

FIELDS = ('id','X','Y','dist_m')


def calculate(layer, crs, tr):
    if not layer or not isinstance(layer, QgsVectorLayer) or not layer.selectedFeatureCount():
        raise ValueError(tr('Çizgi veya poligon seçin.', 'Select lines or polygons.'))
    if not layer.crs().isValid() or not crs.isValid():
        raise ValueError(tr('Geçerli KRS gerekli.', 'Valid CRS required.'))
    project = QgsProject.instance()
    transform = QgsCoordinateTransform(layer.crs(), crs, project)
    geod = crs.isGeographic()
    unit = crs.mapUnits()
    if not geod and (unit in (Qgis.DistanceUnit.Unknown, Qgis.DistanceUnit.Degrees)
                     or crs.type() != Qgis.CrsType.Projected):
        raise ValueError(tr('Coğrafi veya izdüşümlü KRS seçin.', 'Choose geographic or projected CRS.'))
    measure = QgsDistanceArea()
    measure.setSourceCrs(crs, project.transformContext())
    if geod and not measure.setEllipsoid(crs.ellipsoidAcronym()):
        raise ValueError(tr('Elipsoid bulunamadı.', 'Missing ellipsoid.'))
    scale = QgsUnitTypes.fromUnitToUnitFactor(unit, Qgis.DistanceUnit.Meters) if not geod else 1
    rows = []
    for feat in sorted(layer.getSelectedFeatures(), key=lambda f: f.id()):
        geom = feat.geometry()
        poly = geom.type() == Qgis.GeometryType.Polygon
        if (geom.isEmpty() or QgsWkbTypes.isCurvedType(geom.wkbType())
                or geom.type() not in (Qgis.GeometryType.Line, Qgis.GeometryType.Polygon)
                or (poly and not geom.isGeosValid())):
            raise ValueError(tr('Boş, geçersiz veya desteklenmeyen geometri', 'Empty, invalid or unsupported geometry') + f' · FID {feat.id()}')
        if poly:
            parts = geom.asMultiPolygon() if geom.isMultipart() else [geom.asPolygon()]
        else:
            lines = geom.asMultiPolyline() if geom.isMultipart() else [geom.asPolyline()]
            parts = [[line] for line in lines]
        for part, rings in enumerate(parts, 1):
            for ring, path in enumerate(rings):
                # Poligon kapanışını yalnızca ölçüde kullan.
                points = [transform.transform(pt) for pt in path]
                if not all(math.isfinite(p.x()) and math.isfinite(p.y()) for p in points):
                    raise ValueError(tr('Dönüşüm başarısız.', 'Transformation failed.'))
                for j, p in enumerate(points[:-1] if poly else points):
                    d = None
                    if j+1 < len(points):
                        q = points[j+1]
                        d = measure.measureLine(p,q)*scale
                        if not math.isfinite(d):
                            raise ValueError(tr('Ölçüm başarısız.', 'Measurement failed.'))
                    rows.append((len(rows)+1,p.x(),p.y(),d))
    if not rows:
        raise ValueError(tr('Köşe bulunamadı.', 'No vertices.'))
    return rows


def point_layer(rows, crs, style, name):
    out = QgsVectorLayer('Point', name, 'memory')
    out.setCrs(crs)
    provider = out.dataProvider()
    if not provider.addAttributes([QgsField(n, QMetaType.Type.LongLong if i == 0 else QMetaType.Type.Double)
                                   for i,n in enumerate(FIELDS)]):
        raise RuntimeError('Fields')
    out.updateFields()
    features = []
    for row in rows:
        f = QgsFeature(out.fields())
        f.setAttributes(list(row))
        f.setGeometry(QgsGeometry.fromWkt(f'POINT ({row[1]} {row[2]})'))
        features.append(f)
    if not provider.addFeatures(features)[0]:
        raise RuntimeError('Point layer')
    out.updateExtents()
    out.renderer().setSymbol(marker(style))
    settings = QgsPalLayerSettings()
    settings.fieldName = 'id'
    fmt = QgsTextFormat()
    fmt.setSize(9)
    fmt.setColor(QColor('#15283b'))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.9)
    buf.setColor(QColor('white'))
    fmt.setBuffer(buf)
    settings.setFormat(fmt)
    settings.dist = 2.6
    out.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    out.setLabelsEnabled(True)
    return out
