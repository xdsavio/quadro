"""Prévia das páginas convertidas, com as mesmas regras de corte e compressão."""
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox,QDialog,QHBoxLayout,QLabel,QPushButton,
    QScrollArea,QSpinBox,QVBoxLayout,QMessageBox)
import fila
import leitor
import media


def sample(path,mode,profile,index,margin):
    count,_=fila.estimate(path,profile)
    with TemporaryDirectory() as td:
        result=leitor.convert(path,light=profile=='Leve',adaptive=profile=='Adaptativo',
                              margin=margin,order=mode,output_dir=Path(td),sample=index,custom_title='Página')
        with leitor.pdf.open(result) as doc:
            pages=[page.get_pixmap().tobytes('png') for page in doc]
        return pages,result.stat().st_size*count,count


class Preview(QDialog):
    def __init__(self,parent,path,mode):
        super().__init__(parent)
        self.setWindowTitle('Prévia · '+path.name)
        self.resize(862, min(parent.screen().availableGeometry().height()-70,790))
        self.path=path
        self.mode=mode
        self.pages=[]
        self.part=0
        layout=QVBoxLayout(self)
        top=QHBoxLayout()
        self.page=QSpinBox()
        self.page.setRange(1,1)
        self.page.setPrefix('Página ')
        self.profile=QComboBox()
        self.profile.addItems(['Normal','Leve','Adaptativo'])
        self.profile.setCurrentText(parent.profile.currentText())
        self.margin=QComboBox()
        self.margin.addItems(['Sem recorte','Margem até 3%','Margem até 6%','Margem até 9%'])
        self.margin.setCurrentIndex(parent.margin//3)
        self.zoom=QPushButton('100%')
        self.zoom.setCheckable(True)
        self.zoom.clicked.connect(self.draw)
        for obj in (self.page,self.profile,self.margin,self.zoom):top.addWidget(obj)
        layout.addLayout(top)
        self.area=QScrollArea()
        self.area.setAlignment(Qt.AlignCenter)
        self.area.setStyleSheet('background:#090a0d')
        self.image=QLabel()
        self.area.setWidget(self.image)
        layout.addWidget(self.area,1)
        bottom=QHBoxLayout()
        self.info=QLabel()
        self.info.setStyleSheet('color:#b9bbca;font-size:12px')
        self.previous=QPushButton('‹')
        self.next=QPushButton('›')
        self.previous.clicked.connect(lambda:self.turn(-1))
        self.next.clicked.connect(lambda:self.turn(1))
        accept=QPushButton('Usar na fila')
        accept.setObjectName('main')
        accept.clicked.connect(self.accept)
        self.apply=accept
        bottom.addWidget(self.previous)
        bottom.addWidget(self.next)
        bottom.addWidget(self.info,1)
        bottom.addWidget(accept)
        layout.addLayout(bottom)
        self.page.valueChanged.connect(self.reload)
        self.profile.currentIndexChanged.connect(self.reload)
        self.margin.currentIndexChanged.connect(self.reload)
        self.reload()

    def reload(self,*args):
        self.margin.setVisible(self.profile.currentText()=='Adaptativo')
        try:
            self.pages,self.estimate,count=sample(self.path,self.mode,self.profile.currentText(),
                                                  self.page.value()-1,self.margin.currentIndex()*3)
            self.page.setMaximum(count)
            self.page.setSuffix(f' de {count}')
            self.part=0
            self.apply.setEnabled(True)
            self.draw()
        except Exception as exc:
            self.pages=[]
            self.apply.setEnabled(False)
            self.info.setText('Prévia indisponível')
            self.image.setTextFormat(Qt.PlainText)
            self.image.setText(str(exc))
            self.image.adjustSize()

    def turn(self,step):
        if 0<=self.part+step<len(self.pages):
            self.part+=step
        else:
            self.page.setValue(self.page.value()+step)
            if step<0:self.part=max(0,len(self.pages)-1)
        self.draw()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.pages:self.draw()

    def draw(self):
        if not self.pages:return
        pix=QPixmap()
        pix.loadFromData(self.pages[self.part])
        if not self.zoom.isChecked():
            pix=pix.scaled(self.area.viewport().size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.image.setPixmap(pix)
        self.image.resize(pix.size())
        self.previous.setEnabled(self.part>0 or self.page.value()>1)
        self.next.setEnabled(self.part<len(self.pages)-1 or self.page.value()<self.page.maximum())
        side=''
        if len(self.pages)>1:
            order=['esquerda','direita']
            if self.mode=='manga':order.reverse()
            side=f'{self.part+1}ª metade · {order[self.part]}    ·    '
        self.info.setText(side+'≈ '+media.size(self.estimate)+' pela amostra')


def show(window):
    i=window.table.currentRow()
    if i<0:
        i=next((n for n,(f,_) in enumerate(window.pending) if f.suffix.lower() in media.BOOKS),-1)
    if i<0 or window.pending[i][0].suffix.lower() not in media.BOOKS:
        QMessageBox.information(window,'Prévia','Selecione uma HQ ou um mangá.')
        return
    dialog=Preview(window,window.pending[i][0],'manga' if window.table.cellWidget(i,2).currentText()=='Mangá' else 'hq')
    if dialog.exec():
        window.margin=dialog.margin.currentIndex()*3
        window.profile.setCurrentText(dialog.profile.currentText())
        window.queue_changed()
