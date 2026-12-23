"""Testes da janela com dados locais e sem conexão USB."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import app


class Interface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt=app.QApplication.instance() or app.application()

    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder=Path(folder.name)
        self.enterContext(patch.object(app,'LOCAL',self.folder))
        self.enterContext(patch.object(app.Window,'sync',lambda w:None))
        self.w=app.Window()
        self.w.setAttribute(app.Qt.WA_DontShowOnScreen)
        self.w.show()
        self.qt.processEvents()
        self.addCleanup(self.w.close)

    def test_vistas(self):
        w=self.w
        self.assertEqual(w.windowTitle(),'Quadro')
        self.assertFalse(w.windowIcon().isNull())
        w.info={'direct':True}
        w.items=[dict(name='A.pdf',area=app.BOOKS,bytes=10,title='Norte'),
                 dict(name='B.pdf',area=app.BOOKS,bytes=12,title='Sul')]
        w.change(2)
        w.search.setText('norte')
        self.assertEqual(w.count.text(),'1 item')
        w.view.click()
        self.qt.processEvents()
        self.assertEqual(w.search.text(),'norte')
        cards=w.scroll.widget().findChildren(app.Compact)
        self.assertEqual(len(cards),1)
        self.assertEqual(cards[0].item['raw_title'],'Norte')
        w.view.click()
        self.assertEqual(len(w.scroll.widget().findChildren(app.Cover)),1)

    def test_fila(self):
        w=self.w
        files=[self.folder/'Filme.mp4', self.folder/'Outro.mp4']
        for f in files:f.touch()
        w.enqueue(files)
        w.batch.setText('Série')
        w.start.setValue(7)
        w.number()
        self.assertEqual(w.table.cellWidget(1,1).text(),'Série - 08')
        self.assertTrue(w.light.isHidden())
        self.assertTrue(w.send.isEnabled())
        w.pop([0,1])
        self.assertFalse(w.send.isEnabled())
        self.assertTrue(w.empty_queue.isVisible())

    def test_titulo_editado(self):
        item=dict(name='01.pdf',title='Um dia - Retrato',area=app.BOOKS)
        self.assertEqual(app.title_for(item),item['title'])
