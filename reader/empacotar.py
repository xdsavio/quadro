"""Monta um pacote de desenvolvimento ARMv7, sem instalação nem assinatura."""
from pathlib import Path
import plistlib
import struct
import sys
import zipfile
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

SOURCE=Path(__file__).resolve().parent
INFO={
    'CFBundleIdentifier':'app.quadro.reader',
    'CFBundleDisplayName':'Quadro Reader',
    'CFBundleExecutable':'QuadroReader',
    'CFBundleName':'Quadro Reader',
    'CFBundlePackageType':'APPL',
    'CFBundleInfoDictionaryVersion':'6.0',
    'CFBundleShortVersionString':'0.8.0',
    'CFBundleVersion':'80',
    'CFBundleDevelopmentRegion':'pt_BR',
    'CFBundleSupportedPlatforms':['iPhoneOS'],
    'CFBundleIconFiles':['Icon-76.png','Icon-76@2x.png'],
    'UIDeviceFamily':[2],
    'MinimumOSVersion':'8.4',
    'LSRequiresIPhoneOS':True,
    'UIRequiredDeviceCapabilities':['armv7'],
    'UIStatusBarHidden':True,
    'UISupportedInterfaceOrientations':['UIInterfaceOrientationPortrait'],
    'UISupportedInterfaceOrientations~ipad':['UIInterfaceOrientationPortrait']
}


def verify(raw):
    header=struct.unpack_from('<7I',raw)
    if header[:4]!=(0xfeedface,12,9,2) or not header[6]&0x200000:
        raise ValueError('Esperado executável Mach-O para ARMv7 com PIE')
    position=28
    deps=set()
    commands=set()
    segments=[]
    symbols=None
    for _ in range(header[4]):
        cmd,size=struct.unpack_from('<II',raw,position)
        if size<8 or position+size>len(raw):raise ValueError('Comando inválido')
        commands.add(cmd)
        if cmd==1:
            addr,_,offset,length=struct.unpack_from('<4I',raw,position+24)
            segments.append((addr,offset,length))
        elif cmd==2:
            symbols=struct.unpack_from('<4I',raw,position+8)
        if cmd==12:
            start=position+struct.unpack_from('<I',raw,position+8)[0]
            lib=raw[start:position+size].split(b'\0')[0].decode()
            if not lib.startswith(('/System/Library/Frameworks/','/usr/lib/')):
                raise ValueError('Referência externa inesperada')
            deps.add(lib)
        if cmd==0x25 and struct.unpack_from('<I',raw,position+8)[0]!=0x80400:
            raise ValueError('Versão mínima divergente')
        position+=size
    if position!=28+header[5] or not {0x25,0x80000028,0xe}<=commands:
        raise ValueError(f'Cabeçalho incompleto {commands}')
    if not any(lib.endswith('/UIKit') for lib in deps):raise ValueError('UIKit ausente')
    # Atribuir window sobre o ponteiro isa derruba o app no primeiro acesso.
    if not symbols:raise ValueError('Faltam os símbolos de desenvolvimento')
    offset,count,strings,size=symbols
    fields={b'_OBJC_IVAR_$_QuadroDelegate._window',b'_OBJC_IVAR_$_Reader._pdf'}
    for i in range(count):
        name,_,_,_,value=struct.unpack_from('<IBBHI',raw,offset+i*12)
        label=raw[strings+name:strings+size].split(b'\0',1)[0]
        if label not in fields:continue
        for addr,pos,length in segments:
            if 0<=value-addr<=length-4:
                field=struct.unpack_from('<I',raw,pos+value-addr)[0]
                if field<4 or field%4:raise ValueError('Campo Objective-C sobreposto ao cabeçalho')
                fields.remove(label)
                break
    if fields:raise ValueError('Campos de inicialização ausentes')
    return sorted(deps)


def build(binary,folder):
    raw=binary.read_bytes()
    print(*verify(raw),sep='\n')
    app=folder/'QuadroReader.app'
    app.mkdir(parents=True,exist_ok=False)
    (app/'QuadroReader').write_bytes(raw)
    (app/'Info.plist').write_bytes(plistlib.dumps(INFO))
    icon=QImage(str(SOURCE.parent/'Quadro.png'))
    for width,name in zip((76,152),INFO['CFBundleIconFiles']):
        if not icon.scaled(width,width,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(str(app/name)):
            raise ValueError('Ícone ausente')
    archive=folder/'QuadroReader-0.8.0-armv7-sem-assinatura.zip'
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for file in sorted(app.iterdir()):
            it=zipfile.ZipInfo(app.name+'/'+file.name)
            it.create_system=3
            it.external_attr=(0o100755 if file.name=='QuadroReader' else 0o100644)<<16
            z.writestr(it,file.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        verify(z.read(app.name+'/QuadroReader'))
        assert plistlib.loads(z.read(app.name+'/Info.plist'))==INFO


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
