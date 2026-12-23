"""Capas de PDFs e vídeos por USB, com leitura por blocos."""
import asyncio
from collections import OrderedDict
from contextlib import AsyncExitStack, closing
import hashlib
import io
import os
from pathlib import Path
import tempfile
import threading

from PIL import Image
import pypdfium2 as pdf

import ipad
import video_art


BLOCK = 128 * 1024
LOCK = threading.Lock()  # O PDFium só pode ser usado por uma thread de cada vez.


def folder(uid):
    local = os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local'
    return Path(local) / 'Quadro' / 'Capas' / hashlib.sha256(uid.encode()).hexdigest()[:24]


def key(item):
    identity = (item['area'], item['name'], item['bytes'], item.get('digest'), item.get('mtime'))
    return hashlib.sha256(repr(identity).encode()).hexdigest()


def cached(path):
    try:
        if path.stat().st_size > 512 * 1024:
            return None
        data = path.read_bytes()
        with Image.open(io.BytesIO(data)) as im:
            if im.format != 'JPEG' or im.width > 480 or im.height > 510:
                return None
            im.load()
        return data
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def store(path, data):
    name = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            name = Path(tmp.name)
            tmp.write(data)
        name.replace(path)
    except OSError:
        # A falta de permissão para gravar o cache não impede a exibição.
        if name is not None:
            try:
                name.unlink(missing_ok=True)
            except OSError:
                pass


def prime(uid, items, complete=True):
    root = folder(uid)
    active = set()
    for item in items:
        if item['area'] not in (ipad.BOOKS, ipad.SHELF, ipad.VLC):
            continue
        item['cover_key'] = key(item)
        path = root / (item['cover_key'] + '.jpg')
        active.add(path.name)
        if item.get('progress') and not item['progress'].get('total'):
            try:
                total=int(path.with_suffix('.count').read_text('ascii'))
                if item['progress']['page']<=total<=100000:item['progress']['total']=total
            except (OSError,ValueError):pass
        data = cached(path)
        if data:
            item['cover'] = data
    if complete:
        for f in root.glob('*.jpg'):
            if f.name not in active and len(f.stem) == 64 and all(c in '0123456789abcdef' for c in f.stem):
                try:
                    f.unlink()
                    f.with_suffix('.count').unlink(missing_ok=True)
                except OSError:
                    pass


class RemoteFile(io.RawIOBase):
    def __init__(self, size, fetch, stop):
        self.size = size
        self.fetch = fetch
        self.stop = stop
        self.pos = 0
        self.blocks = OrderedDict()
        self.error = None

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0, self.pos, self.size)[whence] + offset
        return self.pos

    def readinto(self, buf):
        # Não propagar exceções de leitura para as bibliotecas nativas.
        try:
            if self.error or not 0 <= self.pos <= self.size:
                return 0
            out = memoryview(buf).cast('B')
            n = min(len(out), self.size - self.pos)
            done = 0
            while done < n:
                if self.stop():
                    raise InterruptedError()
                start = self.pos // BLOCK * BLOCK
                if start not in self.blocks:
                    length = min(BLOCK, self.size - start)
                    block = self.fetch(start, length)
                    if len(block) != length:
                        raise IOError('Leitura incompleta do PDF.')
                    self.blocks[start] = block
                    if len(self.blocks) > 32:
                        self.blocks.popitem(last=False)
                self.blocks.move_to_end(start)
                offset = self.pos - start
                chunk = self.blocks[start][offset:offset + n - done]
                out[done:done + len(chunk)] = chunk
                done += len(chunk)
                self.pos += len(chunk)
            return done
        except Exception as exc:
            self.error = exc
            return 0


def thumbnail(source, item=None):
    with LOCK, pdf.PdfDocument(source) as doc, closing(doc[0]) as page:
        if item is not None:item['total']=len(doc)
        w, h = page.get_size()
        with closing(page.render(scale=min(359/w, 509/h))) as bitmap:
            output = io.BytesIO()
            bitmap.to_pil().convert('RGB').save(output, 'JPEG', quality=85)
            return output.getvalue()


def needed(i):
    return i.get('cover_key') and (not i.get('cover') or (i.get('progress') and not i['progress'].get('total')))


def load(uid, items, emit, stop=lambda:False):
    """Roda fora da janela. Cada PDF tem seu próprio arquivo e identificador."""
    todo = [i for i in items if needed(i)]
    if not todo or stop():
        return
    root = folder(uid)
    with asyncio.Runner() as runner:
        def run(task):
            return runner.run(asyncio.wait_for(task, 12))

        for video in (False, True):
            group = [i for i in todo if (i['area'] == ipad.VLC) == video]
            if stop() or not group:
                continue
            stack = AsyncExitStack()
            try:
                d, _ = run(stack.enter_async_context(ipad.device(uid)))
                if video:
                    a, base = run(stack.enter_async_context(ipad.storage(d, ipad.VLC)))
                    if not base:
                        continue
                else:
                    a = run(stack.enter_async_context(ipad.AfcService(d)))
                for item in group:
                    if stop():
                        return
                    if video:
                        prefix = base + '/'
                    else:
                        prefix = ipad.ibooks.ROOT if item['area'] == ipad.BOOKS else '/Leitura/'
                    path = prefix + ipad.safe(item['name'])
                    try:
                        data = _preview(run, a, path, item, video, stop)
                    except (TimeoutError, ConnectionError, InterruptedError):
                        break
                    except Exception:
                        # O próximo arquivo ainda pode ter uma capa válida.
                        continue
                    if data and not stop():
                        store(root / (item['cover_key'] + '.jpg'), data)
                        if item.get('total'):
                            store(root / (item['cover_key']+'.count'),str(item['total']).encode('ascii'))
                        emit(item['cover_key'], data)
            finally:
                run(stack.aclose())


def _preview(run, a, path, item, video, stop):
    stat = run(a.stat(path))
    if (stat['st_ifmt'] != 'S_IFREG' or stat['st_size'] != item['bytes']
            or str(stat.get('st_mtime')) != item['mtime']):
        return None
    handle = run(a.fopen(path, 'r'))
    try:
        async def read(offset, length):
            await a.fseek(handle, offset)
            return await a.fread(handle, length)
        with RemoteFile(item['bytes'], lambda x,y: run(read(x,y)), stop) as source:
            data = video_art.thumbnail(source, stop) if video else thumbnail(source,item)
            if source.error:
                raise source.error
            return data
    finally:
        run(a.fclose(handle))
