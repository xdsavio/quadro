"""Paginação em retrato. Só a ordem das metades muda em mangás."""
import re
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image,ImageChops

SIZE = (768, 1024)
CREATOR = 'Leitura iPad 2'


def hint(value):
    plain = unicodedata.normalize('NFKD', str(value).casefold())
    words = set(re.findall('[a-z]+', ''.join(c for c in plain if not unicodedata.combining(c))))
    manga = bool(words & {'manga', 'mangas', 'rtl', 'righttoleft'})
    hq = bool(words & {'hq', 'hqs', 'ltr', 'quadrinhos', 'comics', 'comic'})
    return None if manga == hq else ('manga' if manga else 'hq')


def archive_direction(archive):
    for name in archive.namelist():
        if re.split(r'[/\\]', name)[-1].lower() != 'comicinfo.xml':
            continue
        if archive.getinfo(name).file_size > 1024*1024:
            continue
        try:
            data = archive.read(name)
            if b'<!DOCTYPE' in data.upper():
                continue
            root = ET.fromstring(data)
            for node in root:
                field = node.tag.split('}')[-1].lower()
                value = (node.text or '').strip().casefold()
                if field == 'manga':
                    if value in ('yesandrighttoleft','yes','true','1','2'):
                        return 'manga'
                    if value in ('no','false','0'):
                        return 'hq'
                if field == 'readingdirection':
                    direction = hint(value)
                    if direction:
                        return direction
        except (ET.ParseError, ValueError, LookupError):
            continue
    return None


def pdf_direction(doc):
    _,value = doc.xref_get_key(doc.pdf_catalog(),'ViewerPreferences/Direction')
    if value == '/R2L':
        return 'manga'
    if value == '/L2R':
        return 'hq'
    meta = doc.metadata or {}
    return hint(' '.join(meta.get(k) or '' for k in ('title','subject','keywords')))


def direction(path,metadata=None,override=None):
    if override and override not in ('hq','manga'):
        raise ValueError('Ordem inválida')
    return (override or hint(path.stem) or metadata or
            next((hint(p.name) for p in path.parents if hint(p.name)),None))


def is_spread(w,h):
    return w > 1.05*h


def spans(im):
    # Uma faixa preta ou branca quase contínua indica uma dobra. Sem
    # evidência suficiente, repetir parte da ilustração nos dois lados.
    if not is_spread(*im.size):
        return [(0.,1.)]
    r,g,b=im.resize((400,240), Image.Resampling.BOX).convert('RGB').split()
    brightest=ImageChops.lighter(r,ImageChops.lighter(g,b))
    darkest=ImageChops.darker(r,ImageChops.darker(g,b))
    runs=[]
    start=None
    for x in range(158,242):
        box=(x,12,x+1,228)
        black=sum(brightest.crop(box).histogram()[:40])
        white=sum(darkest.crop(box).histogram()[216:])
        empty=max(black,white) >= 197
        if empty and start is None:
            start=x
        if not empty and start is not None:
            center=(start+x)/800
            if start>158 and 3<=x-start<=36 and .425<=center<=.575:
                runs.append((center,x-start))
            start=None
    if runs:
        center,width=min(runs,key=lambda r: abs(r[0]-.5)-r[1]/1600)
        overlap=min(width/1600,.012)
        return [(0.,center+overlap),(center-overlap,1.)]
    edge=max(.53,min(.572,.75*im.height/im.width))
    return [(0.,edge),(1.-edge,1.)]


class Batch:
    """Guarda a escolha só para arquivos sem indicação neste envio."""
    def __init__(self, files):
        self.files=files
        self.order=None


def ask_order(path,preview,batch=None):
    if batch is not None and batch.order:
        return batch.order
    import tkinter as tk
    from tkinter import ttk
    from PIL import ImageTk
    root=tk._default_root
    own=root is None
    if own:
        root=tk.Tk()
        root.withdraw()
    dialog=tk.Toplevel(root)
    dialog.title('Leitura no iPad')
    dialog.resizable(False,False)
    box=ttk.Frame(dialog,padding=18)
    box.pack()
    ttk.Label(box,text='Qual lado você lê primeiro?',font=('Segoe UI',14,'bold')).pack()
    ttk.Label(box,text=path.name,wraplength=440).pack(pady=(4,10))
    small=preview.copy()
    small.thumbnail((450,270))
    thumb=ImageTk.PhotoImage(small,master=dialog)
    ttk.Label(box,image=thumb).pack()
    reuse=tk.BooleanVar(master=dialog,value=False)
    if batch is not None and batch.files>1:
        ttk.Checkbutton(box,text='Usar também nos outros arquivos sem indicação deste envio',
                        variable=reuse).pack(pady=10)
    else:
        ttk.Label(box,text='A escolha vale para todas as duplas deste arquivo.').pack(pady=10)
    row=ttk.Frame(box)
    row.pack(fill='x')
    answer=[]
    def choose(value):
        if batch is not None and reuse.get():
            batch.order=value
        answer.append(value)
        dialog.destroy()
    for label,value in [('HQ · esquerda primeiro','hq'),('Mangá · direita primeiro','manga')]:
        ttk.Button(row,text=label,command=lambda v=value:choose(v)).pack(side='left',fill='x',expand=True,padx=3,ipady=6)
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    dialog.update_idletasks()
    dialog.geometry('+%d+%d'%(max(0,(dialog.winfo_screenwidth()-dialog.winfo_reqwidth())//2),
                              max(0,(dialog.winfo_screenheight()-dialog.winfo_reqheight())//2)))
    dialog.attributes('-topmost',True)
    dialog.grab_set()
    root.wait_window(dialog)
    if own:
        root.destroy()
    if not answer:
        raise ValueError('Conversão cancelada. O arquivo original foi preservado.')
    return answer[0]
