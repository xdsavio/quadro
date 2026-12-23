"""Cenários de uso sem aparelho, sem rede e sem dados da biblioteca verdadeira."""
import io
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image
import app
import catalogo
import fila
import media


def example(path):
    data=io.BytesIO()
    Image.new('RGB',(810,600),'orange').save(data,'PNG')
    with zipfile.ZipFile(path,'w') as z:
        z.writestr('pagina.png',data.getvalue())
    return path


class Library(unittest.TestCase):
    def setUp(self):
        home=tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root=Path(home.name)

    def test_title(self):
        self.assertEqual(media.clean('Orbitas 003 (2010) (digital) (Grupo);'),'Orbitas - 03')
        self.assertEqual(media.clean('[Grupo] Aurora S01E03 1080p'),'Aurora - T01E03')
        self.assertEqual(media.clean('Cidade 2025'),'Cidade 2025')
        self.assertIsNone(catalogo.issue('Aurora Preview'))

    def test_groups(self):
        data=[dict(name='x.pdf',title=t,bytes=10) for t in ('Órbita 03','Órbita - 01','Órbita Preview')]
        result=catalogo.groups(data)
        self.assertEqual(len(result),2)
        self.assertEqual(result[1]['missing'],[2])
        self.assertEqual(result[1]['bytes'],20)
        self.assertEqual(result[1]['members'][0]['title'],'Órbita - 01')
        self.assertNotIn('members',data[0])

    def test_conflicts(self):
        for new in ['B','b','../file']:
            with self.assertRaises(ValueError):
                catalogo.validate_plan([('A',new)],['A','B'],media.valid)
        self.assertEqual(catalogo.validate_plan([('A','a')],['A'],media.valid),[('A','a')])

    def test_duplicate_and_cancel(self):
        paths=[example(self.root/(name+'.cbz')) for name in ('A','B')]
        paths[1].write_bytes(paths[0].read_bytes())
        todo=[(f,[],f.stem,'HQ') for f in paths]
        stop=threading.Event()
        def cancel(msg):
            if 'Convertendo' in msg:stop.set()
        out=self.root/'out'
        self.assertEqual(fila.process(todo,'Normal',out,None,None,stop,cancel),([],[],True))
        self.assertFalse(any(out.glob('*.pdf')))
        stop.clear()
        ok,bad,_=fila.process(todo,'Leve',out,None,None,stop,lambda _:None)
        self.assertEqual(ok,[0])
        self.assertEqual(len(bad),1)
        self.assertTrue((out/'A.pdf').exists())
        self.assertFalse((out/'B.pdf').exists())

    def test_transfer_interruption(self):
        stop=threading.Event()
        src=example(self.root/'One.cbz')
        sent=[]
        async def fake(uid,file,progress,destination):
            sent.append(file)
            self.assertTrue(file.exists())
            stop.set()
            progress(30)
        with patch.object(fila.ipad,'upload',fake):
            result=fila.process([(src,[],'A','HQ')],'Normal',None,'iBooks','sample',stop,lambda _:None)
        self.assertEqual(result,([],[],True))
        self.assertTrue(src.exists())
        self.assertFalse(sent[0].exists())

    def test_group_browser(self):
        qt=app.QApplication.instance() or app.application()
        with patch.object(app,'LOCAL',self.root),patch.object(app.Window,'sync',lambda _:None):
            w=app.Window()
            w.items=[dict(name=f'{n}.pdf',title=f'Vega - {n}',area=app.BOOKS,bytes=2048) for n in (1,3)]
            w.change(2)
            cards=w.scroll.widget().findChildren(app.Cover)
            self.assertEqual(len(cards),1)
            cards[0].click()
            self.assertIn('02',w.gaps.text())
            self.assertEqual(len(w.scroll.widget().findChildren(app.Cover)),2)
            w.leave_group()
            w.search.setText('Vega - 3')
            self.assertEqual(len(w.for_edit),1)
            w.close()
            qt.processEvents()

    def test_offline_queue(self):
        qt=app.QApplication.instance() or app.application()
        with patch.object(app,'LOCAL',self.root),patch.object(app.Window,'sync',lambda _:None):
            w=app.Window()
            w.persist_enabled=True
            w.statefile=self.root/'teste.json'
            w.enqueue([example(self.root/(n+'.cbz')) for n in ['Aurora 1','Aurora 2','Preview']])
            w.table.cellWidget(0,1).setText('Edição 1')
            w.table.cellWidget(0,2).setCurrentIndex(1)
            w.table.verticalHeader().moveSection(0,1)
            self.assertEqual(w.rows()[1]['title'],'Edição 1')
            self.assertEqual(w.rows()[1]['kind'],'Mangá')
            w.save_queue()
            before=w.rows()
            w.close()
            w=app.Window()
            w.persist_enabled=True
            w.statefile=self.root/'teste.json'
            w.restore_queue()
            self.assertEqual(w.rows(),before)
            self.assertFalse(w.jobs)
            w.pop([0,1,2])
            w.close()
            qt.processEvents()
            self.assertEqual(fila.load(w.statefile)['items'],[])
