import sys, io, re, zipfile, math
from pathlib import Path

import legendas, adaptativo
import paginas_ipad as layout
import pymupdf as pdf, rarfile, imageio_ffmpeg
from PIL import Image,ImageOps,ImageChops
rarfile.SEVENZIP_TOOL=r'C:\Program Files\7-Zip\7z.exe'
def pages(f,limit=1536,index=None):
    if f.suffix.lower()=='.pdf':
        with pdf.open(str(f)) as d:
            if d.needs_pass:
                raise ValueError('O PDF está protegido por senha.')
            meta=layout.pdf_direction(d)
            for p in (d if index is None else [d[index]]):
                w,h=p.rect.width,p.rect.height
                wide=layout.is_spread(w,h)
                # Reservar a resolução de uma página para cada metade.
                m=limit/max(w/(2 if wide else 1),h)
                images=p.get_images()
                native=(limit==1536 and not p.rotation and len(images)==1
                        and images[0][2]<=limit*(2 if wide else 1)
                        and images[0][3]<=limit and len(p.get_contents())==1)
                if native and not wide:
                    yield None,meta,p
                    continue
                if native:
                    m=500/max(w,h)
                a=p.get_pixmap(matrix=pdf.Matrix(m,m),colorspace=pdf.csRGB)
                yield Image.frombytes('RGB',(a.width,a.height),a.samples),meta,p if native else None
    else:
        with (zipfile.ZipFile if zipfile.is_zipfile(f) else rarfile.RarFile)(f) as z:
            meta=layout.archive_direction(z)
            page_number=-1
            for n in sorted(z.namelist(),key=lambda s:[int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)',s)]):
                if n.lower().endswith(('.jpg','.jpeg','.png','.webp','.bmp','.gif')) and '__MACOSX' not in n and not Path(n).name.startswith('._'):
                    page_number+=1
                    if index is not None and index!=page_number:continue
                    if z.getinfo(n).file_size>100000000: raise ValueError('Página muito grande')
                    with Image.open(io.BytesIO(z.read(n))) as im:
                        im=ImageOps.exif_transpose(im)
                        im.thumbnail((limit*2 if layout.is_spread(*im.size) else limit,limit),Image.Resampling.LANCZOS)
                        rgba=im.convert('RGBA')
                        bg=Image.new('RGB',im.size,'white')
                        bg.paste(rgba,mask=rgba.getchannel('A'))
                        yield bg,meta,None
def page_jpeg(im,quality=90):
    # Uma página sem cor pode ser lida como JPEG de um só canal.
    r,g,b=im.split()
    if ImageChops.difference(r,g).getbbox() is None and ImageChops.difference(g,b).getbbox() is None:
        im=r
    data=io.BytesIO()
    im.save(data,'JPEG',quality=quality,subsampling=0,optimize=True)
    return data.getvalue()

def is_prepared(f,light=False):
    if f.suffix.lower()!='.pdf':
        return False
    with pdf.open(str(f)) as doc:
        meta=doc.metadata or {}
        if meta.get('creator')!=layout.CREATOR or 'Retrato' not in (meta.get('subject') or ''):
            return False
        return not light or 'Leve' in meta['subject']

def convert(f, explicit=None, light=False, order=None, batch=None, output_dir=None, custom_title=None, progress=None, adaptive=False, margin=6, sample=None):
    f=Path(f)
    video=f.suffix.lower() in legendas.VIDEOS
    if sample is None and not adaptive and not video and is_prepared(f,light):
        return f
    folder=f.parent if f.parent.name=='Para o iPad' else f.parent/'Para o iPad'
    folder=output_dir or folder
    folder.mkdir(exist_ok=True)
    title=f.stem if video else re.sub(r'(?: - (?:Leve|Retrato))+$','',f.stem)+(' - Leve' if light else '')+' - Retrato'
    title=custom_title or title
    dest=folder/(title+('.mp4' if video else '.pdf'))
    i=1
    while dest.exists():
        i+=1
        dest=folder/(title+' ('+str(i)+')'+dest.suffix)
    if video:
        legendas.encode(imageio_ffmpeg.get_ffmpeg_exe(),f,dest,explicit)
    else:
        limit=1792 if adaptive else 1024 if light else 1536
        mode=None
        spreads=0
        with pdf.open() as d:
            for j,(im,meta,source) in enumerate(pages(f,limit,sample),1):
                if progress:progress(j)
                print('Página',j,end='\r',flush=True)
                if j==1:
                    mode=layout.direction(f,meta,order)
                sections=layout.spans(im) if im is not None else [(0.,1.)]
                if len(sections)==2:
                    if mode is None:
                        mode=layout.ask_order(f,im,batch)
                    if spreads==0:
                        print('Duplas:','direita primeiro (mangá)' if mode=='manga' else 'esquerda primeiro (HQ)')
                    spreads+=1
                    if mode=='manga':
                        sections.reverse()
                for left,right in sections:
                    p=d.new_page(width=layout.SIZE[0],height=layout.SIZE[1])
                    p.draw_rect(p.rect,color=None,fill=(0,0,0))
                    if source is not None:
                        w,h=source.rect.width,source.rect.height
                        clip=pdf.Rect(left*w,0,right*w,h)
                        p.show_pdf_page(p.rect,source.parent,source.number,clip=clip,keep_proportion=True)
                    else:
                        view=im if len(sections)==1 else im.crop((int(left*im.width),0,math.ceil(right*im.width),im.height))
                        quality=90
                        if adaptive:
                            view,quality=adaptativo.optimize(view,margin)
                        else:
                            view.thumbnail((limit,limit),Image.Resampling.LANCZOS)
                        p.insert_image(p.rect,stream=page_jpeg(view,quality),keep_proportion=True)
            if not len(d): raise ValueError('Nenhuma página encontrada')
            d.set_metadata({'title':title,'creator':layout.CREATOR,
                            'subject':'Retrato'+(' Adaptativo' if adaptive else ' Leve' if light else ''),
                            'keywords':'ipad-rtl' if mode=='manga' else 'ipad-ltr'})
            d.save(str(dest),garbage=3,deflate=True)
            print(f'Páginas em retrato: {len(d)} | Páginas duplas separadas: {spreads}')
    return dest
if __name__=='__main__':
    from tkinter import Tk,filedialog
    root=Tk()
    root.withdraw()
    names=sys.argv[1:] or filedialog.askopenfilenames(title='Escolha quadrinhos ou vídeos',filetypes=legendas.FILTRO)
    batch=layout.Batch(len(names))
    for f,explicit in legendas.files(names):
        print(f)
        try: print('Pronto:',convert(f,explicit,batch=batch))
        except Exception as e: print('Erro:',e)
