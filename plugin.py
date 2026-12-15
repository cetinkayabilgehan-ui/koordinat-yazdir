# SPDX-License-Identifier: GPL-2.0-or-later
import csv
import io
from pathlib import Path
from qgis.PyQt.QtCore import QAbstractTableModel, QModelIndex, QLocale, QSettings, QSaveFile, QIODevice, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (QAction, QApplication, QComboBox, QDialog,
    QFileDialog, QHBoxLayout, QLabel, QPushButton, QTableView,
    QVBoxLayout, QAbstractItemView, QHeaderView)
from qgis.core import QgsProject, QgsVectorLayer
from qgis.gui import QgsProjectionSelectionWidget
from .engine import calculate, point_layer

NAME = 'Koordinat Yazdır'


class Plugin:
    def __init__(self, iface):
        self.iface = iface

    def initGui(self):
        self.action = QAction(QIcon(str(Path(__file__).with_name('icon.svg'))), NAME, self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu(NAME, self.action)

    def unload(self):
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginVectorMenu(NAME, self.action)
        self.action.deleteLater()

    def run(self):
        dlg = Panel(self.iface)
        dlg.exec()
        dlg.deleteLater()


class Grid(QAbstractTableModel):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.panel.rows)

    def columnCount(self, parent=QModelIndex()):
        return 4

    def headerData(self, index, orientation, role):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.panel.headers[index]

    def data(self, index, role):
        if index.isValid():
            if role == Qt.DisplayRole:
                return self.panel.format_row(self.panel.rows[index.row()])[index.column()] or '—'
            if role == Qt.TextAlignmentRole:
                return int(Qt.AlignCenter)


class ExportDialog(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        tr = panel.tr2
        self.setWindowTitle(tr('Dışa aktar','Export'))
        self.resize(510,210)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20,18,20,18)
        layout.setSpacing(12)
        layout.addWidget(QLabel(tr('<b>1. Koordinat sistemini seçin (CRS)</b>','<b>1. Choose coordinate system (CRS)</b>')))
        self.selector = QgsProjectionSelectionWidget()
        self.selector.setCrs(panel.crs)
        layout.addWidget(self.selector)
        layout.addWidget(QLabel(tr('<b>2. Dosya türünü seçin</b>','<b>2. Choose file type</b>')))
        line = QHBoxLayout()
        layout.addLayout(line)
        self.buttons = {}
        for ext,name in [('pdf','PDF'),('xlsx','Excel (.xlsx)'),('csv','CSV')]:
            btn = QPushButton(name)
            btn.setMinimumHeight(40)
            btn.setAutoDefault(False)
            btn.clicked.connect(lambda checked=False,e=ext: self.choose(e))
            self.buttons[ext] = btn
            line.addWidget(btn)
        cancel = QPushButton(tr('Vazgeç','Cancel'))
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel,0,Qt.AlignRight)

    def choose(self, ext):
        self.ext = ext
        self.accept()


