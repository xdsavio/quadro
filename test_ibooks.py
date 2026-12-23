"""Testes sem iPad. Simulam troca de catálogo e falhas de escrita."""
import plistlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import ibooks

class FakeAFC:
    def __init__(self):
        self.files={ibooks.LOCK:b'',ibooks.CATALOG:plistlib.dumps({'Books':[{'Name':'Arquivo','Path':'Arquivo.pdf','Persistent ID':'original'}]})}
        self.fail=False
        self.locked=False
    async def __aenter__(self):return self
    async def __aexit__(self,*args):pass
    async def stat(self,path):
        if path==ibooks.ROOT.rstrip('/'):return {'st_ifmt':'S_IFDIR'}
        return {'st_ifmt':'S_IFREG','st_size':len(self.files[path])}
    async def exists(self,path):return path in self.files
    async def fopen(self,path,mode):
        if mode=='w':self.files[path]=b''
        return path
    async def fclose(self,h):pass
    async def fwrite(self,h,data):self.files[h]+=data
    async def get_file_contents(self,path):return self.files[path]
    async def set_file_contents(self,path,raw):self.files[path]=raw
    async def lock(self,h,op):self.locked=op==ibooks.AFC_LOCK_EX
    async def rm_single(self,path):del self.files[path]
    async def rename(self,src,dest):
        if not self.locked:raise AssertionError('escrita sem bloqueio')
        if self.fail and dest==ibooks.CATALOG:raise IOError('sem espaço')
        self.files[dest]=self.files.pop(src)

class Books(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.a=FakeAFC()
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.f=Path(tmp.name)/'Livro.pdf';self.f.write_bytes(b'%PDF-exemplo')
        self.d=SimpleNamespace(product_type='iPad2,1',product_version='8.4.1')
        self.original=self.a.files[ibooks.CATALOG]
    async def send(self):
        with patch.object(ibooks,'AfcService',return_value=self.a):
            await ibooks.upload(self.d,self.f,lambda n:None)
    async def test_rename(self):
        await self.send()
        old=plistlib.loads(self.a.files[ibooks.CATALOG])
        book=old['Books'][-1]
        book['Persistent ID']='ABC'
        self.a.files[ibooks.CATALOG]=plistlib.dumps(old)
        item=dict(name=self.f.name,title='Livro',digest=book['Package Hash'])
        with patch.object(ibooks,'AfcService',return_value=self.a), patch.object(ibooks,'set_library_title') as bridge:
            with self.assertRaises(ValueError):await ibooks.rename_title(self.d,item,'Arquivo')
            await ibooks.rename_title(self.d,item,'Volume 1')
            with self.assertRaises(ValueError):await ibooks.rename_title(self.d,item,'Outro')
        bridge.assert_awaited_once_with(self.a,book['Package Hash'],'Livro','Volume 1')
        book['Name']='Volume 1'
        self.assertEqual(plistlib.loads(self.a.files[ibooks.CATALOG]),old)
        self.assertEqual(self.a.files[ibooks.ROOT+'Livro.pdf'],self.f.read_bytes())

    async def test_revert_rename(self):
        await self.send()
        old=self.a.files[ibooks.CATALOG]
        digest=plistlib.loads(old)['Books'][-1]['Package Hash']
        item=dict(name=self.f.name,title='Livro',digest=digest)
        with patch.object(ibooks,'AfcService',return_value=self.a):
            with self.assertRaisesRegex(ValueError,'componente'):
                await ibooks.rename_title(self.d,item,'Teste')
            self.a.fail=True
            with patch.object(ibooks,'set_library_title') as bridge:
                with self.assertRaises(IOError):await ibooks.rename_title(self.d,item,'Mudança')
                self.assertEqual([c.args[2:] for c in bridge.await_args_list],
                                 [('Livro','Mudança'),('Mudança','Livro')])
        self.assertEqual(old,self.a.files[ibooks.CATALOG])

    async def test_message(self):
        self.a.files['/Estante/version']=b'1\n'
        async def exists(path):return path in self.a.files
        self.a.exists=exists
        async def request(tmp,path):
            data=self.a.files.pop(tmp).decode().strip().split(':')
            self.assertEqual(path,'/Estante/Inbox/'+data[0])
            self.assertEqual(data[1],'0'*32)
            self.assertEqual(bytes.fromhex(data[3]).decode(),"D'Água nº 1")
            self.a.files['/Estante/reply.'+data[0]]=result
        self.a.rename=request
        result=b'busy'
        with self.assertRaisesRegex(ValueError,'Feche o iBooks'):
            await ibooks.set_library_title(self.a,'0'*32,'Livro',"D'Água nº 1")
        for result,warning in [(b'pending','ainda não registrou'),(b'conflict','Sincronizar')]:
            with self.assertRaisesRegex(ValueError,warning):
                await ibooks.set_library_title(self.a,'0'*32,'Livro',"D'Água nº 1")
        result=b'ok'
        await ibooks.set_library_title(self.a,'0'*32,'Livro',"D'Água nº 1")
        self.assertEqual([f for f in self.a.files if f.startswith('/Estante/')],['/Estante/version'])
        with self.assertRaises(ValueError):
            await ibooks.set_library_title(self.a,"not-an-id",'Livro','Novo')

    async def test_catalogo(self):
        await self.send()
        self.assertFalse(self.a.locked)
        self.assertEqual(self.a.files[ibooks.BACKUP],self.original)
        items=plistlib.loads(self.a.files[ibooks.CATALOG])['Books']
        self.assertEqual(len(items),2)
        self.assertEqual(items[0],plistlib.loads(self.original)['Books'][0])
        self.assertEqual(items[1]['Name'],'Livro')
        saved=dict(self.a.files)
        with self.assertRaises(FileExistsError):await self.send()
        self.f=self.f.rename(self.f.with_name('Outro título.pdf'))
        with self.assertRaises(FileExistsError):await self.send()
        self.assertEqual(self.a.files,saved)
    async def test_falha_de_gravacao(self):
        self.a.fail=True
        with self.assertRaises(IOError):await self.send()
        self.assertEqual(self.a.files[ibooks.CATALOG],self.original)
        self.assertNotIn(ibooks.ROOT+self.f.name,self.a.files)
        self.assertFalse(self.a.locked)
    async def test_ios_desconhecido(self):
        self.d.product_version='11.0'
        with self.assertRaises(ValueError):await self.send()
        self.assertEqual(self.a.files[ibooks.CATALOG],self.original)
    async def test_modificacao_externa(self):
        self.a.files[ibooks.CATALOG]=b'dados novos'
        with self.assertRaises(IOError):await ibooks.replace(self.a,ibooks.CATALOG,b'teste',self.original)
        self.assertEqual(self.a.files[ibooks.CATALOG],b'dados novos')
    async def test_catalogo_invalido(self):
        self.a.files[ibooks.CATALOG]=plistlib.dumps({'Books':'invalido'})
        saved=dict(self.a.files)
        with self.assertRaises(ValueError):await self.send()
        self.assertEqual(saved,self.a.files)

if __name__=='__main__':unittest.main()
