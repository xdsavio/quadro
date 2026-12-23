"""Instalação opcional do Reader no iPad 2 já preparado para apps locais."""
import asyncio
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import plistlib
import socket
import subprocess
import tarfile
import tempfile
import zipfile

from pymobiledevice3.services.installation_proxy import InstallationProxyService
from pymobiledevice3.tcp_forwarder import UsbmuxTcpForwarder
import ipad
import updates

VERSION = '0.9.1'
BUILD = 93
BUNDLE = 'app.quadro.reader'
ARCHIVE = f'QuadroReader-{VERSION}-armv7-sem-assinatura.zip'
DIGEST = '52f231fff3960a5c072cb9ecc2db0bb3e574e8efa9ee5148b64bb2beeef510cb'
NAMES = ('Info.plist', 'QuadroReader', 'Icon-76.png', 'Icon-76@2x.png')


def action(info):
    if info is None:
        return 'Instalar'
    if info.get('CFBundleIdentifier') != BUNDLE or info.get('ApplicationType') != 'System':
        raise ValueError('Já existe outra instalação do Reader neste iPad.')
    version = info.get('CFBundleShortVersionString', '')
    build = str(info.get('CFBundleVersion', ''))
    if not build.isdecimal() or len(version.split('.')) != 3 or not all(v.isdecimal() for v in version.split('.')):
        raise ValueError('O iPad não informou a versão do Reader.')
    if int(build) == BUILD and version == VERSION:
        return 'Atualizado'
    if int(build) >= BUILD or tuple(map(int, version.split('.'))) > tuple(map(int, VERSION.split('.'))):
        raise ValueError('Confira se há uma versão mais recente do Quadro para Windows.')
    return 'Atualizar'


async def status(uid):
    async with ipad.device(uid) as (device, serial):
        if device.product_type != 'iPad2,1' or device.product_version != '8.4.1':
            raise ValueError('Instalação disponível para iPad 2 Wi-Fi (iPad2,1) com iOS 8.4.1.')
        async with InstallationProxyService(device) as service:
            found = await service.lookup({'BundleIDs': [BUNDLE], 'ReturnAttributes': [
                'CFBundleIdentifier', 'CFBundleShortVersionString', 'CFBundleVersion', 'ApplicationType']})
        if not isinstance(found, dict):
            raise ValueError('Não foi possível consultar os aplicativos.')
        return serial, action(found.get(BUNDLE))


def fetch(report):
    with updates.github('/tags/v' + VERSION) as response:
        data = json.loads(response.read(1024 * 1024))
    assets = [a for a in data['assets'] if a['name'] == ARCHIVE and a['state'] == 'uploaded']
    if (data['tag_name'] != 'v' + VERSION or data['draft'] or data['prerelease'] or len(assets) != 1
            or assets[0].get('digest') != 'sha256:' + DIGEST or not 0 < assets[0]['size'] <= 2**20
            or type(assets[0]['id']) is not int or assets[0]['id'] <= 0):
        raise ValueError('O pacote do Reader não corresponde a esta versão do Quadro.')
    asset = assets[0]
    release = updates.Release(VERSION, '', asset['id'], asset['size'], DIGEST)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / ARCHIVE
        updates.download(release, path, report)
        return path.read_bytes()


def prepare(raw):
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('O pacote do Reader foi alterado.')
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, tarfile.open(
            fileobj=output, mode='w', format=tarfile.USTAR_FORMAT) as tar:
        if (sorted(z.namelist()) != sorted('QuadroReader.app/' + n for n in NAMES)
                or sum(i.file_size for i in z.infolist()) > 2**21):
            raise ValueError('Conteúdo inesperado no pacote do Reader.')
        hashes = []
        for name in NAMES:
            data = z.read('QuadroReader.app/' + name)
            if name == 'Info.plist':
                info = plistlib.loads(data)
                if (info.get('CFBundleIdentifier') != BUNDLE or info.get('CFBundleExecutable') != 'QuadroReader'
                        or info.get('CFBundleShortVersionString') != VERSION or info.get('CFBundleVersion') != str(BUILD)):
                    raise ValueError('Versão do Reader incompatível.')
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            entry.mode = 0o755 if name == 'QuadroReader' else 0o644
            tar.addfile(entry, io.BytesIO(data))
            hashes.append(hashlib.sha256(data).hexdigest() + '  ' + name)
    return output.getvalue(), '\n'.join(hashes)


# A versão local 0.9.0 indicava o padrão HTTP no Info.plist. O marcador
# acompanha a troca da pasta mesmo que o Reader não tenha sido aberto ainda.
VIDEO_DEFAULT = r"""if [ -d "$final" ]; then
    if [ -f "$final/VideoHTTP.default" ] ||
       { grep -q '<key>QuadroVideoMode</key>' "$final/Info.plist" &&
         grep -q '<string>LocalPreference</string>' "$final/Info.plist"; }; then
        : > "$work/new/VideoHTTP.default"
    fi
fi
"""

