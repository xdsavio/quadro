"""Atualizações do repositório público do Quadro para Windows."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

VERSION = "0.9.1"
PROJECT = "xdsavio/quadro"
# ID permanente do projeto, inclusive depois de uma mudança de nome.
API = "https://api.github.com/repositories/1508111401/releases"
WEB = "https://github.com/" + PROJECT + "/releases"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    asset_id: int
    size: int
    digest: str


class GithubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        target=urllib.parse.urlsplit(newurl)
        if (target.scheme!='https' or not (target.hostname or '').endswith('.githubusercontent.com')
                or target.username or target.password or target.port not in (443,None)):
            raise UpdateError('O GitHub indicou um destino inesperado.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def github(resource, binary=False):
    req=urllib.request.Request(API+resource,headers={
        "Accept":"application/octet-stream" if binary else "application/vnd.github+json",
        "User-Agent":"Quadro/"+VERSION})
    try:
        return urllib.request.build_opener(GithubRedirect()).open(req,timeout=45 if binary else 12)
    except urllib.error.HTTPError as exc:
        if exc.code in (403,429):
            raise UpdateError("Limite de consultas do GitHub atingido. Tente mais tarde.") from None
        raise UpdateError("Não foi possível consultar a versão no GitHub.") from None


def parse(data):
    tag=data.get("tag_name","")
    if data.get("draft") or data.get("prerelease") or not re.fullmatch(r"v\d{1,6}\.\d{1,6}\.\d{1,6}",tag):
        raise UpdateError("A versão publicada não é uma versão estável.")
    version=tag[1:]
    name=f"Quadro-{version}-Windows-x64.zip"
    matches=[a for a in data["assets"] if a["name"]==name and a["state"]=="uploaded"]
    if len(matches)!=1:
        raise UpdateError("Pacote para Windows x64 indisponível.")
    asset=matches[0]
    digest=asset.get('digest') or ''
    if (not re.fullmatch('sha256:[a-f0-9]{64}',digest) or not 0<asset['size']<=800*1024**2
            or type(asset['id'])!=int or asset['id']<=0):
        raise UpdateError("O pacote publicado não tem dados de integridade válidos.")
    bullets=[line[2:].strip()[:200] for line in (data.get("body") or "").splitlines() if line.startswith("- ")]
    notes="\n\n".join("• "+x for x in bullets[:5])
    if type(asset.get("id")) is not int or asset["id"]<=0:raise UpdateError("Pacote sem identificador válido.")
    return Release(version,notes,asset['id'],asset['size'],digest[7:])


def latest():
    with github('/latest') as response:
        return parse(json.loads(response.read(1024*1024)))


def newer(release):
    return tuple(map(int,release.version.split('.')))>tuple(map(int,VERSION.split('.')))


def download(release,dest,progress):
    digest=hashlib.sha256()
    n=0
    start=time.monotonic()
    with github(f'/assets/{release.asset_id}',binary=True) as response, dest.open('xb') as f:
        while chunk:=response.read(512*1024):
            n+=len(chunk)
            if n>release.size or time.monotonic()-start>1800:
                raise UpdateError('Download interrompido. Confira a conexão.')
            digest.update(chunk)
            f.write(chunk)
            progress(f"Baixando a versão {release.version}   ·   {n*100//release.size}%")
    if n!=release.size or digest.hexdigest()!=release.digest:
        raise UpdateError('O arquivo recebido não corresponde ao publicado. A instalação foi cancelada.')


def extract(archive,stage):
    # Preserve o executável do atalho antigo ao atualizar uma instalação da Estante.
    name_on_disk='Estante' if Path(sys.executable).name.lower()=='estante.exe' else 'Quadro'
    seen=set()
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        if len(entries)>15000 or sum(e.file_size for e in entries)>1600*1024**2:
            raise UpdateError("Pacote acima do limite.")
        for e in entries:
            parts=e.filename.rstrip('/').split('/')
            name=e.filename.rstrip('/').casefold()
            if (parts[0]!='Quadro' or len(parts)<2 or name in seen
                    or (parts[1]!='_internal' and parts[1:] not in (['Quadro.exe'],['Como usar.txt']))
                    or any(not s or s.endswith(('.', ' ')) or re.search(r'[\\:\x00-\x1f]',s)
                           or os.path.isreserved(s) for s in parts)
                    or stat.S_ISLNK(e.external_attr>>16)):
                raise UpdateError("Estrutura do pacote inválida.")
            seen.add(name)
            if e.is_dir():
                continue
            parts[0]=name_on_disk
            if parts[1]=='Quadro.exe':parts[1]=name_on_disk+'.exe'
            out=stage.joinpath(*parts)
            out.parent.mkdir(parents=True,exist_ok=True)
            with z.open(e) as src, out.open('xb') as dest:
                shutil.copyfileobj(src,dest,512*1024)
    for path in [name_on_disk+'.exe','Como usar.txt','_internal/EstanteUpdate.exe']:
        if not (stage/name_on_disk/path).is_file():
            raise UpdateError('O pacote está incompleto.')


def stage_update(release,root,progress):
    if not newer(release):
        raise UpdateError('A versão instalada já é atual.')
    if shutil.disk_usage(root).free<release.size*4+150*1024**2:
        raise UpdateError('Libere espaço em disco antes de atualizar.')
    stage=Path(tempfile.mkdtemp(dir=root,prefix='.estante-update-'))
    try:
        archive=stage/'download.zip'
        download(release,archive,progress)
        progress('Preparando a instalação…')
        extract(archive,stage)
        archive.unlink()
        shutil.copyfile(root/'_internal/EstanteUpdate.exe',stage/'EstanteUpdate.exe')
        return stage
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True)
        raise


def location():
    internal=Path(__file__).resolve().parent
    if internal.name=='_internal' and (internal.parent/'Quadro.exe').is_file():
        return internal.parent


def install(release,progress):
    root=location()
    if root is None:
        raise UpdateError("Use o Quadro para Windows para instalar uma atualização.")
    stage=stage_update(release,root,progress)
    progress("Verificando a nova versão…")
    try:
        check=subprocess.run([str(stage/'Quadro/Quadro.exe'),'--health',release.version],
                             cwd=stage,creationflags=HIDDEN)
        if check.returncode:
            raise UpdateError("A nova versão não passou na verificação. A instalação atual foi mantida.")
        subprocess.Popen([str(stage/'EstanteUpdate.exe'),str(os.getpid()),release.version],
                         cwd=stage,creationflags=HIDDEN)
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True)
        raise


def cleanup():
    root=location()
    if not root:return
    for stage in root.glob('.estante-update-*'):
        try:
            if (not re.fullmatch(r'\.estante-update-[a-z0-9_]{8}',stage.name)
                    or stage.is_symlink() or stage.is_junction() or not stage.is_dir()):
                continue
            if {f.name for f in stage.iterdir()}=={'EstanteUpdate.exe'}:
                (stage/'EstanteUpdate.exe').unlink()
                stage.rmdir()
        except OSError:
            pass
