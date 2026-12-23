import unittest
from datetime import datetime
import tempfile
from pathlib import Path
import plistlib
from PIL import Image,ImageDraw
import io
import json
import asyncio

import adaptativo
import progresso
import previa
from test_biblioteca import example


class Tests(unittest.TestCase):
    def test_adaptive(self):
        im=Image.new('RGB',(1900,2100),'white')
        draw=ImageDraw.Draw(im)
        draw.rectangle((40,40,1850,2050),fill='orange')
        self.assertEqual(adaptativo.trim(im,0).size,im.size)
        self.assertLess(adaptativo.trim(im).width,1900)
        plain,q=adaptativo.optimize(im.copy())
        self.assertEqual(plain.height,1152)
        self.assertEqual(plain.getpixel((600,600)),(255,165,0))
        for x in range(60,1820,10):
            draw.line((x,80,x,2020),fill='black',width=5)
        detail,q2=adaptativo.optimize(im)
        self.assertEqual(detail.height,1792)
        self.assertGreater(q2,q)

    def test_preview(self):
        with tempfile.TemporaryDirectory() as folder:
            path=example(Path(folder)/'Original.cbz')
            for profile in ('Normal','Adaptativo','Leve'):
                pages,n,count=previa.sample(path,'manga',profile,0,3)
                self.assertEqual(len(pages),2)
                self.assertEqual(count,1)
                self.assertGreater(n,200)
                self.assertEqual(Image.open(io.BytesIO(pages[0])).size,(768,1024))
            self.assertEqual(list(path.parent.iterdir()),[path])

    def test_reader(self):
        import app,leitura_pc,os
        from unittest.mock import patch
        qt=app.QApplication.instance() or app.application()
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,LOCALAPPDATA=folder):
            src=example(Path(folder)/'Exemplo.cbz')
            f=leitura_pc.leitor.convert(src,order='manga',output_dir=Path(folder))
            reader=leitura_pc.Reader(None,f)
            reader.setAttribute(app.Qt.WA_DontShowOnScreen)
            reader.show()
            qt.processEvents()
            self.assertTrue(reader.rtl.isChecked())
            reader.preload()
            self.assertEqual(len(reader.cached),2)
            reader.direction(-1)
            self.assertEqual(reader.page,2)
            reader.close()
            again=leitura_pc.Reader(None,f)
            self.assertEqual(again.page,2)
            again.dispose()

    def test_offset(self):
        rec={'annotationAssetID':'ABC','annotationType':3,'annotationModificationDate':datetime(2024,1,2),
             'plUserData':plistlib.dumps({'pageOffset':12})}
        raw=plistlib.dumps({'1.2':{'BKBookmark':[rec,dict(rec,annotationDeleted=True),
            dict(rec,annotationType=1),dict(rec,plUserData=b'invalid'),
            dict(rec,annotationModificationDate=datetime(2024,1,1),plUserData=plistlib.dumps({'pageOffset':0}))]}})
        self.assertEqual(progresso.ibooks(raw),{'abc':13})
        self.assertEqual(progresso.describe({'page':13,'total':57}),'13/57  ·  23%')
        class Device:
            async def stat(self,path):
                return {'st_ifmt':'S_IFREG','st_size':20}
            async def get_file_contents(self,path):
                if path.endswith('.plist'):return raw
                return json.dumps({'ABC':dict(page=15,total=57)})
        items=[dict(digest='ABC',area='iBooks')]
        asyncio.run(progresso.read(Device(),items,True))
        self.assertEqual(items[0]['progress']['page'],13)
        self.assertEqual(items[0]['reader']['page'],15)
