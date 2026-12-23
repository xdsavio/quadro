"""USB via serviços de compartilhamento da Apple. Integração com o iBooks para PDFs locais."""
from contextlib import asynccontextmanager
import asyncio, plistlib, uuid, re
from pathlib import Path
from pymobiledevice3.usbmux import list_devices
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.afc import AfcService
from pymobiledevice3.services.house_arrest import HouseArrestService
import ibooks, progresso
VLC='VLC'
SHELF='Leitura'
BOOKS='iBooks'

def choose_usb(ids,expected=None):
    if not ids:
        raise ValueError('Conecte um iPad por USB e desbloqueie a tela.')
    if expected:
        if ids.count(expected)!=1:
            raise ValueError('O dispositivo mudou. Sincronize a biblioteca.')
        return expected
    if len(ids)==1:return ids[0]
    # Não abrir sessões nos demais aparelhos para descobrir de quem são.
    from covers import folder
    known=[uid for uid in ids if folder(uid).is_dir()]
    if len(known)==1:return known[0]
    raise ValueError('Deixe apenas um iPad conectado.')

@asynccontextmanager
async def device(expected=None):
    import os
    if os.getenv('QUADRO_OFFLINE')=='1':
        raise ConnectionError('Modo local')
    ids=[x.serial for x in await list_devices() if x.is_usb]
    uid=choose_usb(ids,expected)
    async with await create_using_usbmux(serial=uid,connection_type='USB',autopair=False) as d:
        if not d.product_type.startswith('iPad') or not d.paired:
            raise ValueError('Desbloqueie o iPad e confirme a conexão nos Dispositivos Apple.')
        yield d,uid

@asynccontextmanager
async def storage(d,area,create=False):
    if area not in (SHELF,VLC):raise ValueError('Remova livros no próprio iBooks.')
    if area==VLC:
        a=await HouseArrestService.create(d,'org.videolan.vlc-ios',documents_only=True)
        folder='/Documents'
    else:
        a=AfcService(d)
        folder='/Leitura'
    async with a:
        if not await a.exists(folder):
            if not create:
                yield a,None
                return
            await a.makedirs(folder)
        if (await a.stat(folder))['st_ifmt']!='S_IFDIR':raise ValueError('Pasta indisponível.')
        yield a,folder

def safe(name):
    if not name or name in ['.','..'] or '/' in name or '\\' in name or '\0' in name:
        raise ValueError('Nome inválido.')
    return name

async def scan():
    async with device() as (d,uid):
        disk=await d.get_value(domain='com.apple.disk_usage')
        info=dict(direct=ibooks.supported(d),uid=uid,model='iPad 2' if d.product_type in ('iPad2,1','iPad2,2','iPad2,3','iPad2,4') else 'iPad',version=d.product_version,free=disk['TotalDataAvailable'],total=disk['TotalDataCapacity'])
        try:info['battery']=(await d.get_value(domain='com.apple.mobile.battery')).get('BatteryCurrentCapacity')
        except Exception:pass
        items=[]
        missing=[]
        for area in [SHELF,VLC]:
            try:
                async with storage(d,area) as (a,root):
                    if not root:continue
                    for n in await a.listdir(root):
                        if n.startswith('.') or not n.lower().endswith(('.mp4','.mov','.avi','.mkv','.m4v','.webm') if area==VLC else '.pdf'):continue
                        s=await a.stat(root+'/'+safe(n))
                        if s['st_ifmt']=='S_IFREG':
                            items.append(dict(area=area,name=n,bytes=s['st_size'],mtime=str(s.get('st_mtime'))))
            except Exception:missing.append(area)
        try:
            async with AfcService(d) as a:
                root='/Books/Purchases/'
                db=plistlib.loads(await a.get_file_contents(root+'Purchases.plist'))
                info['direct']=info['direct'] and await a.exists(ibooks.LOCK)
                for b in db['Books']:
                    n=b.get('Path','')
                    if n.lower().endswith('.pdf') and '/' not in n:
                        s=await a.stat(root+safe(n))
                        items.append(dict(area=BOOKS,name=n,bytes=s['st_size'],mtime=str(s.get('st_mtime')),digest=b.get('Package Hash',''),title=b.get('Name',Path(n).stem)))
        except Exception:
            missing.append(BOOKS)
            info['direct']=False
        try:
            async with AfcService(d) as a:
                await asyncio.wait_for(progresso.read(a,items,info['direct']),5)
        except Exception:
            pass
        return info,items,missing

