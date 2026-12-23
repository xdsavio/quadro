"""Envio e edição de PDFs pessoais no iBooks do iOS 8.4.1."""
from contextlib import asynccontextmanager
from pathlib import Path
import hashlib
import plistlib
import uuid
import unicodedata

from pymobiledevice3.services.afc import AfcService, AFC_LOCK_EX, AFC_LOCK_UN

ROOT='/Books/Purchases/'
CATALOG=ROOT+'Purchases.plist'
LOCK=ROOT+'.Purchases.plist.lock'
BACKUP=ROOT+'.estante-anterior.plist'

def supported(d):
    return d.product_version=='8.4.1' and d.product_type in ('iPad2,1','iPad2,2','iPad2,3','iPad2,4')

def key(name):
    return unicodedata.normalize('NFC',name).casefold()

def append_pdf(raw, name, digest):
    db=plistlib.loads(raw)
    if not isinstance(db,dict) or not isinstance(db.get('Books'),list):
        raise ValueError('Catálogo incompatível.')
    title=Path(name).stem
    for book in db['Books']:
        if (key(book.get('Path',''))==key(name) or key(book.get('Name',''))==key(title)
                or book.get('Package Hash','').upper()==digest):
            raise FileExistsError('Este PDF ou título já está no iBooks.')
    db['Books'].append({'Name':title,'Path':name,'Package Hash':digest,
                        'Page Progression Direction':'default','s':'0','Inserted-By-iBooks':True})
    result=plistlib.dumps(db,fmt=plistlib.FMT_BINARY if raw.startswith(b'bplist') else plistlib.FMT_XML,sort_keys=False)
    if plistlib.loads(result)!=db:raise ValueError('Falha ao validar o catálogo.')
    return result

@asynccontextmanager
async def locked(a):
    if (await a.stat(LOCK))['st_ifmt']!='S_IFREG':raise ValueError('Bloqueio do catálogo indisponível.')
    h=await a.fopen(LOCK,'r+')
    try:
        await a.lock(h,AFC_LOCK_EX)
        try:yield
        finally:await a.lock(h,AFC_LOCK_UN)
    finally:await a.fclose(h)

async def replace(a,path,raw,expected=None):
    tmp=ROOT+'.'+uuid.uuid4().hex+'.tmp'
    try:
        await a.set_file_contents(tmp,raw)
        if await a.get_file_contents(tmp)!=raw:raise IOError('Cópia incompleta do catálogo.')
        if expected is not None and await a.get_file_contents(path)!=expected:
            raise IOError('O catálogo mudou durante o envio. Sincronize e tente novamente.')
        await a.rename(tmp,path)
    finally:
        if await a.exists(tmp):await a.rm_single(tmp)

