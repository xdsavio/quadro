"""Compilação experimental em Windows. Ferramentas externas explicadas em README.md."""
from pathlib import Path
import struct, subprocess, os
def symbols(p):
 raw=Path(p).read_bytes()
 magic,cpu,sub,kind,n=struct.unpack_from('<5I',raw)
 assert (magic,cpu,sub)==(0xfeedface,12,9)
 off=28
 for j in range(n):
  cmd,size=struct.unpack_from('<2I',raw,off)
  if cmd==2:
   pos,num,stroff,strlen=struct.unpack_from('<4I',raw,off+8)
   for idx in range(num):
    name,typ,sect,flags,value=struct.unpack_from('<IBBHI',raw,pos+idx*12)
    if typ==1:yield raw[stroff+name:].split(b'\0')[0].decode()
  off+=size
import re
from collections import defaultdict
import sys
from empacotar import build
# Trabalhar em pasta nova para não sobrepor arquivos locais.
zig,ld,folder=[Path(x).resolve() for x in sys.argv[1:]]
source=Path(__file__).resolve().parent
folder.mkdir(parents=True,exist_ok=False)
out=folder/'objetos'
out.mkdir()
os.chdir(out)
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(out/'cache'),ZIG_LOCAL_CACHE_DIR=str(out/'cachelocal'))
subprocess.run([zig,'-cc1','-triple','thumbv7-apple-ios8.4.0','-x','objective-c','-emit-obj',
                '-fobjc-runtime=ios-8.4','-fobjc-arc','-mrelocation-model','pic','-Os',
                '-D','QUADRO_PORTABLE','-o','Reader.o',str(source/'Reader.m')],check=True,env=env)
# Declarações para o linker. Só as referências aos frameworks do sistema vão para o pacote.

imports=defaultdict(list)
for name in sorted(symbols('Reader.o')):
 assert re.fullmatch('[a-zA-Z_0-9$]+',name),name
 if name.startswith('_UI') or '$_UI' in name:lib='UIKit'
 elif name.startswith('_CG'):lib='CoreGraphics'
 elif name.startswith('___CF'):lib='CoreFoundation'
 elif name.startswith(('_objc_','__objc_')) or '$_NSObject' in name:lib='libobjc.A'
 elif name.startswith('_NS') or '$_NS' in name:lib='Foundation'
 else:raise ValueError(name)
 imports[lib].append(name)
imports['libSystem.B'].append('dyld_stub_binder')
args=['-arch','armv7','-ios_version_min','8.4','-sdk_version','8.4','-Z']
cmd=[ld]+args
files=[]
for lib,names in imports.items():
 path='/usr/lib/'+lib+'.dylib' if lib.startswith('lib') else '/System/Library/Frameworks/'+lib+'.framework/'+lib
 text='.text\n.p2align 2\n'+''.join('.globl '+name+'\n'+name+':\n.long 0\n' for name in names)
 Path(lib+'.s').write_text(text)
 subprocess.run([zig,'-cc1as','-triple','armv7-apple-ios8.4.0','-filetype','obj','-o',lib+'.o',lib+'.s'],check=True,env=env)
 subprocess.run(cmd+['-dylib','-install_name',path,'-o',lib+'.dylib',lib+'.o'],check=True)
 files.append(lib+'.dylib')
subprocess.run(cmd+['-pie','-dead_strip','-no_uuid','-o','QuadroReader','Reader.o']+files,check=True)
print('ARMv7',Path('QuadroReader').stat().st_size,len(list(symbols('QuadroReader'))))

build(Path('QuadroReader'),folder)
