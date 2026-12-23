"""Instala os pacotes do PyPI em uma pasta isolada, sem alterar o Python do PC."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen


def baixar(pasta, item):
    nome, url, hash_esperado, tamanho = item
    endereco = urlsplit(url)
    arquivo = Path(endereco.path).name
    if (endereco.scheme != "https" or endereco.netloc != "files.pythonhosted.org"
            or not arquivo.endswith(".whl") or "\\" in arquivo):
        raise ValueError(nome)
    destino = pasta / arquivo
    resumo = sha256()
    with urlopen(url, timeout=90) as resposta, destino.open("xb") as saida:
        if resposta.url != url:
            raise ValueError(nome)
        while bloco := resposta.read(512 * 1024):
            if saida.tell() + len(bloco) > tamanho:
                raise ValueError(nome)
            resumo.update(bloco)
            saida.write(bloco)
    if destino.stat().st_size != tamanho or resumo.hexdigest() != hash_esperado:
        raise ValueError(nome)
    return destino


def instalar():
    lista = json.loads(Path(__file__).with_name("windows.lock").read_bytes())
    total = sum(item[3] for item in lista)
    prontos = 0
    destino = Path(sys.executable).parent / "Lib" / "site-packages"
    with tempfile.TemporaryDirectory() as temp:
        with ThreadPoolExecutor(6) as pool:
            fila = {pool.submit(baixar, Path(temp), i): i for i in lista}
            for tarefa in as_completed(fila):
                arquivo = tarefa.result()
                if fila[tarefa][0] == "pip":
                    pip = arquivo
                prontos += fila[tarefa][3]
                print(prontos * 85 // total, flush=True)
        # O pip só recebe os arquivos verificados, sem consultar índices ou instalar extras.
        sys.path.insert(0, str(pip))
        from pip._internal.cli.main import main
        args = ["--isolated", "--disable-pip-version-check", "--no-cache-dir",
                "install", "-q", "--no-compile", "--no-index", "--no-deps",
                "--only-binary=:all:", "--target", str(destino)]
        if main(args + [str(p) for p in sorted(Path(temp).glob("*.whl")) if p != pip]):
            raise RuntimeError("Instalação interrompida")
        print(98, flush=True)


if __name__ == "__main__":
    instalar()
