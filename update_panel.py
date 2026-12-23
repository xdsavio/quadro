"""Atualizações sem bloquear a janela nem manter um serviço do Windows."""
import queue
import sys
import threading
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication,QDialog,QLabel,QMessageBox,QPushButton,QVBoxLayout
import updates


class UpdatePanel:
    def __init__(self,window,rail):
        self.w=window
        self.button=QPushButton('Quadro   ·   '+updates.VERSION)
        self.button.setToolTip("Verificar atualizações")
        self.button.setAccessibleName("Verificar atualizações do Quadro")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setStyleSheet("QPushButton{border:none;background:transparent;color:#abb0c0;font-size:12px;padding:4px} QPushButton:hover{color:#ff9785}")
        self.button.clicked.connect(lambda:self.check(True))
        rail.addWidget(self.button)
        self.result=queue.Queue()
        self.checking=False
        self.release=None
        self.timer=QTimer(window)
        self.timer.timeout.connect(self.poll)
        if updates.location() and len(sys.argv)==1:
            QTimer.singleShot(1200,lambda:self.check(False))
            QTimer.singleShot(3500,updates.cleanup)

    def check(self,manual=False):
        if self.checking:return
        if self.release:
            self.offer()
            return
        self.checking=True
        self.button.setEnabled(False)
        if manual:self.button.setText('Consultando…')
        def fetch():
            try:
                result=updates.latest()
            except Exception as ex:
                result=ex
            self.result.put((result,manual))
        threading.Thread(target=fetch,daemon=True).start()
        self.timer.start(300)

    def poll(self):
        if self.w.busy or QApplication.activeModalWidget() is not None:return
        try:result,manual=self.result.get_nowait()
        except queue.Empty:return
        self.timer.stop()
        self.checking=False
        self.button.setEnabled(True)
        self.button.setText('Quadro   ·   '+updates.VERSION)
        if isinstance(result,Exception):
            msg=str(result) if isinstance(result,updates.UpdateError) else 'Não foi possível consultar o GitHub. Verifique sua conexão e tente de novo.'
            self.button.setToolTip(msg)
            if manual:QMessageBox.information(self.w,'Atualizações',msg)
            return
        self.button.setToolTip('Verificar atualizações')
        if updates.newer(result):
            self.release=result
            self.button.setText('Atualizar para '+result.version)
            if manual or not self.w.pending:self.offer()
        elif manual:
            box=QMessageBox(self.w)
            box.setWindowTitle('Atualizações')
            if result.version==updates.VERSION:
                box.setText('O Quadro está atualizado.\nVersão '+updates.VERSION)
            else:
                box.setText(f'Versão local {updates.VERSION}\nVersão publicada {result.version}')
            history=box.addButton('Histórico',QMessageBox.ActionRole)
            box.addButton('Fechar',QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton()==history:QDesktopServices.openUrl(QUrl(updates.WEB))

    def offer(self):
        if self.w.pending or self.w.busy or self.w.jobs:
            QMessageBox.information(self.w,'Atualizações','Termine o envio ou retire os arquivos da fila antes de atualizar.')
            return
        r=self.release
        dialog=QDialog(self.w)
        dialog.setWindowTitle('Atualização disponível')
        dialog.setFixedWidth(475)
        layout=QVBoxLayout(dialog)
        layout.setContentsMargins(24,24,24,24)
        layout.setSpacing(16)
        def text(value,style):
            l=QLabel()
            l.setTextFormat(Qt.PlainText)
            l.setText(value)
            l.setStyleSheet(style)
            l.setWordWrap(True)
            layout.addWidget(l)
        text('Quadro '+r.version,'font-size:24px;font-weight:700')
        text(f'Versão instalada {updates.VERSION}   ·   {r.size/1024:.0f} KB','color:#babccc')
        if r.notes:text(r.notes,'font-size:14px')
        text('O Quadro vai reabrir quando a instalação terminar.','color:#babccc')
        history=QPushButton('Histórico de versões')
        history.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(updates.WEB)))
        layout.addWidget(history)
        go=QPushButton('Atualizar agora')
        go.setObjectName('main')
        go.clicked.connect(dialog.accept)
        layout.addWidget(go)
        later=QPushButton('Mais tarde')
        later.clicked.connect(dialog.reject)
        later.setDefault(True)
        layout.addWidget(later)
        if dialog.exec()!=QDialog.Accepted:return
        def fail(ex):
            self.w.log.setText('')
            self.release=None
            self.button.setText('Quadro   ·   '+updates.VERSION)
            QMessageBox.warning(self.w,'Atualização interrompida',ex)
        def prepare(progress):
            try:updates.install(r,progress)
            except updates.UpdateError:raise
            except Exception:
                raise updates.UpdateError('A versão atual foi mantida. Confira a conexão e a permissão de escrita na pasta.') from None
        self.w.task(prepare,lambda _:QTimer.singleShot(150,lambda:QApplication.exit(0)),fail)
