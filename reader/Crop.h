// Bitmap RGBX em ordem de leitura, com quatro bytes por pixel.
typedef struct { int x,y,w,h; } PageBox;

static int unprinted(const unsigned char *p,int step,int count,int light){
    int ink=0,limit=count>>8;
    for(int i=0;i<count;i++,p+=step){
        int blank=light?(p[0]>=231 && p[1]>=231 && p[2]>=231)
                       :(p[0]<=11 && p[1]<=11 && p[2]<=11);
        if(!blank && ++ink>limit)return 0;
    }
    return 1;
}

static PageBox pageBox(const unsigned char *data,int w,int h,int pitch){
    PageBox full={0,0,w,h};
    if(!data || w<100 || h<100 || pitch<4*w)return full;
    int x0=0,x1=w,y0=0,y1=h;
    // Remover barras do conversor antes de medir as margens do papel.
    for(int light=0;light<=1;light++){
        int a=x0,b=x1,c=y0,d=y1;
        int cap=(w*(light?102:205))>>10;
        while(x0<a+cap && unprinted(data+y0*pitch+4*x0,pitch,y1-y0,light))x0++;
        while(x1>b-cap && unprinted(data+y0*pitch+4*(x1-1),pitch,y1-y0,light))x1--;
        // Uma área preta extensa pode ser parte da arte.
        if(!light && (x0==a+cap || x1==b-cap)){
            int n=x0-a<b-x1?x0-a:b-x1;
            if(n==cap)n=0;
            x0=a+n;x1=b-n;
        }
        int edge=(h*(light?114:146))>>10;
        // Desconsiderar apenas o pixel de antialiasing na junção das barras.
        while(y0<c+edge && unprinted(data+y0*pitch+4*(x0+2),4,x1-x0-4,light))y0++;
        while(y1>d-edge && unprinted(data+(y1-1)*pitch+4*(x0+2),4,x1-x0-4,light))y1--;
        if(!light && (y0==c+edge || y1==d-edge)){
            int n=y0-c<d-y1?y0-c:d-y1;
            if(n==edge)n=0;
            y0=c+n;y1=d-n;
        }
    }
    if(x1-x0<w/2 || y1-y0<h/2)return full;
    return (PageBox){x0,y0,x1-x0,y1-y0};
}
