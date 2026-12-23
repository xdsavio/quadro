import io, tempfile, unittest, zipfile, subprocess
from pathlib import Path
from PIL import Image
import media,leitor,legendas,ipad

class Tests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(media.clean('[grupo]Rotas_Lunares_01[2015] - Retrato'),'Rotas Lunares - 01')
        self.assertEqual(media.clean('[Grupo] Aurora - 01 (1080p) [A7F892]'),'Aurora - 01')
        for n in ['../file','a:b','a\\b','con','..','a/','']:
            with self.assertRaises(ValueError):media.valid(n)
        with self.assertRaises(ValueError):ipad.safe('../a')
    def test_books(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            s=io.BytesIO()
            im=Image.new('RGB',(640,400),'red')
            im.paste('blue',(320,0,640,400))
            im.save(s,'PNG')
            with zipfile.ZipFile(p/'book.cbz','w') as z:
                z.writestr('001.png',s.getvalue())
                z.writestr('ComicInfo.xml',b'<ComicInfo><Manga>YesAndRightToLeft</Manga></ComicInfo>')
            for kind,expected in [('HQ',0),('Mangá',2)]:
                dest=media.prepare(p/'book.cbz',[],kind,kind,False,p,lambda n:None)
                with leitor.pdf.open(dest) as doc:
                    self.assertEqual(len(doc),2)
                    self.assertGreater(doc[0].get_pixmap().pixel(360,500)[expected],200)
                renamed=media.prepare(dest,[],kind+' 2',kind,False,p,lambda n:None)
                with leitor.pdf.open(renamed) as doc:
                    self.assertEqual(doc.metadata['title'],kind+' 2')
                with self.assertRaises(FileExistsError):media.prepare(dest,[],kind,kind,False,p,lambda n:None)
    def test_video(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder);exe=leitor.imageio_ffmpeg.get_ffmpeg_exe()
            source=p/'original.mkv'
            subprocess.run([exe,'-v','error','-f','lavfi','-i','color=c=black:s=640x360:d=1','-c:v','libx264',str(source)],check=True)
            sub=p/'original.srt'
            sub.write_text('1\n00:00:00,000 --> 00:00:00,950\nOlá, mundo!\n',encoding='utf8')
            result=media.prepare(source,[sub],'Episódio 01','Vídeo',False,p,lambda n:None)
            raw=subprocess.check_output([exe,'-v','error','-i',str(result),'-frames:v','1','-pix_fmt','gray','-f','rawvideo','-'])
            self.assertGreater(max(raw),150)

if __name__=='__main__':unittest.main()
