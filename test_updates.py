import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.request
import zipfile

import updates


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.asset={'name':'Quadro-0.10.0-Windows-x64.zip','id':2,'state':'uploaded',
                    'size':42,'digest':'sha256:'+'d'*64}
        self.data={'tag_name':'v0.10.0','assets':[self.asset]}

    def test_semver(self):
        self.assertTrue(updates.newer(updates.parse(self.data)))
        with patch.object(updates,'VERSION','0.10.0'):
            self.assertFalse(updates.newer(updates.parse(self.data)))
        with patch.object(updates,'VERSION','1.0.0'):
            self.assertFalse(updates.newer(updates.parse(self.data)))

    def test_untrusted(self):
        for change in [{'draft':True},{'prerelease':True},{'tag_name':'v1.0-rc1'},{'assets':[]}]:
            with self.assertRaises(updates.UpdateError):updates.parse(self.data|change)
        self.asset['digest']=None
        with self.assertRaises(updates.UpdateError):updates.parse(self.data)

    def test_redirect(self):
        h=updates.GithubRedirect()
        req=urllib.request.Request(updates.API)

        r=h.redirect_request(req,None,302,'',{},'https://release-assets.githubusercontent.com/test')
        self.assertNotIn('Authorization',dict(r.header_items()))
        for addr in ['http://release-assets.githubusercontent.com/x','https://example.org/x']:
            with self.assertRaises(updates.UpdateError):h.redirect_request(req,None,302,'',{},addr)

    def test_public(self):
        with patch('urllib.request.build_opener') as opener, patch('subprocess.run') as process:
            updates.github('/latest')
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,updates.API+'/latest')
            self.assertNotIn('Authorization',dict(request.header_items()))
            process.assert_not_called()
        self.asset['id']='invalid'
        with self.assertRaises(updates.UpdateError):updates.parse(self.data)

    def test_invalid_zip(self):
        for name in ['Quadro/_internal/../../bad','../bad','Quadro/_internal/xx:ads',
                     'Quadro/_internal/a\\b','Quadro/_internal/NUL','Quadro/unexpected']:
            path=self.root/'a.zip'
            with zipfile.ZipFile(path,'w') as z:z.writestr(name,b'')
            with self.assertRaises(updates.UpdateError):updates.extract(path,self.root)
        self.assertFalse((self.root/'bad').exists())

    def test_corrupt(self):
        with patch.object(updates,'github',return_value=io.BytesIO(b'0'*42)):
            with self.assertRaises(updates.UpdateError):
                updates.stage_update(updates.parse(self.data),self.root,lambda _:None)
        self.assertFalse(list(self.root.iterdir()))

    def test_ok(self):
        (self.root/'_internal').mkdir()
        (self.root/'_internal/EstanteUpdate.exe').write_bytes(b'helper')
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:
            for f in ['Quadro.exe','_internal/EstanteUpdate.exe','Como usar.txt']:
                z.writestr('Quadro/'+f,b'test')
        content=data.getvalue()
        self.asset.update(size=len(content),digest='sha256:'+hashlib.sha256(content).hexdigest())
        with patch.object(updates,'github',return_value=io.BytesIO(content)):
            path=updates.stage_update(updates.parse(self.data),self.root,lambda _:None)
        self.assertEqual((path/'Quadro/Quadro.exe').read_bytes(),b'test')
        self.assertEqual((path/'EstanteUpdate.exe').read_bytes(),b'helper')
        self.assertFalse((path/'download.zip').exists())
        with patch('sys.executable','Estante.exe'), patch.object(updates,'github',return_value=io.BytesIO(content)):
            legacy=updates.stage_update(updates.parse(self.data),self.root,lambda _:None)
        self.assertEqual((legacy/'Estante/Estante.exe').read_bytes(),b'test')
