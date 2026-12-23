from pathlib import Path
import os, re, shutil, tempfile
import leitor, legendas, video_art

BOOKS = {".cbr",".cbz",".pdf",".zip",".rar"}
FORMATS = BOOKS | legendas.VIDEOS
LOCAL = Path.home() / "Downloads" / "Para o iPad"

def clean(stem):
    name = re.sub(r"(?i)(?: - (?:Retrato|Leve))+$","",stem)
    name = re.sub(r"^\s*\[[^\]]+\]\s*","",name)
    name = re.sub(r"\[[^\]]*\]|\((?:480|720|1080|2160)p\)"," ",name,flags=re.I)
    name = re.sub(r"(?i)\b(480p|720p|1080p|2160p|web-dl|webrip|bluray|x26[45])\b.*","",name)
    name = re.sub(r"[_]+|(?<!\d)\.(?!\d)"," ",name)
    name = " ".join(name.split()).strip(" -.")
    name = re.sub(r"(?<![- ]) +(\d{1,3})$",r" - \1",name)
    return name or stem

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

def prepare(src,subs,title,kind,light,folder,progress):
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
                legendas.encode(leitor.imageio_ffmpeg.get_ffmpeg_exe(),src,tmp/target.name,subs,title=title)
            result=tmp/target.name
        elif leitor.is_prepared(src,light):
            result=tmp/target.name
            shutil.copyfile(src,result)
            with leitor.pdf.open(result) as d:
                d.set_metadata(dict(d.metadata,title=title))
                d.saveIncr()
        else:
            result=leitor.convert(src,light=light,order='manga' if kind=='Mangá' else 'hq',output_dir=tmp,custom_title=title,progress=progress)
        if target.exists():raise FileExistsError(target.name)
        result.rename(target)
    return target
