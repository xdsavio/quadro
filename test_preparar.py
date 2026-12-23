import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import preparar


class Installer(unittest.TestCase):
    def test_sources(self):
        items = json.loads(Path("windows.lock").read_bytes())
        self.assertEqual(len({row[0] for row in items}), len(items))
        for name, url, digest, size in items:
            self.assertTrue(name)
            self.assertTrue(url.startswith("https://files.pythonhosted.org/packages/"))
            self.assertTrue(url.endswith(".whl"))
            self.assertRegex(digest, r"^[a-f0-9]{64}$")
            self.assertGreater(size, 0)

    def test_package(self):
        url = "https://files.pythonhosted.org/packages/example.whl"
        content = b"example"
        digest = hashlib.sha256(content).hexdigest()
        item = ("example", url, digest, len(content))
        for server, data, valid in [(url, content, True), (url, b"changed", False),
                                    (url, content + b"x", False), ("https://example.org/", content, False)]:
            with self.subTest(server=server, data=data), tempfile.TemporaryDirectory() as temp:
                response = io.BytesIO(data)
                response.url = server
                with patch.object(preparar, "urlopen", return_value=response):
                    if valid:
                        self.assertEqual(preparar.baixar(Path(temp), item).read_bytes(), content)
                    else:
                        with self.assertRaises(ValueError):
                            preparar.baixar(Path(temp), item)
