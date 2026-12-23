"""Fila persistida só no Windows. Nenhuma transferência recomeça sem um clique."""
from pathlib import Path
import hashlib
import json
import os
import tempfile
import time
import zipfile
import asyncio
import threading

import legendas
import media
import ipad


class Interrupted(Exception):
    pass


def state_path(filename):
    home = os.getenv("LOCALAPPDATA") or Path.home()/'AppData'/'Local'
    return Path(home)/'Quadro'/filename


def persist(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf8', dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        json.dump(payload, f, ensure_ascii=False)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def load(path):
    try:
        val = json.loads(path.read_text('utf8'))
        return val if isinstance(val, dict) else {}
    except (OSError, ValueError):
        return {}


def estimate(path, profile):
    """Retorna o número de páginas de origem e uma aproximação em bytes."""
    suffix = path.suffix.lower()
    if suffix in legendas.VIDEOS:
        import av
        with path.open('rb') as source, av.open(source,options={'protocol_whitelist':'none'}) as video:
            seconds = (video.duration or 0) / av.time_base
        return seconds, int(seconds * 330000) or path.stat().st_size
    if suffix == '.pdf':
        with media.leitor.pdf.open(path) as doc:
            count = len(doc)
    else:
        with (zipfile.ZipFile if zipfile.is_zipfile(path) else media.leitor.rarfile.RarFile)(path) as archive:
            count = sum('__MACOSX' not in n and not Path(n).name.startswith('._') and n.lower().endswith(('.jpg','.jpeg','.png','.webp','.bmp','.gif')) for n in archive.namelist())
    return count, count * {'Leve':205000, 'Adaptativo':325000, 'Normal':450000}[profile]


def fingerprint(path, stop):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(1024*1024):
            if stop.is_set():
                raise Interrupted()
            digest.update(block)
    return digest.digest()


def duration(n):
    n = max(1, round(n))
    return f'{n//60} min {n%60:02} s' if n>=60 else f'{n} s'


def process(todo, profile, output, destination, uid, stop, report, margin=6):
    good, bad, fingerprints = [], [], set()
    started = time.monotonic()
    def check():
        if stop.is_set():
            raise Interrupted()
    for i, (src, subs, name, kind) in enumerate(todo):
        def update(stage, pct):
            check()
            part = min(1,max(0,pct/100))
            done = i + part
            elapsed = time.monotonic()-started
            remaining = ''
            if done and elapsed>2:
                remaining = '    ·    Restam cerca de ' + duration(elapsed*(len(todo)-done)/done)
            report(f'{i}|{int(part*100)}|{stage}    ·    {name}{remaining}')
        try:
            check()
            if not src.is_file() or not all(p.is_file() for p in subs):
                raise ValueError('Arquivo ou legenda não encontrado. Confira a pasta de origem.')
            update('Conferindo',0)
            key = (fingerprint(src,stop),kind,tuple(fingerprint(p,stop) for p in subs))
            if key in fingerprints:
                raise ValueError('Conteúdo idêntico a outro item já concluído na fila.')
            count, _ = estimate(src,profile)
            def converted(index):
                update('Convertendo',min(99,100*index/max(count,1))*(.7 if uid else .99))
            with tempfile.TemporaryDirectory() as tmp:
                path = media.prepare(src,subs,name,kind,profile,Path(tmp) if uid else output,
                                      converted,cancel=stop.is_set,margin=margin)
                if uid:
                    check()
                    update('Enviando',70)
                    asyncio.run(ipad.upload(uid,path,lambda pct:update('Enviando',70+pct*.29),destination))
                good.append(i)
                fingerprints.add(key)
                report(f'{i}|100|Concluído    ·    {name}')
        except Interrupted:
            break
        except Exception as exc:
            if stop.is_set():
                break
            bad.append(f'{name} — {exc}')
            report(f'{i}|-1|Pendente    ·    {name}')
            if uid and isinstance(exc,(ConnectionError,TimeoutError)):
                break
    return good,bad,stop.is_set()
