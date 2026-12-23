import asyncio, os, sys, tempfile, re, socket, ipaddress, threading
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgRenderer
import media, legendas, ipad, wifi, leitor
import reader_install
import updates, update_panel, covers, catalogo, previa, progresso, leitura_pc
from colecoes import Collections
from fila_ui import Queue
from media import clean,size,LOCAL
from ipad import SHELF,BOOKS,VLC

ASSETS=Path(__file__).resolve().parent
icons={
'grid':'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
'list':'M4 5h1M4 12h1M4 19h1M9 5h11M9 12h11M9 19h11',
'edit':'M4 16l12-12 4 4-12 12-5 1zM13 7l4 4',
'pc':'M3 4h18v13H3zM8 21h8M12 17v4',
'pad':'M6 2h12q2 0 2 2v16q0 2-2 2H6q-2 0-2-2V4q0-2 2-2M11 19h2',
'book':'M3 4q5-1 9 2 4-3 9-2v15q-5-1-9 2-4-3-9-2zM12 6v15',
'play':'M3 5h18v14H3zM10 9l5 3-5 3z',
'queue':'M4 5h16M4 11h10M4 17h6M18 13v8m-4-4h8',
'refresh':'M20 10a8 8 0 1 0-1 7M20 4v6h-6',
'plus':'M12 4v16M4 12h16',
'search':'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
'folder':'M3 5h7l2 3h9v12H3z',
'wifi':'M2 8q10-9 20 0M5 12q7-6 14 0M8 16q4-3 8 0M12 20h.1'}
def icon(key,color='#c3c4cf',n=20):
    pic=QPixmap(n*3,n*3);pic.fill(Qt.transparent)
    q=QPainter(pic)
    QSvgRenderer(f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{icons[key]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'.encode()).render(q)
    q.end();pic.setDevicePixelRatio(3)
    return QIcon(pic)
def label(s,style='',wrap=False):
    a=QLabel(s);a.setTextFormat(Qt.PlainText);a.setStyleSheet(style);a.setWordWrap(wrap)
    return a
def button(s,action,k=None,style=''):
    b=QPushButton(s);b.setCursor(Qt.PointingHandCursor);b.clicked.connect(action)
    if k:b.setIcon(icon(k,'#201619' if style=='main' else '#c3c4cf'))
    b.setObjectName(style)
    return b
def row(*widgets):
    h=QHBoxLayout();h.setSpacing(10)
    for w in widgets:
        if w is None:h.addStretch()
        elif isinstance(w,QLayout):h.addLayout(w)
        else:h.addWidget(w)
    return h
def col(widget=None,m=0,g=10):
    v=QVBoxLayout(widget);v.setContentsMargins(m,m,m,m);v.setSpacing(g);return v

CSS="""
* {font-family:'Segoe UI'; font-size:14px;color:#f7f6fa}
QWidget {background:transparent}
QMainWindow,QDialog,QMessageBox,QMenu,QComboBox QAbstractItemView{background:#101117}
#side {background:#17181f;border-right:1px solid #282932}
QSpinBox,QPushButton,QComboBox,QLineEdit {background:#282a34;border:1px solid #343641;border-radius:9px;padding:9px 13px;font-weight:600}
QPushButton:hover,QComboBox:hover {background:#363846}
QPushButton:disabled {color:#757781;background:#252630}
QPushButton#main {background:#ff826b;color:#1c1416;border:0px;font-weight:700;padding:11px 17px}
QPushButton#main:hover{background:#ff9b88}
QPushButton#nav {background:transparent;border:none;color:#bdbfcc;text-align:left;padding:11px 14px}
QPushButton#nav:hover {background:#292a34}
QPushButton#nav:checked {background:#422b2d;color:#ff9986;font-weight:700}
QPushButton#danger {color:#ff9583}
QLineEdit {font-weight:400;background:#1f2028;selection-background-color:#853c38}
QLineEdit:focus,QSpinBox:focus,QComboBox:focus {border:1px solid #ff8677}
QComboBox{padding:9px 28px 9px 12px}
QComboBox::drop-down{border:none;width:26px}
QComboBox::down-arrow{image:url("ARROW");width:14px;height:14px}
QComboBox QAbstractItemView{outline:0;selection-background-color:#473034;padding:5px}
QPushButton#view {padding:10px;background:#1f2028}
QPushButton#view:hover {background:#353641}
QPushButton#view:checked {background:#422b2d;border-color:#784239}
#device {background:#20212a;border-radius:13px;border:1px solid #2c2e39}
#device QLabel{font-size:12px}
QPushButton#sync{padding:7px;border-radius:8px;background:#30323e}
QPushButton#sync:hover{background:#424450}
QTableWidget QLineEdit,QTableWidget QComboBox{padding-top:7px;padding-bottom:7px}
QSpinBox {padding:6px 12px}
QTableWidget {border-radius:12px}
QCheckBox{spacing:8px}
QCheckBox::indicator{width:15px;height:15px;border:1px solid #868998;border-radius:4px;background:#252630}
QCheckBox::indicator:checked{background:#ff826b;border:3px solid #623e3e;width:11px;height:11px}
QScrollArea,QTableWidget{border:0}
QScrollBar:vertical {background:transparent;width:9px}
QScrollBar::handle:vertical {background:#41434f;min-height:30px;border-radius:4px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QTableWidget {background:#191a21;alternate-background-color:#1f2028;selection-background-color:#433137;gridline-color:#2a2c36}
QHeaderView::section{background:#25262e;color:#bbbbc7;padding:10px;border:none;text-align:left}
QProgressBar{background:#323340;border-radius:3px;border:0;height:6px}
QProgressBar::chunk{background:#ff826b;border-radius:3px}
QToolTip{background:#282934;color:white;padding:6px;border:1px solid #484953}
""".replace("ARROW",(ASSETS/'seta.svg').as_posix())
MUTED='color:#a5a6b6;font-size:13px'
OVER='color:#9395a8;font-size:11px;font-weight:700;letter-spacing:1.4px'
TITLE='font-size:29px;font-weight:700;letter-spacing:-0.7px'
class Status(QLabel):
    def setText(self,text):
        super().setText(text)
        self.setVisible(bool(text))

def title_for(item):
    name=item.get('title') or Path(item['name']).stem
    if item['area']==BOOKS and item.get('title') and name!=Path(item['name']).stem:return name
    if item['area']==BOOKS and name.endswith('-2') and ' - Retrato' in name:
        name=name[:-2]
    return clean(name) if name==Path(item['name']).stem or ' - Retrato' in name else name

def natural(item):
    return [int(p) if p.isdigit() else p.casefold() for p in re.split(r'(\d+)',item['title'])]

class Compact(QAbstractButton):
    def __init__(self,item,fn):
        super().__init__()
        self.item=item
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(item['title'])
        self.setToolTip(item['name'])
        self.clicked.connect(lambda:fn(item))
        self.setFixedHeight(58)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        h=row()
        h.setContentsMargins(14,5,14,5)
        self.setLayout(h)
        img=self.thumbnail=QLabel()
        img.setFixedSize(38,44)
        img.setAlignment(Qt.AlignCenter)
        video=Path(item['name']).suffix.lower() in legendas.VIDEOS
        img.setPixmap(icon('play' if video else 'book','#ff9680').pixmap(21,21))
        if item.get('cover'):
            pm=QPixmap()
            if pm.loadFromData(item['cover']):
                img.setPixmap(pm.scaled(35,44,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        h.addWidget(img)
        self.textlabel=label('','font-weight:600')
        self.textlabel.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        h.addWidget(self.textlabel,1)
        suffix=str(len(item['members']))+' itens' if 'members' in item else Path(item['name']).suffix[1:].upper()
        if item.get('progress') and not item.get('members'):
            h.addWidget(label(progresso.describe(item['progress']),'color:#7addbc;font-size:12px'))
        for val,wd in [(suffix,60),(size(item['bytes']),85)]:
            l=label(val,MUTED)
            l.setFixedWidth(wd)
            l.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
            h.addWidget(l)
        for w in self.findChildren(QLabel):w.setAttribute(Qt.WA_TransparentForMouseEvents)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.textlabel.setText(self.textlabel.fontMetrics().elidedText(
            self.item['title'],Qt.ElideMiddle,max(10,self.width()-250)))
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        over=self.underMouse() or self.hasFocus()
        p.setPen(QColor('#ac6457') if over else Qt.NoPen)
        p.setBrush(QColor('#292730' if over else '#1b1c24'))
        p.drawRoundedRect(self.rect().adjusted(1,1,-1,-1),10,10)
        p.end()

class Cover(QAbstractButton):
    def __init__(self,item,fn):
        super().__init__();self.item=item;self.pic=QPixmap()
        self.setCursor(Qt.PointingHandCursor);self.setToolTip(item['name'])
        self.setAccessibleName(item['title']);self.clicked.connect(lambda:fn(item))
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        w=self.width()-4;h=self.height()-70
        rect=QRectF(2,2,w,h)
        path=QPainterPath();path.addRoundedRect(rect,10,10);p.setClipPath(path)
        p.fillRect(rect,QColor('#262835'))
        if not self.pic.isNull():
            video=Path(self.item['name']).suffix.lower() in legendas.VIDEOS
            mode=Qt.KeepAspectRatio if video else Qt.KeepAspectRatioByExpanding
            scaled=self.pic.scaled(w,h,mode,Qt.SmoothTransformation)
            p.drawPixmap(2+(w-scaled.width())//2,2+(h-scaled.height())//2,scaled)
        else:
            video=Path(self.item['name']).suffix.lower() in legendas.VIDEOS
            palette=[('#803f4c','#331e35','#ffc09a'),('#34568e','#17213e','#8ce5ff'),
                     ('#265e63','#122934','#86ffe0'),('#614078','#2a1e40','#e9b3ff')]
            a,b,c=palette[sum(map(ord,self.item['title'].split(' - ')[0]))%4]
            grad=QLinearGradient(0,0,w,h)
            grad.setColorAt(0,QColor(a));grad.setColorAt(1,QColor(b));p.fillRect(rect,grad)
            p.setPen(Qt.NoPen)
            for n in range(3):
                p.setBrush(QColor('#18ffffff'))
                p.drawPolygon(QPolygonF([QPointF(w*(.06+n*.34),h+3),QPointF(w*(.39+n*.34),h*.58),
                                         QPointF(w*(.68+n*.34),h*.58),QPointF(w*(.35+n*.34),h+3)]))
            p.setPen(QColor(c))
            ft=QFont('Segoe UI');ft.setPixelSize(11);ft.setBold(True);p.setFont(ft)
            p.drawText(16,26,'VÍDEO' if video else 'QUADRO')
            p.setPen(Qt.white);ft.setPixelSize(min(21,max(14,w//10)));p.setFont(ft)
            p.drawText(QRect(15,39,w-25,h-51),Qt.AlignTop|Qt.TextWordWrap,self.item['title'])
        p.setClipping(False)
        p.setPen(QPen(QColor('#ff8675') if self.underMouse() or self.hasFocus() else QColor('#25ffffff'),2 if self.underMouse() else 1))
        p.drawPath(path);p.setPen(Qt.white);p.setFont(QFont('Segoe UI',10,QFont.DemiBold))
        title=self.item['title'];metrics=p.fontMetrics()
        if metrics.horizontalAdvance(title)>w-6:
            lines=title.split()
            first=''
            while len(lines)>1 and metrics.horizontalAdvance((first+' '+lines[0]).strip())<=w-6:
                first=(first+' '+lines.pop(0)).strip()
            if first:
                p.drawText(3,h+22,first)
                p.drawText(3,h+39,metrics.elidedText(' '.join(lines),Qt.ElideMiddle,w-6))
                h+=17
            else:p.drawText(3,h+22,metrics.elidedText(title,Qt.ElideMiddle,w-6))
        else:p.drawText(3,h+22,title)
        p.setPen(QColor('#a2a5b6'));p.setFont(QFont('Segoe UI',9))
        tag=self.item['name'].split('.')[-1].upper()
        if self.item['area']==SHELF and ' - Leve' in self.item['name']:tag='PDF leve'
        if 'members' in self.item:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor('#e3161820'))
            p.drawRoundedRect(10,10,53,25,7,7)
            p.setPen(QColor('#ff9986'))
            p.drawText(QRect(11,10,51,25),Qt.AlignCenter,'≡  '+str(len(self.item['members'])))
            tag=str(len(self.item['members']))+(' vídeos' if video else ' edições')
            p.setPen(QColor('#ff9986'))
        mark=self.item.get('progress') if not self.item.get('members') else None
        if mark:
            p.setPen(QColor('#7addbc'))
            p.drawText(3,h+42,progresso.describe(mark))
            if progresso.valid(mark):
                p.fillRect(4,int(rect.bottom())-5,int((w-4)*mark['page']/mark['total']),4,QColor('#7addbc'))
        else:p.drawText(3,h+42,tag+'   ·   '+size(self.item['bytes']))
        p.end()

class CoverJob(QThread):
    ready=Signal(str,bytes)
    def __init__(self,uid,items):
        super().__init__()
        self.uid=uid
        self.items=[dict(i) for i in items if covers.needed(i)]
    def run(self):
        try:
            covers.load(self.uid,self.items,self.ready.emit,self.isInterruptionRequested)
        except Exception:
            # O cabo pode ser removido enquanto a biblioteca está aberta.
            # Os itens sem capa voltam à fila na próxima sincronização.
            pass

class LocalVideoJob(CoverJob):
    def __init__(self,key):
        super().__init__('',[])
        self.key=key
    def run(self):
        try:
            image=media.video_art.local(self.key[0],stop=self.isInterruptionRequested)
            if image and not self.isInterruptionRequested():
                self.ready.emit('',image)
        except Exception:
            pass  # Arquivos sem imagem continuam acessíveis pelo título.

class Job(QThread):
    result=Signal(object)
    error=Signal(str)
    status=Signal(str)
    def __init__(self,fn):
        super().__init__();self.fn=fn
    def run(self):
        try:self.result.emit(self.fn(self.status.emit))
        except Exception as e:self.error.emit(str(e) or type(e).__name__)

class Window(Queue, Collections, QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Quadro');self.setWindowIcon(QIcon(str(ASSETS/'Quadro.png')))
        self.resize(1152,min(740,max(600,self.screen().availableGeometry().height()-60)));self.setMinimumSize(890,600);self.setAcceptDrops(True)
        self.persist_enabled=bool(updates.location()) and '--verificar' not in sys.argv and os.getenv('QUADRO_OFFLINE')!='1'
        self.estimates={}
        self.active_group=None
        self.video_job=None;self.video_cards={}
        self.loader=None;self.cover_cards={};self.cover_index={};self.closing=False
        self.info={};self.items=[];self.pending=[];self.cache={};self.page=0;self.jobs=[];self.busy=False
        root=QWidget();self.setCentralWidget(root)
        outer=QHBoxLayout(root);outer.setContentsMargins(0,0,0,0);outer.setSpacing(0)
        side=QFrame();side.setObjectName('side');side.setFixedWidth(218);outer.addWidget(side)
        rail=col(side,16,5);rail.addSpacing(4)
        logo=QLabel();logo.setPixmap(self.windowIcon().pixmap(44,44))
        rail.addLayout(row(logo,label('Quadro','font-size:25px;font-weight:700;letter-spacing:-.7px'),None))
        rail.addSpacing(18);rail.addWidget(label('IPAD',OVER+';padding:7px'))
        self.nav=[None]*5
        for i,k,s in [(2,'book','iBooks'),(3,'play','Vídeos'),(1,'pad','Pasta Leitura'),(0,'pc','Neste PC'),(4,'queue','Fila de envio')]:
            if i==0:
                rail.addSpacing(17);rail.addWidget(label('COMPUTADOR',OVER+';padding:7px'))
            b=button('  '+s,lambda _,i=i:self.change(i),k,'nav')
            colored=b.icon()
            colored.addPixmap(icon(k,'#ff9986').pixmap(20,20),QIcon.Normal,QIcon.On)
            b.setIcon(colored)
            b.setCheckable(True);self.nav[i]=b;rail.addWidget(b)
        rail.addStretch()
        device=QFrame();device.setObjectName('device')
        details=col(device,12,7)
        self.dev=label('○   Desconectado','font-weight:600')
        self.desc=label('','color:#b7bacb;font-size:12px',True)
        self.space=QProgressBar();self.space.setTextVisible(False);self.space.setFixedHeight(5);self.space.hide()
        self.refresh=button(' Sincronizar',self.sync,'refresh','sync')
        self.refresh.setShortcut('F5')
        self.reader_button=button(' Quadro Reader',self.manage_reader,'pad','sync')
        self.reader_button.setToolTip('Instalar ou atualizar o leitor no iPad')
        for w in (self.dev,self.space,self.desc,self.reader_button,self.refresh):details.addWidget(w)
        rail.addWidget(device)
        self.updater=update_panel.UpdatePanel(self,rail)
        self.nav[1].hide()
        body=col(None,28,14);outer.addLayout(body,1)
        self.title=label('',TITLE);self.add=button(' Adicionar',self.select,'plus','main')
        self.add.setShortcut('Ctrl+O');self.add.setToolTip('Adicionar arquivos (Ctrl+O)')
        self.imports=button('',self.pick_pdfs,'wifi')
        self.imports.setToolTip('Compartilhar PDFs por Wi-Fi')
        self.imports.setAccessibleName('Compartilhar PDFs por Wi-Fi')
        self.count=label('','color:#c6c6d3;background:#292a34;font-size:12px;font-weight:600;border-radius:11px;padding:4px 10px')
        self.count.setFixedHeight(25)
        body.addLayout(row(self.title,self.count,None,self.imports,self.add))
        self.stack=QStackedWidget();body.addWidget(self.stack,1)
        shelf=QWidget();self.stack.addWidget(shelf);sh=col(shelf,0,15)
        self.search=QLineEdit();self.search.setPlaceholderText('Buscar na biblioteca');self.search.setClearButtonEnabled(True)
        self.search.addAction(icon('search'),QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.draw)
        self.kind=QComboBox();self.kind.addItems(['Tudo','HQs e mangás','Vídeos']);self.kind.currentIndexChanged.connect(self.draw)
        self.sort=QComboBox();self.sort.addItems(['Título A–Z','Título Z–A','Maior tamanho','Menor tamanho']);self.sort.setFixedWidth(156)
        self.sort.currentIndexChanged.connect(self.draw)
        self.view=button('',self.draw,'list','view')
        self.view.setCheckable(True);self.view.setFixedSize(41,41)
        self.search.setAccessibleName('Buscar na biblioteca')
        self.search.setToolTip('Buscar (Ctrl+F)')
        self.sort.setAccessibleName('Ordenar por')
        self.kind.setAccessibleName('Filtrar por formato')
        self.find=QShortcut(QKeySequence.Find,self)
        self.find.activated.connect(lambda:(self.search.setFocus(),self.search.selectAll()))
        self.grouping=button('',self.leave_group,'folder','view')
        self.grouping.setCheckable(True)
        self.grouping.setChecked(True)
        self.grouping.setToolTip('Agrupar coleções')
        self.grouping.setAccessibleName('Agrupar coleções')
        self.edit_many=button('',self.rename_many,'edit','view')
        self.edit_many.setToolTip('Renomear em lote')
        self.edit_many.setAccessibleName('Renomear em lote')
        self.duplicates=label('Cópias iguais','color:#ffb890')
        sh.addLayout(row(self.search,self.kind,self.sort,self.grouping,self.edit_many,self.duplicates,self.view))
        self.groupbar=QWidget()
        self.groupname=label('','font-weight:700;font-size:17px')
        self.groupname.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.gaps=label('','color:#ffb895')
        back=button('‹  Voltar',self.leave_group)
        line=row(back,self.groupname,self.gaps)
        line.setStretch(1,1)
        self.groupbar.setLayout(line)
        sh.addWidget(self.groupbar)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sh.addWidget(self.scroll)
        self.debounce=QTimer(self);self.debounce.setSingleShot(True);self.debounce.timeout.connect(self.draw)
        self.images=QTimer(self);self.images.timeout.connect(self.load_cover)
        self.make_queue()
        self.log=Status();self.log.setTextFormat(Qt.PlainText);self.log.setWordWrap(True);self.log.setStyleSheet(MUTED);body.addWidget(self.log);self.log.hide()
        self.stop_queue=button('Cancelar operação',self.cancel_queue,style='danger')
        self.stop_queue.hide()
        body.addWidget(self.stop_queue,0,Qt.AlignRight)
        self.first_sync=True
        self.change(0)
        self.restore_queue()
        if os.getenv('QUADRO_OFFLINE')!='1':QTimer.singleShot(100,self.sync)

    def make_queue(self):
        pane=QWidget();self.stack.addWidget(pane);v=col(pane)
        self.batch=QLineEdit();self.batch.setPlaceholderText('Nome da série')
        self.start=QSpinBox();self.start.setButtonSymbols(QAbstractSpinBox.NoButtons);self.start.setRange(0,9999);self.start.setValue(1);self.start.setPrefix('Nº ');self.start.setFixedHeight(40);self.start.setFixedWidth(92);self.start.setToolTip('Primeiro número da série')
        v.addLayout(row(self.batch,self.start,button('Numerar',self.number),button('↑',lambda:self.shift(-1)),button('↓',lambda:self.shift(1)),button('Retirar',self.drop_rows)))
        self.batch.setToolTip('Numerar usa a seleção ou, se não houver seleção, a fila inteira')
        self.table=QTableWidget(0,4);t=self.table;t.setHorizontalHeaderLabels(['Arquivo original','Novo título','Formato','Status'])
        t.setSelectionBehavior(QTableWidget.SelectRows);t.setAlternatingRowColors(True);t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(48);t.setShowGrid(False);t.setWordWrap(False)
        for i in [0,1]:t.horizontalHeader().setSectionResizeMode(i,QHeaderView.Stretch)
        t.setColumnWidth(2,114);t.setColumnWidth(3,95);v.addWidget(t)
        self.empty_queue=label('Fila vazia',MUTED)
        self.empty_queue.setParent(t.viewport());self.empty_queue.setAlignment(Qt.AlignCenter)
        self.empty_queue.setAttribute(Qt.WA_TransparentForMouseEvents)
        empty_layout=QVBoxLayout(t.viewport());empty_layout.addWidget(self.empty_queue)
        self.profile=QComboBox()
        self.profile.addItems(['Normal','Leve','Adaptativo'])
        self.profile.setMinimumWidth(142)
        self.profile.setAccessibleName('Qualidade do PDF')
        self.margin=6
        self.preview_button=button('Prévia',lambda:previa.show(self))
        self.light=self.profile
        self.estimate=label('',MUTED)
        self.estimate.setToolTip('Estimativa aproximada pelo número de páginas e duração dos vídeos')
        self.estimate.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.preview_button.setToolTip('Ver como as páginas vão ficar no iPad')
        self.estimate.setMinimumWidth(220)
        v.addLayout(row(self.estimate,self.preview_button))
        self.local=button(' Salvar no PC',lambda:self.run_queue(False),'folder')
        self.send=button(' Enviar ao iPad',lambda:self.run_queue(True),'pad','main')
        self.place=QComboBox();self.place.addItems([BOOKS,SHELF])
        self.place.setEnabled(False)
        self.place.setToolTip('Destino dos PDFs no iPad')
        self.preview_button.setFixedWidth(126)
        self.profile.setToolTip('Normal até 1.536 px · Leve até 1.024 px · Adaptativo de acordo com a página')
        self.local.setToolTip(str(LOCAL))
        v.addLayout(row(self.light,None,self.place,self.local,self.send))
        self.queue_setup(pane)
        self.place.currentIndexChanged.connect(self.counter)
        self.counter()
    def change(self,i):
        self.active_group=None
        self.page=i
        self.imports.setVisible(i in [0,2])
        for j,b in enumerate(self.nav):b.setChecked(i==j)
        self.title.setText(['Neste PC','Pasta Leitura','iBooks','Vídeos','Fila de envio'][i])
        self.count.setVisible(i!=4)
        self.find.setEnabled(i!=4)
        self.search.setPlaceholderText(['Buscar neste PC','Buscar na pasta Leitura','Buscar no iBooks','Buscar nos vídeos',''][i])
        if not self.busy:self.log.setText('')
        self.stack.setCurrentIndex(int(i==4));self.kind.setVisible(i==0)
        self.search.clear();self.kind.setCurrentIndex(0);self.draw()
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'debounce'):self.debounce.start(120)
    def draw(self,*args):
        if self.page==4 or self.busy:return
        self.images.stop();self.waiting=[];self.cover_cards={};self.video_cards={}
        compact=self.view.isChecked()
        self.view.setIcon(icon('grid' if compact else 'list','#ff9986' if compact else '#c3c4cf'))
        self.view.setToolTip('Mostrar capas' if compact else 'Mostrar lista')
        self.view.setAccessibleName(self.view.toolTip())
        local={}
        if LOCAL.is_dir():
            local={f.name:f for f in LOCAL.iterdir() if f.is_file() and f.suffix.lower() in media.FORMATS}
        if self.page==0:
            data=[dict(area='PC',name=f.name,bytes=f.stat().st_size,path=f) for f in local.values() if f.exists()]
        else:
            data=[dict(i) for i in self.items if i['area']==[None,SHELF,BOOKS,VLC][self.page]]
        key=self.search.text().strip().casefold()
        visible=[]
        for item in data:
            n=item['name'];ext=Path(n).suffix.lower()
            if self.kind.currentIndex()==1 and ext not in media.BOOKS:continue
            if self.kind.currentIndex()==2 and ext not in legendas.VIDEOS:continue
            item['raw_title']=item.get('title')
            item['title']=title_for(item)
            f=local.get(n) or local.get(re.sub(r'-\d+\.pdf$','.pdf',n))
            if not item.get('cover_key') and f and f.exists() and f.stat().st_size==item['bytes']:item['path']=f
            visible.append(item)
        visible=self.arrange(visible,key)
        amount=len(self.for_edit)
        self.count.setText(f'{amount} '+('item' if amount==1 else 'itens'))
        gridwidget=QWidget();g=QGridLayout(gridwidget);g.setContentsMargins(0,3,12,4)
        g.setHorizontalSpacing(18);g.setVerticalSpacing(5 if compact else 18);g.setAlignment(Qt.AlignTop)
        avail=max(400,self.width()-300)
        landscape=self.page==3 or self.page==0 and self.kind.currentIndex()==2
        cols=1 if compact else max(2,(avail+18)//(255 if landscape else 172))
        for j in range(cols):g.setColumnStretch(j,1)
        mode=self.sort.currentIndex()
        visible.sort(key=natural if mode<2 else lambda it:it['bytes'],reverse=mode in [1,2])
        for j,item in enumerate(visible):
            card=Compact(item,self.select_card) if compact else Cover(item,self.select_card)
            if item.get('cover_key'):self.cover_cards[item['cover_key']]=card
            local_video=item['area']=='PC' and item['path'].suffix.lower() in legendas.VIDEOS
            if local_video:
                k=(item['path'],item.get('cover_bytes',item['bytes']),item['path'].stat().st_mtime_ns)
                self.video_cards[k]=card
                if k in self.cache:self.set_picture(card,self.cache[k])
                elif not self.video_job or self.video_job.key!=k:self.waiting.append((card,k))
            if compact:
                g.addWidget(card,j,0)
                continue
            card.setFixedHeight(int(((avail+18)//cols-18)*(.5625 if landscape else 1.35))+70)
            if item.get('cover'):card.pic.loadFromData(item['cover'])
            elif not local_video and item.get('path') and item['path'].is_file():
                k=(item['path'],item.get('cover_bytes',item['bytes']),item['path'].stat().st_mtime_ns)
                if k in self.cache:card.pic=self.cache[k]
                else:self.waiting.append((card,k))
            g.addWidget(card,j//cols,j%cols)
        if not visible:
            box=QWidget();v=col(box,24);v.addStretch()
            disconnected=self.page and not self.info
            filtered=key or self.kind.currentIndex()
            msg=('iPad desconectado' if disconnected else 'Nenhum resultado' if filtered else
                 ['Nenhum arquivo neste PC','Pasta vazia','Nenhum PDF no iBooks','Nenhum vídeo no VLC'][self.page])
            sym=label('')
            sym.setPixmap(icon('pad' if disconnected else 'search' if filtered else ['folder','folder','book','play'][self.page],'#ff9681',40).pixmap(40,40))
            sym.setAlignment(Qt.AlignCenter);v.addWidget(sym)
            l=label(msg,'color:#dddded;font-size:18px;font-weight:600')
            l.setAlignment(Qt.AlignCenter);v.addWidget(l)
            if filtered and not disconnected:
                reset=button('Limpar filtros',lambda:self.change(self.page))
                v.addWidget(reset,0,Qt.AlignCenter)
            elif not self.page:
                l.setText('Pasta vazia')
                path=label('Downloads  /  Para o iPad',MUTED);path.setAlignment(Qt.AlignCenter);v.addWidget(path)
            v.addStretch()
            g.addWidget(box,0,0,1,cols);box.setMinimumHeight(250)
        self.scroll.setWidget(gridwidget)
        if self.waiting:self.images.start(25)
    @Slot(str,bytes)
    def receive_cover(self,key,data):
        if self.sender() is not self.loader or key not in self.cover_index:return
        record=self.cover_index[key]
        record['cover']=data
        if record.get('progress') and not record['progress'].get('total'):
            try:
                total=int((covers.folder(self.info['uid'])/(key+'.count')).read_text('ascii'))
                if record['progress']['page']<=total<=100000:
                    record['progress']['total']=total
                    self.debounce.start(140)
            except (OSError,ValueError):pass
        card=self.cover_cards.get(key)
        if card is None:return
        pm=QPixmap()
        if not pm.loadFromData(data):return
        self.set_picture(card,pm)

    def set_picture(self,card,pm):
        if isinstance(card,Compact):
            card.thumbnail.setPixmap(pm.scaled(35,44,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        else:
            card.pic=pm
            card.update()

    def start_covers(self):
        self.cover_index={i['cover_key']:i for i in self.items if i.get('cover_key')}
        job=CoverJob(self.info['uid'],self.items)
        if not job.items:return
        self.jobs.append(job)
        self.loader=job
        job.ready.connect(self.receive_cover,Qt.QueuedConnection)
        def done():
            self.jobs.remove(job)
            if self.loader is job:self.loader=None
            if self.closing and not self.jobs:self.close()
        job.finished.connect(done,Qt.QueuedConnection)
        job.start()

    @Slot(str,bytes)
    def local_image(self,_,data):
        job=self.sender()
        if job is not self.video_job:return
        pm=QPixmap()
        if not pm.loadFromData(data):return
        if len(self.cache)>100:self.cache.pop(next(iter(self.cache)))
        self.cache[job.key]=pm
        card=self.video_cards.get(job.key)
        if card is not None:self.set_picture(card,pm)

    def load_cover(self):
        if not self.waiting:self.images.stop();return
        if self.busy or self.video_job:return
        card,k=self.waiting.pop(0)
        if k in self.video_cards:
            job=LocalVideoJob(k)
            self.video_job=job
            self.jobs.append(job)
            job.ready.connect(self.local_image,Qt.QueuedConnection)
            def done():
                self.jobs.remove(job)
                self.video_job=None
                if self.closing and not self.jobs:self.close()
            job.finished.connect(done,Qt.QueuedConnection)
            job.start()
            return
        pic=QPixmap()
        try:pic.loadFromData(media.preview(k[0]))
        except Exception:return
        if len(self.cache)>100:self.cache.pop(next(iter(self.cache)))
        self.cache[k]=card.pic=pic;card.update()
    def task(self,fn,done,failed=None):
        if self.busy:return
        self.busy=True
        self.log.setText("Preparando…")
        job=Job(fn);self.jobs.append(job)
        for b in (self.stack,self.refresh,self.reader_button,self.add,self.imports,*self.nav):b.setEnabled(False)
        def unlock():
            self.busy=False
            for b in (self.stack,self.refresh,self.reader_button,self.add,self.imports,*self.nav):b.setEnabled(True)
        def finish(data):
            unlock();done(data)
        def fail(s):
            unlock()
            if failed:failed(s)
            else:self.log.setText(s)
        job.status.connect(self.progress_text,Qt.QueuedConnection)
        job.result.connect(finish,Qt.QueuedConnection);job.error.connect(fail,Qt.QueuedConnection)
        job.finished.connect(lambda:self.jobs.remove(job),Qt.QueuedConnection);job.start()
    def manage_reader(self):
        uid=self.info.get('uid')
        title='Quadro Reader'
        if not uid:
            QMessageBox.information(self,title,'Conecte o iPad por USB, desbloqueie a tela e clique em Sincronizar.')
            return
        def failed(message):
            self.log.setText('')
            QMessageBox.warning(self,title,message[:230])
        def installed(version):
            self.log.setText('')
            QMessageBox.information(self,title,f'Reader {version} instalado. Abra o aplicativo no iPad.')
        def confirm(result):
            self.log.setText('')
            device,mode=result
            if mode=='Atualizado':
                QMessageBox.information(self,title,f'O iPad já tem o Reader {reader_install.VERSION}.')
                return
            dialog=QMessageBox(self)
            dialog.setWindowTitle(title)
            dialog.setText(f'{mode} o Reader {reader_install.VERSION} no iPad?')
            dialog.setInformativeText(
                'Feche o Reader e mantenha o cabo conectado. Os PDFs e marcadores ficam no iPad.\n\n'
                'Requer jailbreak, OpenSSH e ldid. O Quadro baixa o pacote do GitHub e o iPad assina o aplicativo.\n\n'
                'Na primeira conexão, confira a identidade do aparelho. Digite a senha de root apenas na janela do OpenSSH.')
            accept=dialog.addButton(mode,QMessageBox.AcceptRole)
            cancel=dialog.addButton('Cancelar',QMessageBox.RejectRole)
            dialog.setDefaultButton(cancel)
            dialog.exec()
            if dialog.clickedButton()==accept:
                self.task(lambda report:asyncio.run(reader_install.install(device,mode,report)),installed,failed)
        def check(report):
            report('Consultando o Reader no iPad…')
            return asyncio.run(asyncio.wait_for(reader_install.status(uid),20))
        self.task(check,confirm,failed)

    def sync(self):
        if self.busy:return
        if self.loader:
            self.loader.requestInterruption()
            self.loader=None
        def ok(r):
            was_direct=self.info.get('direct',False)
            self.info,self.items,missing=r
            a=self.info
            visible=not a.get('direct') or any(x['area']==SHELF for x in self.items)
            self.nav[1].setVisible(visible)
            if not visible and self.page==1:self.change(2)
            self.dev.setText('●  '+a['model']+'  ·  iOS '+a['version']);self.dev.setStyleSheet('color:#7addbc;font-weight:600')
            self.space.show();self.space.setValue(int(100*(1-a['free']/max(1,a['total']))))
            self.desc.setText(size(a['free'])+' livres'+('\nBateria '+str(a['battery'])+'%' if a.get('battery') is not None else ''))
            self.refresh.setToolTip('Atualizar a biblioteca do iPad')
            self.place.setEnabled(bool(a.get('direct')))
            if not a.get('direct'):self.place.setCurrentIndex(1)
            elif not was_direct:
                self.place.setCurrentIndex(1 if getattr(self,'saved_destination',None)==SHELF else 0)
                self.saved_destination=None
            if self.first_sync and not self.pending and a.get('direct'):self.change(2)
            else:self.draw()
            self.first_sync=False
            self.start_covers()
            self.log.setText('Não foi possível abrir '+', '.join(missing)+'.' if missing else '')
        def err(s):
            self.info={};self.items=[];self.place.setEnabled(False);self.space.hide();self.dev.setText('○   Desconectado');self.dev.setStyleSheet('color:#b6b8c7')
            self.nav[1].hide()
            self.desc.setText('')
            self.log.setText('')
            self.refresh.setToolTip(s);self.draw()
            if self.page!=0:self.log.setText(s[:150])
        def scan(report):
            async def run():
                info,items,missing=await asyncio.wait_for(ipad.scan(),40)
                covers.prime(info['uid'],items,not missing)
                return info,items,missing
            return asyncio.run(run())
        self.task(scan,ok,err)
        self.log.setText('Procurando o iPad…')
    def details(self,item):
        d=QDialog(self);d.setWindowTitle(item['area']);d.setMinimumWidth(400);d.setMaximumWidth(540)
        v=col(d,24,15);v.addWidget(label(item['title'],'font-size:20px;font-weight:700',True))
        v.addWidget(label(item['name']+'   ·   '+size(item['bytes']),MUTED,True))
        for mark in (item.get('progress'),item.get('reader')):
            if mark and mark!=item.get('reader'):
                v.addWidget(label(mark['source']+'    ·    '+progresso.describe(mark),'color:#7addbc'))
        if item.get('reader'):
            v.addWidget(label('Reader    ·    '+progresso.describe(item['reader']),'color:#7addbc'))
        def action(fn):
            d.accept();fn()
        if item['area'] in (VLC,SHELF) or (item['area']==BOOKS and self.info.get('direct')):
            v.addWidget(button('Renomear',lambda:action(lambda:self.rename_item(item)),k='edit',style='main'))
        if item['area']=='PC':
            f=item['path']
            if f.suffix.lower()=='.pdf':
                v.addWidget(button('Abrir no Quadro Reader',lambda:action(lambda:leitura_pc.open_local(self,f)),'book','main'))
            v.addWidget(button('Adicionar à fila',lambda:action(lambda:self.enqueue([f])),'queue','main'))
            if f.suffix.lower()=='.pdf':v.addWidget(button('Ler por Wi-Fi',lambda:action(lambda:self.share(f)),'wifi'))
            v.addWidget(button('Mostrar na pasta',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(f.parent))),'folder'))
        elif item['area']==BOOKS:
            v.addWidget(label('PDF   ·   iBooks',MUTED))
        else:
            if item['area']==SHELF:
                if self.info.get('direct'):
                    v.addWidget(button(' Copiar para o iBooks',lambda:action(lambda:self.copy_book(item)),'book','main'))
                elif item.get('path'):v.addWidget(button('Compartilhar por Wi-Fi',lambda:action(lambda:self.share(item['path'])),'wifi'))
            v.addWidget(button('Excluir do VLC' if item['area']==VLC else 'Excluir da pasta Leitura',lambda:action(lambda:self.remove(item)),style='danger'))
        v.addWidget(button('Voltar',d.reject));d.exec()
    def rename_item(self,item):
        dialog=QInputDialog(self)
        dialog.setWindowTitle('Renomear')
        dialog.setLabelText('Título no iBooks' if item['area']==BOOKS else 'Nome do arquivo')
        dialog.setOkButtonText('Salvar');dialog.setCancelButtonText('Cancelar')
        dialog.setTextValue(item['title']);dialog.setMinimumWidth(420)
        if dialog.exec()!=QDialog.Accepted:return
        name=dialog.textValue()
        original=dict(item)
        if item['area']==BOOKS:original['title']=item['raw_title']
        uid=self.info['uid']
        def done(_):
            self.search.clear()
            self.sync()
        def apply_title(report):
            report('Salvando título no iBooks…' if item['area']==BOOKS else 'Renomeando arquivo…')
            asyncio.run(ipad.rename(uid,original,name))
        def failed(msg):
            self.log.setText('')
            box=QMessageBox(self)
            box.setWindowTitle('Não foi possível renomear')
            box.setTextFormat(Qt.PlainText)
            box.setText(msg)
            retry=box.addButton('Tentar novamente',QMessageBox.AcceptRole)
            box.addButton('Cancelar',QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton()==retry:self.task(apply_title,done,failed)
        self.task(apply_title,done,failed)
    def copy_book(self,item):
        title,ok=QInputDialog.getText(self,'Copiar para o iBooks','Título',text=item['title'])
        if not ok:return
        uid=self.info['uid']
        def done(_):
            self.change(2);self.sync()
        self.task(lambda report:asyncio.run(ipad.from_shelf(uid,item,title,lambda n:report(f'iBooks   ·   {n}%'))),done)
    def remove(self,item):
        box=QMessageBox(self)
        box.setWindowTitle('Excluir do iPad')
        box.setTextFormat(Qt.PlainText)
        box.setText(f"Excluir {item['name']} do iPad?")
        box.setInformativeText('A exclusão é permanente. As cópias no PC e no iBooks ficam intactas.')
        delete=box.addButton('Excluir',QMessageBox.DestructiveRole)
        box.setDefaultButton(box.addButton('Cancelar',QMessageBox.RejectRole))
        box.exec()
        if box.clickedButton()==delete:
            self.task(lambda _:asyncio.run(ipad.remove(self.info['uid'],item)),lambda _:self.sync())
    def pick_pdfs(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Selecione os PDFs para abrir no iBooks',str(LOCAL),'PDF (*.pdf)')
        if paths:self.share(Path(paths[0]),[Path(x) for x in paths])
    def share(self,f,books=None):
        ip,ok=QInputDialog.getText(self,'Leitura por Wi-Fi','IP do iPad (Ajustes › Wi-Fi › ⓘ)')
        if not ok:return
        try:
            addr=ipaddress.IPv4Address(ip.strip())
            if not addr.is_private or addr.is_loopback or addr.is_reserved or addr.is_unspecified:raise ValueError()
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                sock.connect((str(addr),8098));host=sock.getsockname()[0]
        except Exception:
            QMessageBox.warning(self,'Rede','Informe um IPv4 válido da sua rede doméstica.');return
        self.images.stop()
        self.busy=True
        ready=threading.Event();state={}
        def started(s,url):
            state.update(server=s,url=url);ready.set()
        def run():
            try:wifi.serve(f,host,str(addr),8098,books=books,ready=started)
            except Exception as e:state.update(error=str(e));ready.set()
        th=threading.Thread(target=run,daemon=True);th.start()
        ready.wait()
        if 'server' in state:
            msg=QMessageBox(self);msg.setWindowTitle('Leitura por Wi-Fi')
            msg.setText('No Safari do iPad, abra\n\n'+state['url']+'\n\nPara importar, toque em PDF para iBooks e depois em Abrir no iBooks.\n\nUse uma rede privada. Feche esta janela para encerrar o acesso.')
            msg.setStandardButtons(QMessageBox.Close);msg.button(QMessageBox.Close).setText('Encerrar compartilhamento')
            msg.setTextInteractionFlags(Qt.TextSelectableByMouse);msg.exec()
            state['server'].shutdown();th.join()
        else:QMessageBox.warning(self,'Rede',state.get('error','Não foi possível iniciar.'))
        self.busy=False
        self.images.start(25)
    def select(self):
        files,_=QFileDialog.getOpenFileNames(self,'Adicionar ao Quadro','','Mídia e legendas ('+legendas.FILTRO[0][1]+')')
        if files:self.enqueue(files)
    def dragEnterEvent(self,e):
        if not self.busy and e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.busy:self.enqueue([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
    def enqueue(self,paths):
        paths=[Path(f) for f in paths if Path(f).is_file() and Path(f).suffix.lower() in media.FORMATS|legendas.SUBS]
        count=0
        for f,subs in legendas.files(paths):
            if any(src==f for src,_ in self.pending):continue
            self.add_row(f,subs)
            count+=1
        self.change(4);self.counter()
        self.log.setText('' if count else 'Nenhum arquivo novo. Para incluir uma legenda, selecione o vídeo junto com ela.')
    def counter(self):
        self.empty_queue.setVisible(not self.pending)
        self.nav[4].setText('  Fila de envio'+('   ·   '+str(len(self.pending)) if self.pending else ''))
        books=any(f.suffix.lower() not in legendas.VIDEOS for f,_ in self.pending)
        videos=any(f.suffix.lower() in legendas.VIDEOS for f,_ in self.pending)
        self.preview_button.setVisible(books)
        self.place.setVisible(books);self.light.setVisible(books)
        self.send.setText(' Enviar ao VLC' if videos and not books else ' Enviar ao iPad' if videos or not books else ' Enviar ao iBooks' if self.place.currentText()==BOOKS else ' Enviar para Leitura')
        self.queue_changed()
        self.send.setEnabled(bool(self.pending));self.local.setEnabled(bool(self.pending))
    def number(self):
        if not self.batch.text().strip():
            self.batch.setFocus();return
        selected=sorted(x.row() for x in self.table.selectionModel().selectedRows())
        for offset,i in enumerate(selected or range(len(self.pending))):
            self.table.cellWidget(i,1).setText(f'{self.batch.text().strip()} - {self.start.value()+offset:02}')
    def drop_rows(self):
        self.pop([x.row() for x in self.table.selectionModel().selectedRows()])
    def pop(self,rows):
        for i in sorted(rows,reverse=True):
            self.pending.pop(i);self.table.removeRow(i)
        self.counter()
    def run_queue(self,usb):
        if not self.pending:self.select();return
        if usb and not self.info:
            QMessageBox.information(self,'Conectar','Conecte o iPad por USB, desbloqueie a tela e clique em Sincronizar.');return
        uid=self.info.get('uid')
        destination=self.place.currentText()
        todo=[];seen=set()
        for i,(src,subs) in enumerate(self.pending):
            try:name=media.valid(self.table.cellWidget(i,1).text())
            except ValueError as e:
                QMessageBox.warning(self,'Título',str(e));return
            kind=self.table.cellWidget(i,2).currentText()
            dest=name+('.mp4' if kind=='Vídeo' else '.pdf')
            area=VLC if kind=='Vídeo' else destination
            if dest.casefold() in seen or (usb and any((item['name'].casefold()==dest.casefold() or (area==BOOKS and title_for(item).casefold()==name.casefold())) and item['area']==area for item in self.items)) or (not usb and (LOCAL/dest).exists()):
                QMessageBox.warning(self,'Título repetido','Já existe um arquivo com este nome. Renomeie antes de continuar.\n'+dest);return
            seen.add(dest.casefold());todo.append((src,subs,name,kind))
        self.execute_queue(todo,usb,uid,destination,LOCAL)

    def closeEvent(self,e):
        if not self.busy and self.jobs and all(isinstance(j,CoverJob) for j in self.jobs):
            self.closing=True
            for job in self.jobs:job.requestInterruption()
            e.ignore()
            return
        if self.busy or self.jobs:
            e.ignore();self.log.setText('Aguarde a operação terminar antes de fechar.')
        else:
            self.save_queue()
            e.accept()

def application():
    a=QApplication(sys.argv);a.setStyle('Fusion');a.setStyleSheet(CSS)
    a.setApplicationName('Quadro');a.setWindowIcon(QIcon(str(ASSETS/'Quadro.png')));return a
if __name__=='__main__':
    if sys.stdout is None:sys.stdout=open(os.devnull,'w')
    if sys.stderr is None:sys.stderr=open(os.devnull,'w')
    if '--health' in sys.argv:
        import subprocess
        if sys.argv[-1]!=updates.VERSION:sys.exit(5)
        app=application()
        test=QDialog()
        with leitor.pdf.open() as sample:
            sample.new_page()
            import io
            if not covers.thumbnail(io.BytesIO(sample.tobytes())):sys.exit(7)
        with leitor.pdf.open() as doc:
            doc.new_page()
            doc[0].get_pixmap()
        exe=leitor.imageio_ffmpeg.get_ffmpeg_exe()
        sys.exit(subprocess.run([exe,'-version'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW).returncode)
    if '--check-github' in sys.argv:
        try:
            release=updates.latest()
            sys.exit(0 if release.version==updates.VERSION else 8)
        except Exception:sys.exit(9)
    app=application();window=Window()
    if '--verificar' in sys.argv:
        window.setAttribute(Qt.WA_DontShowOnScreen)
        def verify():
            if window.busy or window.waiting or window.jobs:
                QTimer.singleShot(300,verify)
                return
            from PIL import Image
            import subprocess
            exe=leitor.imageio_ffmpeg.get_ffmpeg_exe()
            with tempfile.TemporaryDirectory() as temp:
                test=Path(temp)/'amostra.cbz'
                import io,zipfile
                b=io.BytesIO()
                Image.new('RGB',(500,350),'blue').save(b,'PNG')
                with zipfile.ZipFile(test,'w') as z:z.writestr('1.png',b.getvalue())
                pdf=media.prepare(test,[],'Teste','Mangá',False,Path(temp),lambda n:None)
                assert media.preview(pdf)
                assert subprocess.run([exe,'-version'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW).returncode==0
            if '--exigir-usb' in sys.argv and (not window.info or not window.items):
                app.exit(3)
                return
            if '--exigir-capas' in sys.argv:
                books=[i for i in window.items if i['area']==BOOKS]
                if not books or any(not i.get('cover') for i in books):
                    app.exit(6)
                    return
            if '--exigir-videos' in sys.argv:
                videos=[i for i in window.items if i['area']==VLC]
                if not videos or any(not i.get('cover') for i in videos):
                    app.exit(7)
                    return
            print('OK',len(window.cache),flush=True)
            app.exit(0)
        QTimer.singleShot(800,verify)
        QTimer.singleShot(45000,lambda:app.exit(4))
    window.show();sys.exit(app.exec())
