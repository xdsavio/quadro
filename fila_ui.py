"""Controles da fila do Quadro."""
from pathlib import Path
import threading
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QAbstractItemView,QMessageBox,QProgressBar,QPushButton
import fila
import media
import legendas
from ipad import BOOKS,VLC


class Queue:
    def queue_setup(self, pane):
        self.rebuilding = False
        self.stopping = threading.Event()
        self.statefile = fila.state_path('fila.json')
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.save_queue)
        self.estimate_timer = QTimer(self)
        self.estimate_timer.setSingleShot(True)
        self.estimate_timer.timeout.connect(self.refresh_estimate)
        self.profile.currentIndexChanged.connect(self.queue_changed)
        self.place.currentIndexChanged.connect(self.queue_changed)
        header = self.table.verticalHeader()
        header.show()
        header.setFixedWidth(46)
        header.setSectionsMovable(True)
        header.setFirstSectionMovable(True)
        header.setToolTip('Arraste o número para mover esta linha')
        header.sectionMoved.connect(self.order_changed)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)

    def rows(self):
        return [dict(file=str(f),subtitles=list(map(str,subs)),title=self.table.cellWidget(i,1).text(),
                     kind=self.table.cellWidget(i,2).currentText()) for i,(f,subs) in enumerate(self.pending)]

    def queue_changed(self,*args):
        if self.rebuilding:return
        self.save_timer.start(250)
        self.estimate_timer.start(300)

    def save_queue(self):
        if self.rebuilding or not self.persist_enabled:return
        try:
            fila.persist(self.statefile,dict(items=[r for i,r in enumerate(self.rows()) if i not in getattr(self,'finished_rows',())],profile=self.profile.currentText(),
                                              destination=self.place.currentText(),margin=self.margin))
        except OSError:
            self.log.setText('Não foi possível gravar a fila no PC.')

    def restore_queue(self):
        if not self.persist_enabled:return
        state=fila.load(self.statefile)
        items=state.get('items')
        if not isinstance(items,list) or not items:return
        self.saved_destination=state.get('destination')
        if state.get('margin') in (0,3,6,9):self.margin=state['margin']
        self.rebuilding=True
        try:
            self.profile.setCurrentText(str(state.get('profile','Normal')))
            for value in items:
                if not isinstance(value,dict):continue
                try:
                    f=Path(value['file'])
                    subs=[Path(v) for v in value['subtitles']]
                    if not f.is_absolute() or f.suffix.lower() not in media.FORMATS:continue
                    if not all(p.is_absolute() and p.suffix.lower() in legendas.SUBS for p in subs):continue
                    self.add_row(f,subs,value)
                except (KeyError,TypeError,ValueError,OSError):continue
        finally:
            self.rebuilding=False
        if self.pending:
            self.counter()
            self.change(4)
            self.log.setText('Fila recuperada. Confira os títulos antes de continuar.')

    def order_changed(self,logical,old,new):
        if self.rebuilding or self.busy or old==new:return
        head=self.table.verticalHeader()
        self.rebuilding=True
        try:
            head.moveSection(new,old)
            rows=self.rows()
            rows.insert(new,rows.pop(old))
            self.table.setRowCount(0)
            self.pending.clear()
            for value in rows:
                self.add_row(Path(value['file']),list(map(Path,value['subtitles'])),value)
            self.table.setCurrentCell(new,0)
            self.table.selectRow(new)
        finally:
            self.rebuilding=False
        self.queue_changed()

    def shift(self,offset):
        i=self.table.currentRow()
        if i>=0 and 0<=i+offset<len(self.pending):
            self.table.verticalHeader().moveSection(i,i+offset)

    def refresh_estimate(self):
        if not self.pending:
            self.estimate.clear()
            return
        if self.busy or self.video_job or self.waiting:
            self.estimate_timer.start(400)
            return
        total=0
        unknown=0
        scanned=0
        for i,(f,subs) in enumerate(self.pending):
            try:
                if not all(p.is_file() for p in subs):raise FileNotFoundError
                stat=f.stat()
                k=(f,stat.st_mtime_ns,stat.st_size,self.profile.currentText())
                if k not in self.estimates:
                    if scanned>=2:
                        self.estimate.setText(f'Estimando tamanho · {i}/{len(self.pending)}')
                        self.estimate_timer.start(35)
                        return
                    scanned+=1
                    try:self.estimates[k]=fila.estimate(f,k[-1])[1]
                    except Exception:self.estimates[k]=None
                if self.estimates[k] is None:raise ValueError
                total+=self.estimates[k]
                msg='Estimativa de saída · '+media.size(self.estimates[k])
            except Exception:
                unknown+=1
                msg='Arquivo ou legenda indisponível para estimativa'
            self.table.item(i,0).setToolTip(str(f)+'\n'+msg)
        estimate='≈ '+media.size(total) if total else ''
        if unknown:estimate+=f'   ·   {unknown} sem estimativa'
        if 'free' in self.info and total+500000000>self.info['free']:
            estimate+='   ·   Pode faltar espaço no iPad'
        self.estimate.setText(estimate.strip())

    def add_row(self,f,subs,saved=None):
        from PySide6.QtWidgets import QTableWidgetItem,QLineEdit,QComboBox
        i=len(self.pending)
        self.pending.append((f,subs))
        t=self.table
        t.insertRow(i)
        src=QTableWidgetItem(f.name)
        src.setFlags(src.flags() & ~Qt.ItemIsEditable)
        t.setItem(i,0,src)
        title=str(saved['title']) if saved else media.clean(f.stem)
        edit=QLineEdit(title)
        edit.setClearButtonEnabled(True)
        t.setCellWidget(i,1,edit)
        fmt=QComboBox()
        if f.suffix.lower() in legendas.VIDEOS:
            fmt.addItem('Vídeo')
        else:
            fmt.addItems(['HQ','Mangá'])
            if not saved:
                try:
                    if media.direction(f)=='manga':fmt.setCurrentIndex(1)
                except Exception:pass
        if saved:fmt.setCurrentText(str(saved.get('kind','HQ')))
        t.setCellWidget(i,2,fmt)
        edit.textChanged.connect(self.queue_changed)
        fmt.currentIndexChanged.connect(self.queue_changed)
        progress=QProgressBar()
        progress.setRange(0,100)
        progress.setStyleSheet('QProgressBar{margin:12px 5px;border-radius:6px;background:#292c36;color:#fff;font-size:12px;font-weight:600} QProgressBar::chunk {background:#8c4339;border-radius:6px}')
        progress.setValue(0)
        progress.setAlignment(Qt.AlignCenter)
        progress.setFormat('Na fila')
        t.setCellWidget(i,3,progress)

    def progress_text(self,text):
        parts=text.split('|',2)
        if len(parts)==3 and parts[0].isdigit():
            i=int(parts[0])
            bar=self.table.cellWidget(i,3)
            if bar:
                value=int(parts[1])
                bar.setValue(max(0,value))
                bar.setFormat('Pendente' if value<0 else '%p%')
                if value==100 and self.persist_enabled:
                    self.finished_rows.add(i)
                    self.save_queue()
            text=parts[2]
        self.log.setText(text)

    def cancel_queue(self):
        self.stopping.set()
        self.stop_queue.setEnabled(False)
        self.log.setText('Interrompendo ao terminar a operação em andamento…')

    def execute_queue(self,todo,usb,uid,destination,output):
        profile=self.profile.currentText()
        margin=self.margin
        self.stopping.clear()
        self.stop_queue.setEnabled(True)
        self.stop_queue.show()
        self.save_queue()
        self.finished_rows=set()
        for i in range(len(self.pending)):
            bar=self.table.cellWidget(i,3)
            bar.setValue(0)
            bar.setFormat('Na fila')
        def process(report):
            return fila.process(todo,profile,output,destination,uid if usb else None,self.stopping,report,margin)
        def done(data):
            self.stop_queue.hide()
            good,bad,cancelled=data
            self.finished_rows.clear()
            self.pop(good)
            self.save_queue()
            if bad:
                box=QMessageBox(self)
                box.setWindowTitle('Itens pendentes')
                box.setTextFormat(Qt.PlainText)
                box.setText('\n'.join(bad[:4]))
                box.setDetailedText('\n'.join(bad))
                box.exec()
            if not self.pending:
                self.change((3 if todo[0][3]=='Vídeo' else (2 if destination==BOOKS else 1)) if usb else 0)
            if usb and not cancelled:self.sync()
            else:self.log.setText('Fila interrompida. Os itens pendentes foram mantidos.' if cancelled else '')
        def fail(msg):
            self.stop_queue.hide()
            self.log.setText(msg)
        self.task(process,done,fail)
