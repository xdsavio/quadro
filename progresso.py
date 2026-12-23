"""Importação somente de leitura. O iBooks e o Quadro Reader têm marcadores independentes."""
import json
import plistlib
import math
from datetime import datetime,timezone


def ibooks(raw):
    obj=plistlib.loads(raw).get('1.2',{})
    found={}
    for record in obj.get('BKBookmark',[]):
        try:
            if record.get('annotationDeleted') or record.get('annotationType')!=3:
                continue
            key=record['annotationAssetID'].casefold()
            if not key:continue
            offset=plistlib.loads(record['plUserData'])['pageOffset']
            if type(offset) is not int or not 0<=offset<100000:continue
            stamp=record.get('annotationModificationDate',0)
            if isinstance(stamp,datetime):
                stamp=stamp.replace(tzinfo=timezone.utc).timestamp()
            if not isinstance(stamp,(int,float)) or not math.isfinite(stamp):stamp=0
            if key not in found or stamp>=found[key][0]:
                found[key]=(stamp,offset+1)
        except (AttributeError,KeyError,TypeError,ValueError,OverflowError,plistlib.InvalidFileException):
            continue
    return {k:v[1] for k,v in found.items()}


def valid(value):
    return (isinstance(value,dict) and type(value.get('page')) is int
            and type(value.get('total')) is int and 1<=value['page']<=value['total']<=100000)


def describe(value):
    if not value:return ''
    if not valid(value):return f"Pág. {value['page']}"
    page,total=value['page'],value['total']
    pct=100 if page==total else min(99,round(100*page/total))
    return f'{page}/{total}  ·  {pct}%'


async def read(a, items, supported):
    async def get(path):
        info=await a.stat(path)
        if info['st_ifmt']=='S_IFREG' and 0<info['st_size']<=8*1024*1024:
            return await a.get_file_contents(path)
        return b''
    if supported:
        try:
            marks=ibooks(await get('/Books/iBooksData2.plist'))
            for item in items:
                page=marks.get(item.get('digest','').casefold())
                if page:item['progress']={'page':page,'source':'iBooks'}
        except Exception:
            pass  # Um marcador opcional nunca bloqueia o catálogo.
    try:
        reader=json.loads(await get('/Leitura/.quadro-reader.json'))
        for item in items:
            if item['area']=='VLC':continue
            key=item.get('digest') or f"{item['name']}:{item['bytes']}"
            mark=reader.get(key)
            if valid(mark):
                item['reader']={'page':mark['page'],'total':mark['total'],'source':'Reader'}
                item.setdefault('progress',item['reader'])
    except Exception:
        pass
