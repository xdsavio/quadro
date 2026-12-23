import io
from pathlib import Path
import subprocess
import tempfile
import unittest

from PIL import Image
import av
import covers
import leitor
import media
import video_art


class VideoArt(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.ffmpeg = leitor.imageio_ffmpeg.get_ffmpeg_exe()
        self.movie = self.dir / 'Filme.mp4'
        self.run_ffmpeg('-f','lavfi','-i','color=black:s=320x180:r=12:d=1',
                        '-f','lavfi','-i','testsrc2=size=320x180:rate=12:duration=4',
                        '-filter_complex','[0][1]concat=n=2:v=1:a=0[out]',
                        '-map','[out]','-c:v','libx264','-g','12',self.movie)

    def run_ffmpeg(self,*args):
        subprocess.run([self.ffmpeg,'-nostdin','-loglevel','error',*args],
                       check=True, capture_output=True)

    def test_embedded_poster_and_subtitles(self):
        picture = self.dir / 'poster.jpg'
        Image.new('RGB',(250,400),'#fa4d22').save(picture)
        source = self.dir / 'Episódio.mp4'
        self.run_ffmpeg('-i',self.movie,'-i',picture,'-map','0:v:0','-map','1:v:0',
                        '-c','copy','-disposition:v:1','attached_pic',source)
        sub = self.dir / 'Episódio.srt'
        sub.write_text('1\n00:00:00,000 --> 00:00:00,950\nLegenda\n',encoding='utf8')
        result = media.prepare(source,[sub],'Legendado','Vídeo',False,self.dir,lambda n:None)
        for f in (source,result):
            data = video_art.local(f,embedded_only=True)
            self.assertTrue(data)
            with Image.open(io.BytesIO(data)) as im:
                self.assertEqual(im.size,(250,400))
                self.assertGreater(im.getpixel((30,30))[0],235)
        with av.open(str(result)) as c:
            self.assertEqual(len(c.streams.video),2)
            self.assertEqual(c.streams.video[0].codec_context.name,'h264')
            self.assertGreater(max(next(c.decode(video=0)).to_image().convert('L').get_flattened_data()),140)

    def test_avoids_blank_intro(self):
        self.assertIsNone(video_art.local(self.movie,embedded_only=True))
        raw = self.movie.read_bytes()
        with covers.RemoteFile(len(raw),lambda offset,n:raw[offset:offset+n],lambda:False) as f:
            art = video_art.thumbnail(f)
        self.assertEqual(art,media.preview(self.movie))
        with Image.open(io.BytesIO(art)) as im:
            self.assertGreater(im.convert('L').entropy(),2)

    def test_broken_file(self):
        self.movie.write_bytes(b'broken')
        self.assertFalse(media.preview(self.movie))