class Panel(QDialog):
    def __init__(self, iface, lang=None):
        super().__init__(iface.mainWindow())
        self.source = iface.activeLayer()
        locale = lang or QSettings().value('locale/userLocale', QLocale().name())
        tr = self.tr2 = lambda a,b: a if str(locale).lower().startswith('tr') else b
        self.setWindowTitle(NAME)
        self.resize(730,550)
        self.setStyleSheet("""
            QPushButton {padding:7px 13px; border-radius:5px; background:#e3eeed; color:#124940}
            QPushButton:hover {background:#c6e5dd}
            QPushButton#primary {background:#10685e;color:white;font-weight:bold}
            QPushButton:disabled, QPushButton#primary:disabled {color:#79878b;background:#e7ebee}
            QHeaderView::section {background:#213d4b;color:white;padding:7px;border:none}
            QTableView {background:white;alternate-background-color:#f1f7f6;color:#183342;
                selection-background-color:#c5e8df;selection-color:#113835;border:1px solid #d3dede}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18,16,18,16)
        layout.setSpacing(12)
        title = QLabel(tr('Köşe koordinatları','Vertex coordinates'))
        title.setStyleSheet('font-size:19px;font-weight:bold')
        layout.addWidget(title)
        self.crs = self.source.crs() if isinstance(self.source,QgsVectorLayer) else QgsProject.instance().crs()
        self.rows = []
        self.headers = ['No','X','Y',tr('Mesafe (m)','Distance (m)')]
        self.info = QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.table = QTableView()
        self.grid = Grid(self)
        self.table.setModel(self.grid)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0,QHeaderView.Fixed)
        header.resizeSection(0,68)
        layout.addWidget(self.table)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.stylebox = QComboBox()
        self.stylebox.addItems(tr(['Daire','Kare','Baklava','Üçgen'],['Circle','Square','Diamond','Triangle']))
        buttons.addWidget(self.stylebox)
        self.actions = []
        for label,slot in [(tr('Noktaları ekle','Add points'),self.add),
                           (tr('Kopyala','Copy'),self.copy),(tr('Dışa aktar…','Export…'),self.export)]:
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            buttons.addWidget(button)
            self.actions.append(button)
            if len(self.actions)==1:
                buttons.addStretch()
        self.actions[2].setObjectName('primary')
        self.stylebox.currentIndexChanged.connect(self.restyle)
        self.refresh()

    def restyle(self):
        self.actions[0].setEnabled(bool(self.rows))

    def refresh(self):
        try:
            self.load(self.crs)
        except Exception as exc:
            self.grid.beginResetModel()
            self.rows = []
            self.grid.endResetModel()
            self.status.clear()
            self.info.setText(str(exc))
            for button in self.actions:
                button.setEnabled(False)

    def load(self, crs):
        rows = calculate(self.source,crs,self.tr2)
        self.grid.beginResetModel()
        self.rows = rows
        self.crs = crs
        self.prec = 7 if crs.isGeographic() else 3
        self.grid.endResetModel()
        self.info.setText('    ·    '.join([self.source.name(),str(len(rows))+self.tr2(' nokta',' vertices'),
                                          crs.authid() or crs.description()]))
        self.status.setText(self.tr2('Mesafe bir sonraki noktaya kadardır.','Distance is to the next vertex.'))
        for button in self.actions:
            button.setEnabled(True)

    def format_row(self, row):
        n,x,y,d = row
        return [str(n),f'{x:.{self.prec}f}',f'{y:.{self.prec}f}',f'{d:.3f}' if d is not None else '']

    def formatted(self):
        return map(self.format_row,self.rows)

    def data(self,delimiter):
        stream = io.StringIO()
        writer = csv.writer(stream,delimiter=delimiter)
        writer.writerow(self.headers)
        writer.writerows(self.formatted())
        return stream.getvalue()

    def copy(self):
        QApplication.clipboard().setText(self.data('\t'))
        self.status.setText(self.tr2('Kopyalandı','Copied'))

    def export(self):
        dlg = ExportDialog(self)
        try:
            if not dlg.exec():
                return
            self.load(dlg.selector.crs())
            self.save(dlg.ext)
        except Exception as exc:
            self.status.setText(str(exc))
        finally:
            dlg.deleteLater()

    def save(self, ext):
        from . import reports
        label = ext.upper() if ext!='xlsx' else 'Excel'
        path,_ = QFileDialog.getSaveFileName(self,label,'vertices_'+self.crs.authid().replace(':','_')+'.'+ext,f'{label} (*.{ext})')
        if path:
            if not path.lower().endswith('.'+ext):
                self.status.setText(self.tr2('Dosya uzantısı gerekli','Required extension')+' .'+ext)
                return
            target = QSaveFile(path)
            headers = self.headers
            crs = self.crs
            try:
                if ext=='pdf':
                    title = self.tr2('Köşe koordinatları','Vertex coordinates')+'   /   '+self.source.name()
                    subtitle = self.info.text()
                    data = reports.pdf(title,subtitle,headers,list(self.formatted()))
                elif ext=='xlsx':
                    data = reports.xlsx(headers,self.formatted(),crs.authid() or crs.toWkt(),self.prec)
                else:
                    data = self.data(';').encode('utf-8-sig')
            except Exception as exc:
                self.status.setText(str(exc))
                return
            if not target.open(QIODevice.OpenModeFlag.WriteOnly) or target.write(data)!=len(data) or not target.commit():
                self.status.setText(target.errorString())
                return
            self.status.setText(label+self.tr2(' kaydedildi',' saved'))

    def add(self):
        try:
            out = point_layer(self.rows,self.crs,self.stylebox.currentIndex(),NAME+' · '+self.source.name())
            QgsProject.instance().addMapLayer(out)
            self.actions[0].setEnabled(False)
            self.status.setText(self.tr2('Geçici katman eklendi','Temporary layer added'))
        except Exception as exc:
            self.status.setText(str(exc))