async def remove(uid,item):
    async with device(uid) as (d,_):
        async with storage(d,item['area']) as (a,root):
            path=root+'/'+safe(item['name'])
            s=await a.stat(path)
            if s['st_ifmt']!='S_IFREG' or (s['st_size'],str(s.get('st_mtime')))!=(item['bytes'],item['mtime']):
                raise ValueError('Arquivo alterado. Sincronize a biblioteca antes de excluir.')
            await a.rm_single(path)

async def upload(uid,f,progress,destination=BOOKS):
    area=VLC if f.suffix.lower()=='.mp4' else destination
    length=f.stat().st_size
    async with device(uid) as (d,_):
        free=(await d.get_value(domain='com.apple.disk_usage'))['TotalDataAvailable']
        if free < length+500000000:raise ValueError('Espaço insuficiente. Deixe 500 MB livres no iPad.')
        if area==BOOKS:
            return await ibooks.upload(d,f,progress)
        async with storage(d,area,True) as (a,root):
            path=root+'/'+safe(f.name)
            if await a.exists(path):raise FileExistsError('Este nome já existe no iPad.')
            temp=root+'/.'+uuid.uuid4().hex+'.part'
            try:
                h=await a.fopen(temp,'w')
                try:
                    with f.open('rb') as stream:
                        while chunk:=stream.read(512*1024):
                            await a.fwrite(h,chunk)
                            progress(stream.tell()*100//length)
                finally:await a.fclose(h)
                if (await a.stat(temp))['st_size']!=length:raise IOError('Transferência incompleta.')
                if await a.exists(path):raise FileExistsError('Este nome já existe no iPad.')
                await a.rename(temp,path)
            finally:
                if await a.exists(temp):await a.rm_single(temp)

async def from_shelf(uid,item,title,report):
    """Importa sem modificar o PDF original em Leitura."""
    from media import valid
    import tempfile
    if item['area']!=SHELF or not item['name'].lower().endswith('.pdf'):
        raise ValueError('Escolha um PDF da pasta Leitura.')
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/(valid(title)+'.pdf')
        async with device(uid) as (d,_):
            async with storage(d,SHELF) as (a,root):
                path=root+'/'+safe(item['name'])
                s=await a.stat(path)
                if s['st_ifmt']!='S_IFREG' or (s['st_size'],str(s.get('st_mtime')))!=(item['bytes'],item['mtime']):
                    raise ValueError('Arquivo alterado. Sincronize a biblioteca.')
                h=await a.fopen(path,'r')
                try:
                    with f.open('wb') as data:
                        while data.tell()<s['st_size']:
                            block=await a.fread(h,min(s['st_size']-data.tell(),512*1024))
                            if not block:raise IOError('PDF incompleto.')
                            data.write(block)
                            report(data.tell()*40//s['st_size'])
                finally:await a.fclose(h)
        await upload(uid,f,lambda pct:report(40+pct*60//100),BOOKS)

async def rename(uid,item,title):
    from media import valid
    title=valid(title)
    area=item['area']
    source=safe(item['name'])
    async with device(uid) as (d,_):
        if area==BOOKS:
            return await ibooks.rename_title(d,item,title)
        async with storage(d,area) as (a,root):
            target=safe(title+Path(source).suffix)
            if source==target:return
            if not root or len(target.encode('utf8'))>255 or target.startswith('.'):
                raise ValueError('Nome ou pasta inválida.')
            old=root+'/'+source
            new=root+'/'+target
            s=await a.stat(old)
            if s['st_ifmt']!='S_IFREG' or (s['st_size'],str(s.get('st_mtime')))!=(item['bytes'],item['mtime']):
                raise ValueError('Arquivo alterado. Sincronize a biblioteca.')
            if any(ibooks.key(n)==ibooks.key(target) and n!=source for n in await a.listdir(root)):
                raise FileExistsError('Já existe um arquivo com esse nome.')
            await a.rename(old,new)
            if (await a.stat(new))['st_size']!=item['bytes']:
                raise IOError('Confira o nome no iPad e sincronize a biblioteca.')
