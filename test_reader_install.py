import asyncio
import hashlib
import io
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
import urllib.parse
import zipfile

import reader_install as reader


def archive(bundle=reader.BUNDLE, extra=None):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as z:
        for name in reader.NAMES:
            data = plistlib.dumps(dict(CFBundleIdentifier=bundle, CFBundleExecutable='QuadroReader',
                CFBundleVersion=str(reader.BUILD), CFBundleShortVersionString=reader.VERSION)) if name == 'Info.plist' else b'test'
            z.writestr('QuadroReader.app/' + name, data)
        if extra:
            z.writestr(extra, b'extra')
    return output.getvalue()


class ReaderTests(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(reader.action(None), 'Instalar')
        info = dict(CFBundleIdentifier=reader.BUNDLE, ApplicationType='System',
                    CFBundleShortVersionString=reader.VERSION, CFBundleVersion=str(reader.BUILD))
        self.assertEqual(reader.action(info), 'Atualizado')
        self.assertEqual(reader.action(dict(info, CFBundleVersion=str(reader.BUILD-1))), 'Atualizar')
        self.assertEqual(reader.action(dict(info, CFBundleVersion='80', CFBundleShortVersionString='0.8.0')), 'Atualizar')
        for change in (dict(CFBundleVersion='99999'), dict(ApplicationType='User'),
                       dict(CFBundleIdentifier='other'), dict(CFBundleVersion='?'),
                       dict(CFBundleShortVersionString='4.0.0', CFBundleVersion='70')):
            with self.assertRaises(ValueError):
                reader.action(dict(info, **change))

    def test_package(self):
        data = archive()
        with patch.object(reader, 'DIGEST', hashlib.sha256(data).hexdigest()):
            raw, checks = reader.prepare(data)
            with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                self.assertEqual(t.getnames(), list(reader.NAMES))
                self.assertEqual(t.getmember('QuadroReader').mode, 0o755)
                self.assertEqual(t.getmember('Info.plist').mode, 0o644)
                for entry in t:
                    self.assertTrue(entry.isfile())
                    expected = hashlib.sha256(t.extractfile(entry).read()).hexdigest()
                    self.assertIn(expected + '  ' + entry.name, checks.splitlines())
            with self.assertRaises(ValueError):
                reader.prepare(data + b'changed')

    def test_unknown_files_and_bundle(self):
        for data in (archive(extra='../outside'), archive('other')):
            with patch.object(reader, 'DIGEST', hashlib.sha256(data).hexdigest()):
                with self.assertRaises(ValueError):
                    reader.prepare(data)

    def test_remote_digest_mismatch(self):
        release = dict(tag_name='v'+reader.VERSION, draft=False, prerelease=False,
                       assets=[dict(name=reader.ARCHIVE, state='uploaded', digest='sha256:invalid')])
        with patch.object(reader.updates, 'github', return_value=io.BytesIO(json.dumps(release).encode())), \
                patch.object(reader.updates, 'download') as download:
            with self.assertRaises(ValueError):
                reader.fetch(lambda _:None)
            download.assert_not_called()

    def test_device_changed(self):
        with patch.object(reader, 'fetch', return_value=b''), \
                patch.object(reader, 'status', AsyncMock(return_value=('second', 'Instalar'))), \
                patch.object(reader, 'transfer', AsyncMock()) as send:
            with self.assertRaises(ValueError):
                asyncio.run(reader.install('first', 'Instalar', lambda _:None))
            send.assert_not_awaited()

    def test_vlc_link(self):
        source = (Path(__file__).parent / 'reader' / 'Videos.inc').read_text('utf8')
        pattern = json.loads(re.search(r'pattern=@(".*");', source)[1])
        video = 'abcdefgh_12'
        matches = re.findall(pattern, f'<a href="/watch?v={video}">A</a>'
                             '<a href="/watch?v=a&url=bad">B</a><a href="/watch?v=../bad">C</a>')
        self.assertEqual(matches, [(video,'A')])
        links = re.findall('@"(vlc-x-callback:[^"]+)"',source)
        self.assertEqual(len(links), 2)
        for template, scheme in zip(links, ('http','https')):
            parsed = urllib.parse.urlsplit(template.replace('%@','%s') % video)
            self.assertEqual((parsed.scheme,parsed.netloc,parsed.path), ('vlc-x-callback','x-callback-url','/stream'))
            self.assertEqual(urllib.parse.parse_qs(parsed.query), {
                'url':[f'{scheme}://inv.muellers-software.org/proxy/{video}/merged?q=low']})
        self.assertIn('_legacy=NO;',source)
        self.assertEqual(source.count('_legacy=!_legacy;'),1)
        self.assertIn('error.code==-1200',source)

    def test_video_default_migration(self):
        # Execute apenas a lógica de migração em diretórios descartáveis.
        git = shutil.which('git')
        shell = Path(git).parents[1]/'usr/bin/sh.exe' if git else None
        if not shell or not shell.exists():
            shell = shutil.which('sh')
        if not shell:
            self.skipTest('Requer sh ou Git para Windows')
        self.assertIn(reader.VIDEO_DEFAULT, reader.SCRIPT)
        for previous, expected in [('new', False), ('public', False), ('local', True),
                                   ('unrelated', False), ('migrated', True)]:
            with self.subTest(previous=previous), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                old = root/'old'
                new = root/'stage/new'
                new.mkdir(parents=True)
                if previous != 'new':
                    old.mkdir()
                    info = dict(CFBundleIdentifier=reader.BUNDLE)
                    if previous == 'local':
                        info['QuadroVideoMode'] = 'LocalPreference'
                    if previous == 'unrelated':
                        info['Other'] = 'LocalPreference'
                    if previous == 'migrated':
                        (old/'VideoHTTP.default').touch()
                    (old/'Info.plist').write_bytes(plistlib.dumps(info))
                command = 'PATH=/usr/bin:/bin\nset -e\nfinal=old\nwork=stage\n' + reader.VIDEO_DEFAULT
                subprocess.run([shell, '-c', command], cwd=root, check=True, timeout=10)
                self.assertEqual((new/'VideoHTTP.default').exists(), expected)

    def test_video_preference(self):
        source = (Path(__file__).parent / 'reader' / 'Videos.inc').read_text('utf8')
        self.assertIn('![prefs objectForKey:key]', source)
        self.assertIn('QuadroReader.app/VideoHTTP.default', source)
        self.assertIn('_legacy=[prefs objectForKey:key] && ![prefs boolForKey:key];', source)
        self.assertIn('[prefs setBool:!_legacy forKey:@"QuadroVideoPreferHTTPS"]', source)
        self.assertIn('HTTP ativo.', source)
