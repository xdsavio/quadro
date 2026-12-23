"""Monta o ZIP com o código do Quadro e os dois executáveis do próprio projeto."""
from pathlib import Path
import os
import subprocess
import sys
import zipfile

from updates import VERSION

FILES = """app.py reader_install.py covers.py ibooks.py ipad.py leitor.py legendas.py media.py
pagina.html paginas_ipad.py Quadro.png seta.svg update_panel.py updates.py
video_art.py wifi.py adaptativo.py previa.py progresso.py leitura_pc.py catalogo.py colecoes.py fila.py fila_ui.py windows.lock preparar.py LICENSE""".split()


def build(folder):
    folder.mkdir(parents=True, exist_ok=False)
    root = folder / "Quadro"
    internal = root / "_internal"
    internal.mkdir(parents=True)
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    for name, dest in (("Quadro", root), ("EstanteUpdate", internal)):
        subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64",
                        "/optimize+", "/debug-", "/win32icon:Quadro.ico",
                        "/reference:System.Windows.Forms.dll,System.Drawing.dll,System.IO.Compression.FileSystem.dll",
                        "/out:" + str(dest / (name + ".exe")), name + ".cs"], check=True)
    for name in FILES:
        src = Path(name)
        if src.is_symlink() or not src.is_file():
            raise ValueError(name)
        (internal / name).write_bytes(src.read_bytes())
    import re
    manual = Path("README.md").read_text("utf8").split("## Desenvolvimento")[0]
    manual = re.sub(r"(?m)^(<img |!\[|\*\*\[Baixar ).*\n", "", manual)
    manual = re.sub(r"(?m)^#+ ", "", manual).replace("**","").replace(chr(96),"")
    manual = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", manual).strip()
    manual += f"\n\nGNU AGPL v3 ou posterior. Consulte _internal/LICENSE.\nProjeto no GitHub: https://github.com/xdsavio/quadro\n"
    (root / "Como usar.txt").write_bytes(manual.encode("utf-8-sig"))
    target = folder / f"Quadro-{VERSION}-Windows-x64.zip"
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(folder))
    with zipfile.ZipFile(target) as archive:
        assert not archive.testzip()
    print(target, target.stat().st_size)


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "dist"))
