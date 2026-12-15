# SPDX-License-Identifier: GPL-2.0-or-later
from io import BytesIO
from html import escape
from zipfile import ZipFile, ZIP_DEFLATED
from qgis.PyQt.QtCore import QBuffer, QIODevice, QRect, Qt
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPdfWriter, QPageSize


def pdf(title, subtitle, headers, rows):
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setResolution(144)
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setTitle(title)
    painter = QPainter(writer)
    if not painter.isActive():
        raise RuntimeError('PDF')
    w, h = writer.width(), writer.height()
    widths = [int(w*x/100) for x in (14,31,31,24)]
    count = (h-235)//36
    pages = (len(rows)+count-1)//count

    def draw(x,y,width,height,text,size,color,bold=False):
        font = QFont('Arial')
        font.setBold(bold)
        font.setPixelSize(size)
        painter.setFont(font)
        while painter.fontMetrics().horizontalAdvance(text)>width-6 and size>7:
            size -= 1
            font.setPixelSize(size)
            painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(QRect(x,y,width,height),Qt.AlignmentFlag.AlignCenter,
                         painter.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,width-6))

    try:
        for page in range(pages):
            if page and not writer.newPage():
                raise RuntimeError('PDF page')
            painter.fillRect(0,0,w,6,QColor('#10685e'))
            draw(0,16,w,52,title,32,'#15394b',True)
            draw(0,72,w,36,subtitle,19,'#10685e')
            start = page*count
            for j,row in enumerate([headers]+rows[start:start+count]):
                y = 130+j*36
                bg = '#213d4b' if not j else ('#eef6f4' if j%2 else '#ffffff')
                painter.fillRect(0,y,w,36,QColor(bg))
                x = 0
                for width,value in zip(widths,row):
                    draw(x,y,width,36,value or '—',17,'white' if not j else '#132f40',not j)
                    x += width
            painter.fillRect(0,h-49,w,2,QColor('#10685e'))
            draw(0,h-42,w,38,f'Koordinat Yazdır     /     {page+1} · {pages}',17,'#10685e')
    finally:
        painter.end()
    del writer
    return bytes(buffer.data())


def xlsx(headers, rows, crs, precision):
    # Office Open XML with inline text and typed numeric cells.
    stream = BytesIO()
    main = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    def links(items):
        return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+
                ''.join(f'<Relationship Id="rId{i}" Type="{rel}/{k}" Target="{v}"/>' for i,(k,v) in enumerate(items,1))+'</Relationships>')
    with ZipFile(stream,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>''')
        z.writestr('_rels/.rels',links([('officeDocument','xl/workbook.xml')]))
        z.writestr('xl/_rels/workbook.xml.rels',links([('worksheet','worksheets/sheet1.xml'),('styles','styles.xml')]))
        sheet_name = crs.replace(':',' ') if crs.startswith('EPSG:') and crs[5:].isdigit() else 'Koordinat Yazdır'
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="{sheet_name}" sheetId="1" r:id="rId1"/></sheets></workbook>')
        fmt = '0'+('.'+'0'*precision if precision else '')
        z.writestr('xl/styles.xml',f'''<styleSheet xmlns="{main}">
<numFmts count="3"><numFmt numFmtId="164" formatCode="{fmt}"/><numFmt numFmtId="165" formatCode="0.000"/><numFmt numFmtId="166" formatCode="0.0000"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF10685E"/></patternFill></fill></fills>
<borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5"><xf xfId="0"/><xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1"/>
<xf xfId="0" numFmtId="164" applyNumberFormat="1"/><xf xfId="0" numFmtId="165" applyNumberFormat="1"/><xf xfId="0" numFmtId="166" applyNumberFormat="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''')
        sheet = [f'<worksheet xmlns="{main}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>']
        for i,width in enumerate([12,25,25,20],1):
            sheet.append(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>')
        sheet.append('</cols><sheetData>')
        for n,row in enumerate(rows,2):
            if n>1048576:
                raise ValueError('Excel: 1,048,575 rows maximum')
            if n==2:
                sheet.append('<row r="1" ht="24" customHeight="1">'+''.join(
                    f'<c r="{c}1" s="1" t="inlineStr"><is><t>{escape(v, quote=False)}</t></is></c>' for c,v in zip('ABCD',headers))+'</row>')
            sheet.append(f'<row r="{n}">')
            for c,v,s in zip('ABCD',row,[0,2,2,3]):
                if v:
                    sheet.append(f'<c r="{c}{n}" s="{s}"><v>{v}</v></c>')
            sheet.append('</row>')
        sheet.append(f'</sheetData><autoFilter ref="A1:D{n}"/></worksheet>')
        z.writestr('xl/worksheets/sheet1.xml',''.join(sheet))
    return stream.getvalue()