async def upload(d,f,progress):
    if not supported(d):raise ValueError('O envio ao iBooks requer iPad 2 com iOS 8.4.1.')
    if f.suffix.lower()!='.pdf' or f.name.startswith('.') or '/' in f.name or '\\' in f.name:
        raise ValueError('Selecione um PDF com nome válido.')
    n=f.stat().st_size
    target=ROOT+f.name
    tmp=ROOT+'.'+uuid.uuid4().hex+'.part'
    async with AfcService(d) as a:
        for path,kind in [(ROOT.rstrip('/'),'S_IFDIR'),(CATALOG,'S_IFREG')]:
            if (await a.stat(path))['st_ifmt']!=kind:raise ValueError('Catálogo indisponível.')
        if await a.exists(target):raise FileExistsError('Nome já usado no iBooks.')
        digest=hashlib.md5(usedforsecurity=False)
        try:
            h=await a.fopen(tmp,'w')
            try:
                with f.open('rb') as src:
                    if src.read(5)!=b'%PDF-':raise ValueError('PDF inválido.')
                    src.seek(0)
                    while chunk:=src.read(512*1024):
                        digest.update(chunk)
                        await a.fwrite(h,chunk)
                        progress(src.tell()*95//n)
            finally:await a.fclose(h)
            if (await a.stat(tmp))['st_size']!=n:raise IOError('PDF incompleto.')
            async with locked(a):
                before=await a.get_file_contents(CATALOG)
                after=append_pdf(before,f.name,digest.hexdigest().upper())
                await replace(a,BACKUP,before)
                if await a.exists(target):raise FileExistsError('Nome já usado no iBooks.')
                await a.rename(tmp,target)
                try:
                    await replace(a,CATALOG,after,before)
                except Exception:
                    if await a.get_file_contents(CATALOG)==before:
                        await a.rm_single(target)
                    raise
                if await a.get_file_contents(CATALOG)!=after:raise IOError('Sincronize a biblioteca para confirmar o envio.')
            progress(100)
        finally:
            if await a.exists(tmp):await a.rm_single(tmp)

async def set_library_title(a,digest,old,new):
    """Solicita ao componente local a troca de título de um único PDF."""
    import asyncio
    import re
    if not re.fullmatch('[0-9A-F]{32}',digest):
        raise ValueError('Identificador inválido.')
    base='/Estante/'
    if not await a.exists(base+'version') or await a.get_file_contents(base+'version')!=b'1\n':
        raise ValueError('O componente de títulos do iBooks não está instalado neste iPad.')
    request=uuid.uuid4().hex.upper()
    tmp=base+'pending.'+request
    path=base+'Inbox/'+request
    reply=base+'reply.'+request
    data=':'.join((request,digest,old.encode().hex().upper(),new.encode().hex().upper()))
    if len(data)>4095:raise ValueError('Título muito longo.')
    try:
        await a.set_file_contents(tmp,(data+'\n').encode('ascii'))
        await a.rename(tmp,path)
        for _ in range(180):
            await asyncio.sleep(.15)
            if await a.exists(reply):
                result=(await a.get_file_contents(reply)).strip()
                if result==b'ok':return
                if result==b'busy':
                    raise ValueError('Feche o iBooks pelo seletor de apps do iPad antes de renomear.')
                if result==b'pending':
                    raise ValueError('O iBooks ainda não registrou este PDF. Abra o iBooks, espere a capa aparecer em PDFs e feche o app pelo seletor. Depois clique em Tentar novamente.')
                if result==b'conflict':
                    raise ValueError('Se acabou de enviar o PDF, abra o iBooks e espere a capa aparecer. Feche o iBooks pelo seletor de apps. Se o título mudou, clique em Sincronizar antes de editar.')
                raise ValueError('O iBooks não conseguiu confirmar o novo título.')
        raise TimeoutError('O iPad não confirmou a alteração. Confira o iBooks e tente novamente.')
    finally:
        for file in (tmp,path,reply):
            try:
                if await a.exists(file):await a.rm_single(file)
            except Exception:pass


async def rename_title(d, item, title):
    """Mantém o PDF, o identificador e a posição de leitura. Altera os dois catálogos."""
    if not supported(d) or not item['name'].lower().endswith('.pdf'):
        raise ValueError('Edição indisponível nesta versão do iBooks.')
    async with AfcService(d) as a:
        async with locked(a):
            original=await a.get_file_contents(CATALOG)
            db=plistlib.loads(original)
            matches=[b for b in db['Books'] if b['Path']==item['name']]
            if len(matches)!=1:
                raise ValueError('Sincronize a biblioteca e tente de novo.')
            book=matches[0]
            if (not item.get('digest') or item['digest']!=book.get('Package Hash')
                    or item['title']!=book.get('Name',Path(book['Path']).stem)):
                raise ValueError('O título mudou no iPad. Sincronize a biblioteca.')
            old=book.get('Name',Path(book['Path']).stem)
            if any(other is not book and key(other.get('Name',''))==key(title) for other in db['Books']):
                raise ValueError('Já existe outro livro com esse título.')
            book['Name']=title
            fmt=plistlib.FMT_BINARY if original.startswith(b'bplist') else plistlib.FMT_XML
            changed=plistlib.dumps(db,fmt=fmt,sort_keys=False)
            if plistlib.loads(changed)!=db:raise ValueError('Falha na validação do título.')
            await replace(a,BACKUP,original)
            await set_library_title(a,item['digest'],old,title)
            try:
                await replace(a,CATALOG,changed,original)
                if await a.get_file_contents(CATALOG)!=changed:
                    raise IOError('Confira o nome no iBooks e atualize a biblioteca.')
            except Exception:
                if await a.get_file_contents(CATALOG)==original:
                    await set_library_title(a,item['digest'],title,old)
                raise
