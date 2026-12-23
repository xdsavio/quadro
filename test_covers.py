import io
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import covers
import ipad
import leitor


def sample():
    with leitor.pdf.open() as doc:
        doc.new_page(width=400, height=600).insert_text((30, 50), 'Primeira página')
        doc.new_page(width=600, height=300)
        return doc.tobytes()


class Covers(unittest.TestCase):
    def test_usb_uses_unique_known_tablet(self):
        ids=['phone','tablet']
        with self.assertRaises(ValueError):ipad.choose_usb(ids)
        covers.folder('tablet').mkdir(parents=True)
        self.assertEqual(ipad.choose_usb(ids),'tablet')
        covers.folder('phone').mkdir(parents=True)
        with self.assertRaises(ValueError):ipad.choose_usb(ids)
        self.assertEqual(ipad.choose_usb(ids,'tablet'),'tablet')
        with self.assertRaises(ValueError):ipad.choose_usb(['phone'],'tablet')
        with self.assertRaises(ValueError):ipad.choose_usb([],'tablet')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.dict('os.environ', LOCALAPPDATA=tmp.name))
        self.data = sample()
        self.book = dict(area=ipad.BOOKS, name='Volume 1.pdf', digest='01',
                         mtime='1', bytes=len(self.data))

    def test_first_page(self):
        with covers.RemoteFile(len(self.data), lambda p,n:self.data[p:p+n], lambda:False) as f:
            image = covers.thumbnail(f)
        with Image.open(io.BytesIO(image)) as im:
            self.assertLess(im.width, im.height)
            self.assertLessEqual(im.height,510)

    def test_seek_and_cancel(self):
        data = bytes(range(256)) * 1500
        calls = []
        def fetch(pos,n):
            calls.append(pos)
            return data[pos:pos+n]
        stop = False
        with covers.RemoteFile(len(data),fetch,lambda:stop) as stream:
            stream.seek(covers.BLOCK-5)
            self.assertEqual(stream.read(30),data[covers.BLOCK-5:covers.BLOCK+25])
            stream.seek(0)
            self.assertEqual(stream.read(10),data[:10])
            self.assertEqual(calls,[0,covers.BLOCK])
            stop = True
            self.assertEqual(stream.read(10),b'')
            self.assertIsInstance(stream.error,InterruptedError)

    def test_cache(self):
        key = covers.key(self.book)
        path = covers.folder('ipad') / (key+'.jpg')
        image = covers.thumbnail(io.BytesIO(self.data))
        covers.store(path,image)
        renamed = self.book | {'title':'Novo'}
        covers.prime('ipad',[renamed])
        self.assertEqual(renamed['cover'],image)
        covers.prime('outro',[self.book])
        self.assertNotIn('cover',self.book)
        self.assertEqual(covers.key(renamed),key)
        self.assertNotEqual(covers.key(self.book | {'digest':'02'}),key)
        covers.prime('ipad',[],False)
        self.assertTrue(path.exists())
        path.write_bytes(b'incompleto')
        self.assertIsNone(covers.cached(path))
        covers.prime('ipad',[])
        self.assertFalse(path.exists())

    def test_corrupt_book_does_not_hide_next(self):
        files={'bad.pdf': b'invalid!', 'ok.pdf': self.data}
        items = [self.book | dict(name=k,bytes=len(data)) for k,data in files.items()]
        covers.prime('ipad',items)
        class AFC:
            async def stat(self,path):
                return dict(st_ifmt='S_IFREG',st_mtime=1,st_size=len(files[Path(path).name]))
            async def fopen(self,path,mode):
                return io.BytesIO(files[Path(path).name])
            async def fseek(self,handle,offset):
                handle.seek(offset)
            async def fread(self,handle,n):
                return handle.read(n)
            async def fclose(self,handle):
                handle.close()
        @asynccontextmanager
        async def device(uid):
            yield ('test',uid)
        @asynccontextmanager
        async def afc(device):
            yield AFC()
        out={}
        with patch.object(ipad,'device',device), patch.object(ipad,'AfcService',afc):
            covers.load('ipad',items,out.__setitem__)
        self.assertEqual(list(out),[items[1]['cover_key']])
        self.assertTrue(out[items[1]['cover_key']])
        items[1]['progress']={'page':1}
        covers.prime('ipad',items)
        self.assertGreaterEqual(items[1]['progress']['total'],1)