# Somente arquivos do aplicativo. O catálogo e o progresso ficam em outra pasta.
SCRIPT = r"""set -e
PATH=/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin
export PATH
[ "$(uname -m)" = iPad2,1 ] && [ "$(id -u)" = 0 ] || exit 31
for tool in tar uicache su ldid sha256sum grep; do command -v "$tool" >/dev/null || exit 32; done
cd /Applications
final=QuadroReader.app
[ ! -L "$final" ] || exit 33
if [ -e "$final" ]; then
    [ "__MODE__" = update ] && [ -d "$final" ] && [ -f "$final/Info.plist" ] &&
        grep -q '<string>app.quadro.reader</string>' "$final/Info.plist" || exit 33
else
    [ "__MODE__" = install ] || exit 33
fi
umask 022
work=.quadro-reader-$$
mkdir -m 700 "$work" || exit 34
clear_bundle() {
    [ -d "$1" ] && [ ! -L "$1" ] || return 0
    rm -f "$1/VideoHTTP.default" "$1/QuadroReader" "$1/Info.plist" "$1/Icon-76.png" "$1/Icon-76@2x.png"
    if [ -d "$1/_CodeSignature" ] && [ ! -L "$1/_CodeSignature" ]; then
        rm -f "$1/_CodeSignature/CodeResources"
        rmdir "$1/_CodeSignature"
    fi
    rmdir "$1"
}
cleanup() {
    set +e
    if [ -e "$work/done" ]; then
        clear_bundle "$work/old"
        rm -f "$work/done"
    else
        if [ ! -d "$work/new" ] && [ -e "$work/ready" ]; then
            mv "$final" "$work/new"
        fi
        if [ -d "$work/old" ] && [ ! -e "$final" ]; then
            mv "$work/old" "$final"
        fi
        if [ -e "$work/ready" ]; then su mobile -c '/usr/bin/uicache' </dev/null; fi
        clear_bundle "$work/new"
    fi
    rm -f "$work/ready"
    rmdir "$work"
}
trap cleanup EXIT
trap 'exit 38' HUP INT TERM
mkdir "$work/new"
(
    set -e
    cd "$work/new"
    tar -xf -
    echo '__HASHES__' | sha256sum -c - >/dev/null
    chmod 755 QuadroReader
)
""" + VIDEO_DEFAULT + r"""(
    set -e
    cd "$work/new"
    ldid -S QuadroReader || exit 35
    [ -s QuadroReader ] || exit 35
)
: >"$work/ready"
if [ -d "$final" ]; then mv "$final" "$work/old"; fi
mv "$work/new" "$final"
su mobile -c '/usr/bin/uicache' </dev/null || exit 36
: >"$work/done"
"""


def alias(uid):
    return 'quadro-' + hashlib.sha256(uid.encode()).hexdigest()


async def transfer(uid, mode, raw, report):
    payload, hashes = prepare(raw)
    script = SCRIPT.replace('__HASHES__', hashes).replace('__MODE__', {'Instalar':'install', 'Atualizar':'update'}[mode])
    ssh = Path(os.environ['SystemRoot']) / 'System32' / 'OpenSSH' / 'ssh.exe'
    if not ssh.is_file():
        raise ValueError('Instale o Cliente OpenSSH nos recursos opcionais do Windows.')
    folder = Path(os.environ['LOCALAPPDATA']) / 'Quadro' / 'SSH'
    folder.mkdir(parents=True, exist_ok=True)
    local = socket.gethostbyname('localhost')
    if not ipaddress.ip_address(local).is_loopback:
        raise ValueError('Endereço local indisponível.')
    ready = asyncio.Event()
    usb = UsbmuxTcpForwarder(uid, 22, 0, listening_event=ready, usbmux_connection_type='USB')
    listener = asyncio.create_task(usb.start(local))
    try:
        await asyncio.wait_for(ready.wait(), 6)
        args = [str(ssh), '-F', 'none', '-T', '-o', 'HostKeyAlias=' + alias(uid),
                '-o', 'UserKnownHostsFile=known_hosts', '-o', 'StrictHostKeyChecking=ask',
                '-o', 'HostKeyAlgorithms=+ssh-rsa', '-o', 'UpdateHostKeys=no',
                '-o', 'ForwardAgent=no', '-o', 'NumberOfPasswordPrompts=1',
                '-o', 'ConnectTimeout=12', '-p', str(usb.listening_port), 'root@' + local, script]
        report('Autorize a instalação na janela do OpenSSH…')
        try:
            result = await asyncio.to_thread(subprocess.run, args, input=payload, cwd=folder,
                stdout=subprocess.PIPE, timeout=240, creationflags=subprocess.CREATE_NEW_CONSOLE)
        except subprocess.TimeoutExpired:
            raise ValueError('Tempo esgotado. Confira a versão antes de tentar de novo.') from None
        if result.returncode:
            raise ValueError({
                31:'A instalação requer o usuário root no iPad 2 compatível.',
                32:'Confira se o iPad tem ldid, uicache, tar, su, grep e sha256sum.',
                33:'A instalação encontrada é diferente da esperada. Nenhum arquivo foi trocado.',
                35:'O ldid não conseguiu assinar o Reader.',
                36:'Falha no registro do aplicativo. Confira o ícone do Reader.',
                255:'Confira o OpenSSH do iPad e a autorização na janela do Windows.'
            }.get(result.returncode, 'A instalação não terminou. Confira a conexão USB e a versão do Reader.'))
    finally:
        usb.stop()
        await listener


async def install(uid, mode, report):
    raw = await asyncio.to_thread(fetch, report)
    if (uid, mode) != await asyncio.wait_for(status(uid), 20):
        raise ValueError('O iPad ou a versão mudou. Consulte o Reader novamente.')
    await transfer(uid, mode, raw, report)
    report('Conferindo a versão no iPad…')
    for _ in range(6):
        await asyncio.sleep(2)
        try:
            if await asyncio.wait_for(status(uid), 5) == (uid, 'Atualizado'):
                return VERSION
        except Exception:
            continue
    raise ValueError('O iPad ainda não confirmou o registro. Desbloqueie a tela e consulte o Reader novamente.')
