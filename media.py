from pathlib import Path
import os, re, shutil, tempfile
import leitor, legendas, video_art

BOOKS = {".cbr",".cbz",".pdf",".zip",".rar"}
FORMATS = BOOKS | legendas.VIDEOS
LOCAL = Path.home() / "Downloads" / "Para o iPad"

from catalogo import suggest as clean


def direction(f):
    meta=None
    if f.suffix.lower()=='.pdf':
        with leitor.pdf.open(f) as doc:meta=leitor.layout.pdf_direction(doc)
    else:
        archive=leitor.zipfile.ZipFile if leitor.zipfile.is_zipfile(f) else leitor.rarfile.RarFile
        with archive(f) as z:meta=leitor.layout.archive_direction(z)
    return leitor.layout.direction(f,meta)


def valid(name):
    name=name.strip()
    if not name or len(name)>145 or name.endswith(".") or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?',name):
        raise ValueError('Use um título válido com até 145 caracteres, sem barras ou dois-pontos.')
    return name

def size(n):
    for unit in ['B','KB','MB','GB','TB']:
        if n<1024:return (f'{n:.1f} '+unit).replace('.',',')
        n/=1024

def preview(path):
    if path.suffix.lower()=='.pdf':
        with leitor.pdf.open(path) as d:
            r=d[0].rect
            z=min(360/r.width,510/r.height)
            return d[0].get_pixmap(matrix=leitor.pdf.Matrix(z,z)).tobytes('jpeg',jpg_quality=85)
    if path.suffix.lower() in legendas.VIDEOS:
        return video_art.local(path) or b''
    return b''

def prepare(src,subs,title,kind,light,folder,progress,cancel=lambda:False,margin=6):
    adaptive=light=='Adaptativo'
    light=light is True or light=='Leve'
    video = kind=='Vídeo'
    target = folder / (valid(title)+('.mp4' if video else '.pdf'))
    if target.exists():raise FileExistsError('Já existe uma cópia com esse nome. Escolha outro título.')
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        tmp=Path(tmp)
        if video:
            if src.suffix.lower()=='.mp4' and src.parent.name=='Para o iPad' and not subs and not legendas.sidecars(src):
                shutil.copyfile(src,tmp/target.name)
            else:
                legendas.encode(leitor.imageio_ffmpeg.get_ffmpeg_exe(),src,tmp/target.name,subs,title=title,cancel=cancel,progress=progress)
            result=tmp/target.name
        elif not adaptive and leitor.is_prepared(src,light):
            result=tmp/target.name
            shutil.copyfile(src,result)
            with leitor.pdf.open(result) as d:
                d.set_metadata(dict(d.metadata,title=title))
                d.saveIncr()
        else:
            result=leitor.convert(src,light=light,order='manga' if kind=='Mangá' else 'hq',output_dir=tmp,custom_title=title,progress=progress,adaptive=adaptive,margin=margin)
        if cancel():raise InterruptedError
        if target.exists():raise FileExistsError(target.name)
        result.rename(target)
    return target
