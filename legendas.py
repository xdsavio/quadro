"""Conversão para o iPad com legendas gravadas na imagem."""
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

VIDEOS = {'.mp4', '.mkv', '.mov', '.avi', '.webm', '.m4v'}
SUBS = {'.srt', '.ass', '.ssa', '.vtt'}
FILTRO = [('Livros, vídeos e legendas', '*.cbz *.cbr *.zip *.rar *.pdf *.mp4 *.mkv *.mov *.avi *.webm *.m4v *.srt *.ass *.ssa *.vtt')]
SCALE = "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"


def match(video, sub):
    base = video.stem.casefold()
    name = sub.stem.casefold()
    if name == base:
        return True
    if not name.startswith(base) or name[len(base)] not in ' ._-[(':
        return False
    # Evita confundir o episódio 1 com o 10 ou com capítulos numerados.
    return not re.search(r'\d', name[len(base):])


def files(names):
    paths = [Path(n).resolve() for n in names]
    subs = [s for s in paths if s.suffix.lower() in SUBS]
    videos = [v for v in paths if v.suffix.lower() in VIDEOS]
    if subs and not videos:
        print('Selecione também o vídeo que acompanha a legenda.')
    for f in paths:
        if f in subs:
            continue
        explicit = []
        if f in videos:
            if len(videos) == 1 and len(subs) == 1:
                explicit = subs
            else:
                explicit = [s for s in subs if match(f, s)]
        yield f, explicit


def sidecars(f):
    return sorted((p for p in f.parent.iterdir()
                   if p.suffix.lower() in SUBS and match(f, p) and p.is_file()),
                  key=lambda p: p.name.casefold())


def rank(label, external):
    s = unicodedata.normalize('NFKD', label.lower()).encode('ascii','ignore').decode()
    s = re.sub('[^a-z0-9]+', ' ', s)
    br = re.search(r'\b(pt ?br|por ?br|pob|brazilian|brazil|brasil|brasileiro|br)\b', s)
    pt = re.search(r'\b(pt|por|portugues|portuguese)\b', s)
    partial = re.search(r'\b(forced|forcad[ao]s?|signs|songs|placas|letreiros|karaoke)\b', s)
    language = 4 if br else 3 if pt else 2 if external and not s.strip() else 1
    return (not partial, language, external, '(default)' in label.lower())


def tracks(exe, f):
    info = subprocess.run([exe,'-nostdin','-hide_banner','-i',str(f)],
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stderr=subprocess.PIPE, encoding='utf-8', errors='replace').stderr
    parts = re.split(r'(?m)^\s*Stream #0:', info)[1:]
    subs = []
    for part in parts:
        head = part.splitlines()[0]
        m = re.match(r'\d+(?:\[.*?\])?(?:\(([^)]*)\))?: Subtitle: (\w+)', head)
        if m:
            title = re.search(r'(?im)^\s*title\s*:\s*(.*)$', part)
            label = ' '.join([m[1] or '', title[1] if title else '', head[m.end():]])
            subs.append((rank(label, False), None, len(subs), m[2], label.strip()))
    return subs


def filter_path(path):
    # FFmpeg interpreta os escapes primeiro no grafo, depois nas opções.
    value = path.resolve().as_posix()
    value = re.sub(r"([\\':])", r"\\\1", value)
    return re.sub(r"([\\'\[\],;])", r"\\\1", value)


def normalize(src, folder):
    raw = src.read_bytes()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        text = raw.decode('utf-16')
    else:
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252')
    out = folder / ('sub' + src.suffix.lower())
    out.write_bytes(text.replace('\r\n','\n').replace('\r','\n').encode('utf-8'))
    return out


def encode(exe, f, dest, explicit=None, title=None, cancel=lambda:False, progress=None):
    f = f.resolve()
    options = [] if explicit else tracks(exe, f)
    for sub in explicit or sidecars(f):
        tag = sub.stem[len(f.stem):] if match(f,sub) else sub.stem
        options.append((rank(tag,True), sub, None, sub.suffix.lower()[1:], sub.name))
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        output = folder / 'video.mp4'
        args = [exe,'-nostdin','-hide_banner','-loglevel','error','-nostats','-progress','pipe:1','-i',str(f)]
        import video_art
        cover = video_art.local(f, embedded_only=True)
        if cover:
            poster = folder / 'cover.jpg'
            poster.write_bytes(cover)
            args += ['-i', str(poster)]
        vf = SCALE
        bitmap = False
        if options:
            _, external, idx, codec, label = max(options, key=lambda t:t[0])
            print('Legenda escolhida:', label or codec, flush=True)
            if codec in {'hdmv_pgs_subtitle','dvd_subtitle','dvb_subtitle','xsub'}:
                bitmap = True
                args += ['-filter_complex',f'[0:V:0][0:s:{idx}]overlay=eof_action=pass:repeatlast=0,{SCALE}[v]', '-map','[v]']
            else:
                source = normalize(external, folder) if external else f
                vf += ',subtitles=filename=' + filter_path(source)
                if not external:
                    vf += ':si=' + str(idx)
                if codec not in {'ass','ssa'}:
                    vf += ":force_style='FontName=Arial,FontSize=18,Outline=1.3,Shadow=0.5,MarginV=14'"
        else:
            print('Sem legenda detectada. Convertendo apenas vídeo e áudio.', flush=True)
        if not bitmap:
            args += ['-map','0:V:0','-filter:v:0',vf]
        if cover:
            args += ['-map','1:v:0','-c:v:1','copy','-disposition:v:1','attached_pic']
        args += ['-map','0:a:0?','-fpsmax:v:0','30','-c:v:0','libx264','-pix_fmt:v:0','yuv420p',
                 '-profile:v:0','main','-level:v:0','3.1','-preset:v:0','veryfast','-crf:v:0','21',
                 '-c:a','aac','-ac','2','-ar','48000','-b:a','128k',
                 '-metadata','title='+ (title or f.stem),'-movflags','+faststart','-n',str(output)]
        with subprocess.Popen(args,stdout=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as worker:
            try:
                for line in worker.stdout:
                    if cancel():raise InterruptedError
                    if progress and line.startswith(b'out_time_us='):
                        val=line.partition(b'=')[2].strip()
                        if val.isdigit():progress(int(val)/1000000)
                if worker.wait():
                    raise ValueError('Falha na conversão. Confira o vídeo e a legenda. O original foi preservado.')
            finally:
                if worker.poll() is None:
                    worker.terminate()
                    worker.wait()
        os.rename(output, dest)
