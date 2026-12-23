from leitor import *
from http.server import BaseHTTPRequestHandler,HTTPServer
import socket, secrets, shutil
import hashlib
from urllib.parse import urlsplit

def book_key(doc,path):
    # Nomes e tamanhos podem mudar quando o mesmo arquivo é convertido de novo.
    # A identificação usa a ordem e amostras do conteúdo exibido, sem gravar imagens.
    if not len(doc):
        raise ValueError('PDF sem páginas')
    name=(doc.metadata or {}).get('title') or path.stem
    name=re.sub(r' \(\d+\)$','',name).strip().casefold()
    digest=hashlib.sha256((name+'\n'+str(len(doc))).encode())
    for n in sorted({0,1 if len(doc)>1 else 0,len(doc)//2,len(doc)-1}):
        page=doc[n]
        scale=96/max(page.rect.width,page.rect.height)
        digest.update(page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csGRAY).samples)
    return 'leitura-'+digest.hexdigest()[:24]

def serve(f,ip='localhost',client='localhost',port=8098,books=None,ready=None):
    if client=='localhost':client=socket.gethostbyname(client)
    token='/'+secrets.token_hex(16)+'/'
    import html as escape
    books=books or [f]
    template=Path(__file__).with_name('pagina.html').read_text(encoding='utf8')
    menu='<select aria-label="Escolher volume" onchange="location.href=this.value">'
    for i,book in enumerate(books):
        menu+='<option value="'+token+str(i)+'/">'+escape.escape(book.stem)+'</option>'
    menu+='</select>'
    def render(f,index):
        with pdf.open(f) as d:
            count=len(d)
            rtl=(d.metadata or {}).get('keywords')=='ipad-rtl'
            key=book_key(d,f)
        legacy=hashlib.sha256((f.name+str(f.stat().st_size)).encode()).hexdigest()[:14]
        picker=menu.replace('value="'+token+str(index)+'/"','selected value="'+token+str(index)+'/"') if len(books)>1 else ''
        return template.replace('TOTAL_PAGES',str(count)).replace('BOOK_KEY',key).replace('OLD_KEY',legacy).replace('RTL_DEFAULT',str(rtl).lower()).replace('<!--MENU-->',picker).encode()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)
        def log_message(self,*a): pass
        def do_GET(self):
            path=urlsplit(self.path).path
            if self.client_address[0]!=client or not path.startswith(token):return self.send_error(404)
            name=path[len(token):]
            if not name:
                self.send_response(302)
                self.send_header('Location',token+'0/')
                self.end_headers()
                return
            index,sep,name=name.partition('/')
            if not sep or not re.fullmatch('[0-9]{1,5}',index) or int(index)>=len(books):return self.send_error(404)
            f=books[int(index)]
            if not name: data,mime=render(f,int(index)),'text/html; charset=utf-8'
            elif name=='livro.pdf':
                self.send_response(200)
                self.send_header('Content-Type','application/pdf')
                self.send_header('Content-Length',str(f.stat().st_size))
                self.end_headers()
                with f.open('rb') as src:shutil.copyfileobj(src,self.wfile)
                return
            elif re.fullmatch('[0-9]{1,6}',name):
                with pdf.open(f) as d:
                    if not 1<=int(name)<=len(d):return self.send_error(404)
                    p=d[int(name)-1]
                    scale=min(2,1536/max(p.rect.width,p.rect.height))
                    data=p.get_pixmap(matrix=pdf.Matrix(scale,scale)).tobytes('jpeg',jpg_quality=91)
                    mime='image/jpeg'
            else:return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    with HTTPServer((ip,port),Handler) as server:
        if ready:ready(server,'http://'+ip+':'+str(server.server_port)+token)
        print('Abra no Safari do iPad: http://'+ip+':'+str(server.server_port)+token,flush=True)
        print('Feche esta janela para encerrar o acesso.')
        server.serve_forever()
if __name__=='__main__':
    from tkinter import Tk,filedialog
    root=Tk()
    root.withdraw()
    f=filedialog.askopenfilename(title='Selecione um PDF para o iPad',filetypes=[('Livro','*.pdf')])
    if f:serve(Path(f))
