from qgis.core import QgsMarkerSymbol
STYLES = [('circle','#10685e'),('square','#204589'),('diamond','#983f14'),('triangle','#713491')]

def marker(i):
    shape,color=STYLES[i]
    return QgsMarkerSymbol.createSimple(dict(name=shape,color='white',outline_color=color,outline_width='0.55',size=['3.6','3.4','4.3','4.6'][i]))
