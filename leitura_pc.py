"""Leitor de PDFs locais. Cada documento tem um marcador próprio no PC."""
import hashlib
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QPixmap, QShortcut, QKeySequence
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QScrollArea, QSpinBox, QVBoxLayout)
import fila
import leitor


class Reader(QDialog):
    def __init__(self,parent,path):
        super().__init__(parent)
        self.setWindowTitle('Quadro Reader · '+path.stem)
        self.resize(890,min(880,self.screen().availableGeometry().height()-60))
        self.path=path
        with path.open('rb') as file:
            self.key=hashlib.file_digest(file,'sha256').hexdigest()
        self.book=leitor.pdf.open(path)
        if not len(self.book) or self.book.needs_pass:
            self.book.close()
            raise ValueError('Este PDF está vazio ou protegido por senha.')
        self.storage=fila.state_path('Leitura')/(self.key+'.json')
        saved=fila.load(self.storage)
        self.cached={}
        self.page=0
        self.hidden_bars=False
        frame=QVBoxLayout(self)
        frame.setContentsMargins(0,0,0,0)
        frame.setSpacing(0)
        self.canvas=QScrollArea()
        self.canvas.setStyleSheet('QScrollArea{background:black;border:0}')
        self.canvas.setAlignment(Qt.AlignCenter)
        self.sheet=QLabel()
        self.sheet.setStyleSheet('background:black')
        self.canvas.setWidget(self.sheet)
        self.sheet.installEventFilter(self)
        self.canvas.viewport().installEventFilter(self)
        frame.addWidget(self.canvas,1)
        self.toolbar=QLabel()
        line=QHBoxLayout(self.toolbar)
        self.back=QPushButton('‹')
        self.next=QPushButton('›')
        self.position=QSpinBox()
        self.position.setRange(1,len(self.book))
        self.position.setSuffix(' de '+str(len(self.book)))
        self.position.setAccessibleName('Página')
        self.position.setKeyboardTracking(False)
        self.rtl=QPushButton('Mangá')
        self.zoom=QPushButton('Largura')
        self.full=QPushButton('Tela cheia')
        self.exit=QPushButton('Fechar')
        self.rtl.setCheckable(True)
        self.zoom.setCheckable(True)
        self.rtl.setObjectName('view')
        self.zoom.setObjectName('view')
        self.rtl.setChecked(bool(saved.get('rtl',leitor.layout.pdf_direction(self.book)=='manga')))
        self.back.clicked.connect(lambda:self.turn(-1))
        self.next.clicked.connect(lambda:self.turn(1))
        self.zoom.clicked.connect(self.display)
        self.rtl.clicked.connect(self.save)
        self.rtl.setToolTip('Avançar pela esquerda e voltar pela direita')
        self.position.valueChanged.connect(self.go)
        self.full.clicked.connect(self.toggle)
        self.exit.clicked.connect(self.accept)
        for w in (self.back,self.position,self.next,self.rtl,self.zoom,self.full,self.exit):
            line.addWidget(w)
        frame.addWidget(self.toolbar)
        for key,fn in (('Right',lambda:self.direction(1)),('Left',lambda:self.direction(-1)),
                       ('Space',lambda:self.turn(1)),('F11',self.toggle)):
            shortcut=QShortcut(QKeySequence(key),self)
            shortcut.activated.connect(fn)
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.preload)
        first=saved.get('page')
        self.go(first if type(first) is int and 1<=first<=len(self.book) else 1)
        self.finished.connect(self.dispose)

    def dispose(self,*args):
        self.timer.stop()
        self.cached.clear()
        if not self.book.is_closed:self.book.close()

    def toggle(self):
        if self.isFullScreen():self.showNormal()
        else:self.showFullScreen()

    def direction(self,delta):
        self.turn(-delta if self.rtl.isChecked() else delta)

    def turn(self,delta):
        self.go(self.page+delta)

    def eventFilter(self,widget,event):
        if event.type()==QEvent.MouseButtonRelease and event.button()==Qt.LeftButton:
            pos=self.canvas.viewport().mapFromGlobal(event.globalPosition().toPoint())
            x=pos.x()/max(1,self.canvas.viewport().width())
            if x<.32:self.direction(-1)
            elif x>.68:self.direction(1)
            else:self.toolbar.setVisible(self.toolbar.isHidden())
            return True
        return super().eventFilter(widget,event)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.page:self.display()

    def image(self,n):
        if n not in self.cached:
            page=self.book[n-1]
            factor=1792/max(page.rect.width,page.rect.height)
            pm=QPixmap()
            pm.loadFromData(page.get_pixmap(matrix=leitor.pdf.Matrix(factor,factor)).tobytes('png'))
            if pm.isNull():raise ValueError('Falha ao desenhar a página.')
            self.cached[n]=pm
        return self.cached[n]

    def go(self,n):
        if not 1<=n<=len(self.book):return
        try:self.image(n)
        except Exception as e:
            QMessageBox.warning(self,'Quadro Reader',str(e))
            return
        self.page=n
        self.cached={n:self.cached[n]}
        self.position.blockSignals(True)
        self.position.setValue(n)
        self.position.blockSignals(False)
        self.back.setEnabled(n>1)
        self.next.setEnabled(n<len(self.book))
        self.display()
        self.canvas.verticalScrollBar().setValue(0)
        self.save()
        self.timer.start(230)

    def display(self):
        if self.book.is_closed or not self.page:return
        pm=self.image(self.page)
        rect=self.canvas.contentsRect()
        if self.zoom.isChecked():
            scaled=pm.scaledToWidth(max(1,rect.width()-15),Qt.SmoothTransformation)
        else:
            scaled=pm.scaled(rect.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.sheet.setPixmap(scaled)
        self.sheet.resize(scaled.size())

    def preload(self):
        if not self.book.is_closed and self.page<len(self.book):
            try:self.image(self.page+1)
            except Exception:pass

    def save(self):
        try:
            fila.persist(self.storage,dict(page=self.page,total=len(self.book),rtl=self.rtl.isChecked()))
        except OSError:
            self.setWindowTitle('Quadro Reader · Não foi possível salvar a página')


def open_local(parent,path):
    try:dialog=Reader(parent,Path(path))
    except Exception as exc:
        QMessageBox.warning(parent,'Quadro Reader',str(exc))
        return
    dialog.exec()
