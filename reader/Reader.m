// Quadro Reader experimental. iPad, iOS 8.4, ARMv7.
#ifdef QUADRO_PORTABLE
#import "Interfaces.h"
#else
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import <CoreGraphics/CoreGraphics.h>
#endif
#import "Crop.h"

static NSString *const Inbox=@"/var/mobile/Media/Leitura";
static NSString *const Library=@"/var/mobile/Media/Books/Purchases";
static NSString *const Marks=@"/var/mobile/Media/Leitura/.quadro-reader.json";

static UIColor *accent(void){return [UIColor colorWithRed:1 green:.52 blue:.43 alpha:1];}
static UIColor *night(void){return [UIColor colorWithRed:.065 green:.069 blue:.094 alpha:1];}
static UIColor *paper(void){return [UIColor colorWithRed:.977 green:.973 blue:.962 alpha:1];}
static UIColor *ink(void){return [UIColor colorWithRed:.115 green:.105 blue:.10 alpha:1];}
static UIColor *muted(void){return [UIColor colorWithRed:.38 green:.36 blue:.345 alpha:1];}
static UIColor *rust(void){return [UIColor colorWithRed:.72 green:.205 blue:.10 alpha:1];}

static UILabel *caption(UIView *parent,CGRect frame,NSString *text,int size,UIColor *color){
    UILabel *v=[[UILabel alloc] initWithFrame:frame];
    v.opaque=NO;v.backgroundColor=[UIColor clearColor];
    v.text=text; v.font=[UIFont boldSystemFontOfSize:size];
    v.textColor=color; v.numberOfLines=2;
    [parent addSubview:v];
    return v;
}

static UIButton *button(UIView *parent,CGRect frame,NSString *text,id target,SEL action){
    UIButton *v=[UIButton buttonWithType:UIButtonTypeCustom];
    v.opaque=NO;v.backgroundColor=[UIColor clearColor];
    v.frame=frame;
    [v setTitle:text forState:UIControlStateNormal];
    [v setTitleColor:accent() forState:UIControlStateNormal];
    [v setTitleColor:[UIColor whiteColor] forState:UIControlStateHighlighted];
    v.titleLabel.font=[UIFont systemFontOfSize:17];
    [v addTarget:target action:action forControlEvents:UIControlEventTouchUpInside];
    [parent addSubview:v];
    return v;
}

static CGPDFDocumentRef openPDF(NSString *path){
    return CGPDFDocumentCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path]);
}

// Rasterizar em RGBX conhecido. O contexto do UIKit pode usar outro formato.
static CGContextRef paint(CGPDFPageRef page,int w,int h,CGRect rect,BOOL detail){
    CGColorSpaceRef rgb=CGColorSpaceCreateDeviceRGB();
    if(!rgb)return NULL;
    // kCGBitmapByteOrder32Big | kCGImageAlphaNoneSkipLast
    CGContextRef ctx=CGBitmapContextCreate(NULL,w,h,8,w*4,rgb,0x4005);
    CGColorSpaceRelease(rgb);
    if(!ctx)return NULL;
    CGContextSetShouldAntialias(ctx,1);
    if(detail)CGContextSetInterpolationQuality(ctx,3); // kCGInterpolationHigh
    CGContextSetRGBFillColor(ctx,1,1,1,1);
    CGContextFillRect(ctx,CGRectMake(0,0,w,h));
    CGContextConcatCTM(ctx,CGPDFPageGetDrawingTransform(page,kCGPDFCropBox,rect,0,YES));
    CGContextDrawPDFPage(ctx,page);
    return ctx;
}

static UIImage *finish(CGContextRef ctx,PageBox *crop){
    if(!ctx)return nil;
    CGImageRef full=CGBitmapContextCreateImage(ctx);
    CGImageRef part=NULL;
    if(full && crop)
        part=CGImageCreateWithImageInRect(full,CGRectMake(crop->x,crop->y,crop->w,crop->h));
    UIImage *result=full?[UIImage imageWithCGImage:part?part:full]:nil;
    if(part)CGImageRelease(part);
    if(full)CGImageRelease(full);
    CGContextRelease(ctx);
    return result;
}

static UIImage *coverImage(CGPDFDocumentRef pdf){
    CGPDFPageRef page=CGPDFDocumentGetPage(pdf,1);
    if(!page)return nil;
    CGContextRef ctx=paint(page,258,344,CGRectMake(0,0,258,344),YES);
    if(!ctx)return nil;
    PageBox b=pageBox(CGBitmapContextGetData(ctx),258,344,(int)CGBitmapContextGetBytesPerRow(ctx));
    return finish(ctx,&b);
}

// O conversor grava um XObject JPEG por página rasterizada. Sua matriz
// inclui as faixas de ajuste ao iBooks. No Reader basta a imagem original.
typedef struct { CGPDFDictionaryRef objects; CGPDFStreamRef stream; } SingleImage;
static BOOL prefix(const char *text,const char *expected){
    if(!text)return NO;
    while(*expected){if(*text++!=*expected++)return NO;}
    return YES;
}
static void findImage(const char *key,CGPDFObjectRef object,void *context){
    SingleImage *found=context;
    if(prefix(key,"fzImg"))CGPDFDictionaryGetStream(found->objects,key,&found->stream);
}
static UIImage *originalPage(CGPDFPageRef page,BOOL trim){
    CGPDFDictionaryRef resources=NULL;
    SingleImage found={NULL,NULL};
    if(!CGPDFDictionaryGetDictionary(CGPDFPageGetDictionary(page),"Resources",&resources)
       || !CGPDFDictionaryGetDictionary(resources,"XObject",&found.objects)
       || CGPDFDictionaryGetCount(found.objects)!=1)return nil;
    CGPDFDictionaryApplyFunction(found.objects,findImage,&found);
    if(!found.stream)return nil;
    CGPDFDictionaryRef attrs=CGPDFStreamGetDictionary(found.stream);
    const char *kind=NULL,*filter=NULL;
    CGPDFInteger w=0,h=0;
    if(!attrs || !CGPDFDictionaryGetName(attrs,"Subtype",&kind) || !prefix(kind,"Image")
       || !CGPDFDictionaryGetName(attrs,"Filter",&filter) || !prefix(filter,"DCTDecode")
       || !CGPDFDictionaryGetInteger(attrs,"Width",&w) || !CGPDFDictionaryGetInteger(attrs,"Height",&h)
       || w<100 || h<100 || w>2400 || h>2400 || w*h>4300000)return nil;
    CGPDFDataFormat format;
    NSData *data=(__bridge_transfer NSData*)CGPDFStreamCopyData(found.stream,&format);
    if(data.length<4 || data.length>12*1024*1024)return nil;
    const unsigned char *bytes=data.bytes;
    if(bytes[0]!=255 || bytes[1]!=216 || bytes[2]!=255)return nil;
    UIImage *source=[UIImage imageWithData:data];
    if(!source || source.size.width!=w || source.size.height!=h)return nil;
    if(!trim)return source;
    CGColorSpaceRef rgb=CGColorSpaceCreateDeviceRGB();
    if(!rgb)return source;
    CGContextRef ctx=CGBitmapContextCreate(NULL,w,h,8,w*4,rgb,0x4005);
    CGColorSpaceRelease(rgb);
    if(!ctx)return source;
    CGContextDrawImage(ctx,CGRectMake(0,0,w,h),source.CGImage);
    PageBox b=pageBox(CGBitmapContextGetData(ctx),w,h,(int)CGBitmapContextGetBytesPerRow(ctx));
    CGContextRelease(ctx);
    if(b.w==w && b.h==h)return source;
    CGImageRef crop=CGImageCreateWithImageInRect(source.CGImage,CGRectMake(b.x,b.y,b.w,b.h));
    if(!crop)return source;
    UIImage *result=[UIImage imageWithCGImage:crop];
    CGImageRelease(crop);
    return result;
}

// Sempre desenhar a folha completa a partir da origem. O recorte acontece
// depois, nas coordenadas do bitmap, sem deslocar a transformação do PDF.
enum { BaseWidth=1152, BaseHeight=1536 };
static UIImage *normalPage(CGPDFPageRef page,BOOL trim,BOOL converted,PageBox *region){
    if(!page)return nil;
    if(converted){
        UIImage *original=originalPage(page,trim);
        if(original){*region=(PageBox){0,0,0,0};return original;}
    }
    CGContextRef ctx=paint(page,BaseWidth,BaseHeight,CGRectMake(0,0,BaseWidth,BaseHeight),YES);
    if(!ctx)return nil;
    PageBox b={0,0,BaseWidth,BaseHeight};
    if(trim){
        b=pageBox(CGBitmapContextGetData(ctx),BaseWidth,BaseHeight,(int)CGBitmapContextGetBytesPerRow(ctx));
        // Manter a proporção exata no nível de detalhe 3:2.
        b.w-=b.w&1;b.h-=b.h&1;
    }
    *region=b;
    return finish(ctx,&b);
}

static UIImage *detailPage(CGPDFPageRef page,PageBox b){
    if(!page || b.w<2 || b.h<2)return nil;
    int w=BaseWidth*3/2,h=BaseHeight*3/2;
    PageBox part={(3*b.x+1)/2,(3*b.y+1)/2,3*b.w/2,3*b.h/2};
    if(part.x+part.w>w || part.y+part.h>h)return nil;
    return finish(paint(page,w,h,CGRectMake(0,0,w,h),YES),&part);
}

static NSInteger compareBooks(id a,id b,void *context){
    return [(NSString*)a[@"title"] localizedStandardCompare:b[@"title"]];
}

static NSString *seriesName(NSString *title){
    NSRange all=NSMakeRange(0,title.length);
    return [title stringByReplacingOccurrencesOfString:@"[ -]+[0-9]{1,3}$" withString:@"" options:NSRegularExpressionSearch range:all];
}

@interface Reader : UIViewController <UIScrollViewDelegate,UIGestureRecognizerDelegate>
@end

@implementation Reader {
    UIView *_videos;
    UITextField *_query;
    UILabel *_videoStatus,*_networkNote;
    UIButton *_legacyButton;
    BOOL _legacy;
    UIScrollView *_results;
    NSURLConnection *_request;
    NSMutableData *_response;
    NSMutableArray *_codes;
    CGPDFDocumentRef _pdf;
    NSMutableArray *_books,*_thumbs;
    NSMutableDictionary *_marks;
    NSDictionary *_book;
    UIView *_shelf,*_chrome,*_footer;
    UIScrollView *_library,*_scroll;
    UILabel *_position,*_heading;
    UIImageView *_image;
    UIImage *_next,*_normal;
    PageBox _region,_ahead;
    UIButton *_order,*_fit;
    UISlider *_slider;
    NSString *_group;
    int _page,_count,_nextPage;
    NSUInteger _coverIndex;
    BOOL _rtl,_canSave,_whole,_dragOK,_converted;
}
- (BOOL)prefersStatusBarHidden{return YES;}
- (void)viewDidLoad{
    [super viewDidLoad];
    self.automaticallyAdjustsScrollViewInsets=NO;
    self.view.backgroundColor=[UIColor blackColor];
    NSData *data=[NSData dataWithContentsOfFile:Marks];
    id saved=data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil] : nil;
    _canSave=!data || [saved isKindOfClass:[NSDictionary class]];
    _marks=(_canSave && saved) ? [NSMutableDictionary dictionaryWithDictionary:saved] : [NSMutableDictionary dictionary];
    [self showShelf];
}
- (void)addFile:(NSString*)name title:(NSString*)title folder:(NSString*)dir digest:(NSString*)digest{
    if(![name isKindOfClass:[NSString class]] || ![name.lastPathComponent isEqualToString:name] ||
       ![name.pathExtension.lowercaseString isEqualToString:@"pdf"])return;
    NSString *path=[dir stringByAppendingPathComponent:name];
    NSDictionary *stat=[[NSFileManager defaultManager] attributesOfItemAtPath:path error:nil];
    if(![stat[@"NSFileType"] isEqualToString:@"NSFileTypeRegular"])return;
    if(![digest isKindOfClass:[NSString class]] || !digest.length)
        digest=[NSString stringWithFormat:@"%@:%llu",name,[stat[@"NSFileSize"] unsignedLongLongValue]];
    if(![title isKindOfClass:[NSString class]] || !title.length)title=name.stringByDeletingPathExtension;
    [_books addObject:@{@"path":path,@"title":title,@"id":digest}];
}
- (void)loadBooks{
    _books=[NSMutableArray array];
    NSDictionary *db=[NSDictionary dictionaryWithContentsOfFile:[Library stringByAppendingPathComponent:@"Purchases.plist"]];
    NSArray *books=db[@"Books"];
    if([books isKindOfClass:[NSArray class]])
        for(NSUInteger i=0;i<books.count;i++){
            NSDictionary *b=books[i];
            if([b isKindOfClass:[NSDictionary class]])
                [self addFile:b[@"Path"] title:b[@"Name"] folder:Library digest:b[@"Package Hash"]];
        }
    NSArray *files=[[NSFileManager defaultManager] contentsOfDirectoryAtPath:Inbox error:nil];
    for(NSUInteger i=0;i<files.count;i++)
        [self addFile:files[i] title:nil folder:Inbox digest:nil];
    [_books sortUsingFunction:compareBooks context:NULL];
}
- (void)showShelf{
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    if(_pdf){CGPDFDocumentRelease(_pdf);_pdf=NULL;}
    _book=nil; _normal=nil; _next=nil; _image.image=nil;
    [_scroll removeFromSuperview]; [_chrome removeFromSuperview]; [_footer removeFromSuperview];
    _scroll=nil; _chrome=nil; _footer=nil; _image=nil; _order=nil; _position=nil; _fit=nil; _slider=nil;
    [_shelf removeFromSuperview];
    [self loadBooks];
    _shelf=[[UIView alloc] initWithFrame:self.view.bounds];
    _shelf.backgroundColor=paper();
    [self.view addSubview:_shelf];
    CGFloat width=_shelf.bounds.size.width;
    _heading=caption(_shelf,CGRectMake(26,8,width-294,66),_group ?: @"Quadro Reader",_group?24:34,ink());
    if(!_group){
        UIButton *videos=button(_shelf,CGRectMake(width-264,13,114,55),@"▶  Vídeos",self,@selector(showVideos));
        [videos setTitleColor:rust() forState:UIControlStateNormal];
    }
    _heading.font=[UIFont boldSystemFontOfSize:_group?23:34];
    UIButton *refresh=button(_shelf,CGRectMake(width-161,13,152,55),_group?@"‹ Biblioteca":@"Atualizar",self,@selector(refresh));
    [refresh setTitleColor:rust() forState:UIControlStateNormal];
    refresh.titleLabel.font=[UIFont systemFontOfSize:17];
    _library=[[UIScrollView alloc] initWithFrame:CGRectMake(0,78,width,_shelf.bounds.size.height-78)];
    _library.backgroundColor=paper();
    [_shelf addSubview:_library];
    _thumbs=[NSMutableArray array];
    CGFloat start=4;
    NSInteger last=-1;
    id recent=_marks[@"_recent"];
    for(NSUInteger i=0;!_group && i<_books.count;i++){
        NSString *key=_books[i][@"id"];
        NSDictionary *m=_marks[key];
        if(![m isKindOfClass:[NSDictionary class]] || ![m[@"page"] isKindOfClass:[NSNumber class]]
           || ![m[@"total"] isKindOfClass:[NSNumber class]])continue;
        if([m[@"page"] intValue]>=[m[@"total"] intValue])continue;
        if(last<0)last=i;
        if([recent isKindOfClass:[NSString class]] && [key isEqualToString:recent]){last=i;break;}
    }
    if(last>=0){
        NSDictionary *book=_books[last],*m=_marks[book[@"id"]];
        UIView *bar=[[UIView alloc] initWithFrame:CGRectMake(24,2,width-48,128)];
        bar.backgroundColor=[UIColor colorWithRed:.923 green:.905 blue:.874 alpha:1];
        bar.layer.cornerRadius=12;bar.clipsToBounds=YES;
        [_library addSubview:bar];
        UIImageView *cover=[[UIImageView alloc] initWithFrame:CGRectMake(0,0,89,128)];
        cover.contentMode=UIViewContentModeScaleAspectFill;cover.clipsToBounds=YES;cover.tag=last;
        [bar addSubview:cover];[_thumbs addObject:cover];
        caption(bar,CGRectMake(110,12,width-213,19),@"Continuar lendo",15,rust());
        caption(bar,CGRectMake(110,33,width-226,48),book[@"title"],19,ink());
        caption(bar,CGRectMake(110,80,width-226,22),[NSString stringWithFormat:@"Página %@ de %@",m[@"page"],m[@"total"]],14,muted());
        caption(bar,CGRectMake(width-100,28,34,65),@"›",36,rust());
        UIView *line=[[UIView alloc] initWithFrame:CGRectMake(110,110,width-237,3)];
        line.backgroundColor=[UIColor colorWithRed:.82 green:.8 blue:.76 alpha:1];[bar addSubview:line];
        float progress=(float)[m[@"page"] intValue]/[m[@"total"] intValue];
        UIView *fill=[[UIView alloc] initWithFrame:CGRectMake(0,0,(width-237)*progress,3)];
        fill.backgroundColor=rust();[line addSubview:fill];
        button(bar,bar.bounds,@"",self,@selector(open:)).tag=last;
        start=152;
    }
    if(!_group){
        UILabel *section=caption(_library,CGRectMake(26,start,width-148,29),@"Minha coleção",20,ink());
        section.font=[UIFont boldSystemFontOfSize:21];
        UILabel *count=caption(_library,CGRectMake(width-130,start,104,29),[NSString stringWithFormat:@"%u volumes",(unsigned)_books.count],14,muted());
        count.textAlignment=2;count.font=[UIFont systemFontOfSize:14];
        start+=44;
    }
    NSMutableDictionary *groups=[NSMutableDictionary dictionary];
    for(NSUInteger i=0;i<_books.count;i++){
        NSDictionary *book=_books[i];
        NSString *key=seriesName(book[@"title"]);
        groups[key]=@([groups[key] intValue]+1);
    }
    CGFloat w=(width-96)/3;
    CGFloat h=w*1.45;
    int slot=0;
    NSMutableDictionary *seen=[NSMutableDictionary dictionary];
    for(NSUInteger i=0;i<_books.count;i++){
        NSDictionary *book=_books[i];
        NSString *key=seriesName(book[@"title"]);
        int count=[groups[key] intValue];
        BOOL grouped=!_group && count>1;
        if(_group && ![_group isEqualToString:key])continue;
        if(grouped && seen[key])continue;
        seen[key]=@(1);
        CGFloat x=26+(slot%3)*(w+22),y=start+(slot/3)*(h+92);
        UIImageView *thumb=[[UIImageView alloc] initWithFrame:CGRectMake(x,y,w,h)];
        if(grouped){
            UIView *stack=[[UIView alloc] initWithFrame:CGRectMake(x+5,y-4,w-10,12)];
            stack.backgroundColor=[UIColor colorWithRed:.80 green:.78 blue:.75 alpha:1];stack.layer.cornerRadius=5;
            [_library addSubview:stack];
        }
        thumb.backgroundColor=[UIColor colorWithRed:.88 green:.865 blue:.845 alpha:1];
        thumb.tag=i;thumb.contentMode=UIViewContentModeScaleAspectFill;
        thumb.layer.cornerRadius=5;thumb.clipsToBounds=YES;
        [_library addSubview:thumb];[_thumbs addObject:thumb];
        NSString *name=grouped?key:book[@"title"];
        if(!name.length)name=[book[@"path"] lastPathComponent];
        UILabel *title=caption(_library,CGRectMake(x,y+h+8,w,41),name,16,ink());
        title.font=[UIFont systemFontOfSize:16];
        [title sizeToFit];
        CGRect tf=title.frame;
        title.frame=CGRectMake(x,y+h+9,w,tf.size.height>41?41:tf.size.height);
        NSDictionary *m=_marks[book[@"id"]];
        NSString *badge=nil;
        if(grouped)badge=[NSString stringWithFormat:@"%d edições",count];
        else if([m isKindOfClass:[NSDictionary class]])
            badge=[NSString stringWithFormat:@"Página %@ de %@",m[@"page"],m[@"total"]];
        if(badge){
            CGFloat ty=title.frame.size.height;
            UILabel *note=caption(_library,CGRectMake(x,y+h+11+ty,w,19),badge,14,grouped?rust():muted());
            note.font=[UIFont systemFontOfSize:14];
        }
        UIButton *b=button(_library,CGRectMake(x,y,w,h+67),@"",self,@selector(open:));
        b.tag=grouped ? -(NSInteger)i-1 : (NSInteger)i;
        slot++;
    }
    _library.contentSize=CGSizeMake(width,start+((slot+2)/3)*(h+92));
    if(!slot)caption(_library,CGRectMake(30,85,width-60,80),@"Nenhum PDF disponível. Confira a pasta Leitura.",18,muted());
    _coverIndex=0;[self loadCover];
}
- (void)refresh{_group=nil;[self showShelf];}
- (void)loadCover{
    if(_pdf || _coverIndex>=_thumbs.count)return;
    @autoreleasepool{
        UIImageView *thumb=_thumbs[_coverIndex++];
        CGPDFDocumentRef doc=openPDF(_books[thumb.tag][@"path"]);
        if(doc){
            thumb.image=coverImage(doc);
            CGPDFDocumentRelease(doc);
        }
    }
    [self performSelector:@selector(loadCover) withObject:nil afterDelay:.04];
}
- (void)open:(UIButton*)sender{
    if(sender.tag<0){
        _group=seriesName(_books[-sender.tag-1][@"title"]);
        [self showShelf];return;
    }
    _book=_books[sender.tag];
    _pdf=openPDF(_book[@"path"]);
    _count=_pdf?(int)CGPDFDocumentGetNumberOfPages(_pdf):0;
    if(_count<1){
        if(_pdf)CGPDFDocumentRelease(_pdf);
        _pdf=NULL;_heading.text=@"Não foi possível abrir este PDF";return;
    }
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    [_shelf removeFromSuperview]; _shelf=nil; _library=nil; _thumbs=nil;
    _scroll=[[UIScrollView alloc] initWithFrame:self.view.bounds];
    _scroll.backgroundColor=[UIColor blackColor];
    _scroll.delegate=self; _scroll.maximumZoomScale=3;
    _image=[[UIImageView alloc] initWithFrame:_scroll.bounds];
    _image.backgroundColor=[UIColor blackColor];
    _image.contentMode=UIViewContentModeScaleAspectFit;
    [_scroll addSubview:_image]; [self.view addSubview:_scroll];
    UITapGestureRecognizer *tap=[[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(tap:)];
    UITapGestureRecognizer *zoom=[[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(zoom)];
    zoom.numberOfTapsRequired=2;
    [tap requireGestureRecognizerToFail:zoom];
    [_scroll addGestureRecognizer:tap]; [_scroll addGestureRecognizer:zoom];
    UIPanGestureRecognizer *pan=[[UIPanGestureRecognizer alloc] initWithTarget:self action:@selector(drag:)];
    pan.maximumNumberOfTouches=1; pan.delegate=self;
    [_scroll addGestureRecognizer:pan];
    CGSize size=self.view.bounds.size;
    _chrome=[[UIView alloc] initWithFrame:CGRectMake(0,0,size.width,65)];
    _chrome.backgroundColor=night(); [self.view addSubview:_chrome];
    button(_chrome,CGRectMake(0,0,129,65),@"‹ Voltar",self,@selector(showShelf));
    caption(_chrome,CGRectMake(130,4,size.width-390,57),_book[@"title"],16,[UIColor whiteColor]);
    _fit=button(_chrome,CGRectMake(size.width-257,0,130,65),@"",self,@selector(fit));
    _order=button(_chrome,CGRectMake(size.width-127,0,120,65),@"",self,@selector(toggle));
    _footer=[[UIView alloc] initWithFrame:CGRectMake(0,size.height-64,size.width,64)];
    _footer.backgroundColor=night();[self.view addSubview:_footer];
    _slider=[[UISlider alloc] initWithFrame:CGRectMake(26,6,size.width-248,52)];
    _slider.minimumValue=1;_slider.maximumValue=_count>1?_count:2;
    _slider.minimumTrackTintColor=accent();_slider.continuous=NO;
    [_slider addTarget:self action:@selector(jump) forControlEvents:UIControlEventValueChanged];
    [_footer addSubview:_slider];
    _position=caption(_footer,CGRectMake(size.width-215,0,210,64),@"",15,[UIColor whiteColor]);
    _position.textAlignment=NSTextAlignmentCenter;
    _chrome.hidden=YES;_footer.hidden=YES;
    NSDictionary *m=_marks[_book[@"id"]];
    if(![m isKindOfClass:[NSDictionary class]])m=nil;
    if(m && (![m[@"page"] isKindOfClass:[NSNumber class]] || ![m[@"rtl"] isKindOfClass:[NSNumber class]]))m=nil;
    _rtl=[m[@"rtl"] boolValue];
    _whole=[m[@"whole"] isKindOfClass:[NSNumber class]] && [m[@"whole"] boolValue];
    CGPDFDictionaryRef info=CGPDFDocumentGetInfo(_pdf);
    CGPDFStringRef key=NULL;
    _converted=NO;
    if(info && CGPDFDictionaryGetString(info,"Creator",&key)){
        NSString *creator=(__bridge_transfer NSString*)CGPDFStringCopyTextString(key);
        _converted=[creator isEqualToString:@"Leitura iPad 2"];
    }
    if(!m && info && CGPDFDictionaryGetString(info,"Keywords",&key)){
        NSString *keywords=(__bridge_transfer NSString*)CGPDFStringCopyTextString(key);
        _rtl=[keywords isEqualToString:@"ipad-rtl"];
    }
    int resume=[m[@"page"] intValue];
    _page=0;
    [self go:resume>0 && resume<=_count?resume:1];
}
- (void)save{
    if(!_book || !_page)return;
    _marks[_book[@"id"]]=@{@"page":@(_page),@"total":@(_count),@"rtl":@(_rtl),@"whole":@(_whole)};
    _marks[@"_recent"]=_book[@"id"];
    BOOL ok=NO;
    if(_canSave && [[NSFileManager defaultManager] createDirectoryAtPath:Inbox withIntermediateDirectories:YES attributes:nil error:nil]){
        NSData *data=[NSJSONSerialization dataWithJSONObject:_marks options:0 error:nil];
        ok=[data writeToFile:Marks atomically:YES];
    }
    _position.text=[NSString stringWithFormat:@"%d de %d%@",_page,_count,ok?@"":@"  ·  não salvo"];
    _slider.value=_page;
    if(!ok){_chrome.hidden=NO;_footer.hidden=NO;}
    [_fit setTitle:_whole?@"Largura":@"Página toda" forState:UIControlStateNormal];
    [_order setTitle:_rtl?@"Mangá  ←":@"HQ  →" forState:UIControlStateNormal];
}
- (void)go:(int)page{
    if(page<1 || page>_count)return;
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    CGPDFPageRef ref=CGPDFDocumentGetPage(_pdf,page);
    BOOL cached=_next && page==_nextPage;
    PageBox region=_ahead;
    UIImage *pic=cached?_next:normalPage(ref,!_whole,_converted,&region);
    _next=nil;
    if(!pic){_position.text=@"Página indisponível";return;}
    [_scroll setZoomScale:1 animated:NO];
    CGSize size=self.view.bounds.size;
    CGFloat height=size.width*pic.size.height/pic.size.width;
    if(height<size.height)height=size.height;
    _image.frame=CGRectMake(0,0,size.width,height);
    _scroll.contentSize=CGSizeMake(size.width,height);
    _scroll.contentOffset=(CGPoint){0,0};
    _region=region;_normal=pic;_image.image=pic;_page=page;
    [self save];
    if(_page<_count)[self performSelector:@selector(preload) withObject:nil afterDelay:.18];
}
- (void)preload{
    if(_pdf && _page<_count && _scroll.zoomScale<=1.01){
        _nextPage=_page+1;
        CGPDFPageRef ref=CGPDFDocumentGetPage(_pdf,_nextPage);
        _next=normalPage(ref,!_whole,_converted,&_ahead);
    }
}
- (void)didReceiveMemoryWarning{
    [super didReceiveMemoryWarning];
    _next=nil;
    if(_pdf){
        [NSObject cancelPreviousPerformRequestsWithTarget:self];
        if(_normal)_image.image=_normal;
    }
}
- (void)jump{[self go:_count==1?1:(int)(_slider.value+.5)];}
- (void)fit{_whole=!_whole;_next=nil;[self go:_page];_chrome.hidden=YES;_footer.hidden=YES;}
- (BOOL)gestureRecognizer:(UIGestureRecognizer*)a shouldRecognizeSimultaneouslyWithGestureRecognizer:(UIGestureRecognizer*)b{return YES;}
- (void)drag:(UIPanGestureRecognizer*)pan{
    if(pan.state==1)_dragOK=_scroll.zoomScale<=1.01;
    if(pan.state!=UIGestureRecognizerStateEnded || !_dragOK || _scroll.zoomScale>1.01)return;
    CGPoint v=[pan translationInView:self.view];
    CGFloat dx=v.x<0?-v.x:v.x,dy=v.y<0?-v.y:v.y;
    if(dx<38 || dx<1.3*dy)return;
    if((v.x<0)!=_rtl)[self forward];else [self back];
}
- (void)back{[self go:_page-1];}
- (void)forward{[self go:_page+1];}
- (void)toggle{_rtl=!_rtl;[self save];}
- (UIView*)viewForZoomingInScrollView:(UIScrollView*)view{return _image;}
- (void)sharpen{
    if(!_pdf || !_page || !_normal || !_region.w)return;
    CGFloat scale=_scroll.zoomScale;
    if(scale<=1.01){_image.image=_normal;return;}
    if(_image.image!=_normal)return;
    _next=nil;
    UIImage *detail=detailPage(CGPDFDocumentGetPage(_pdf,_page),_region);
    if(detail && detail.size.width*2==_normal.size.width*3 &&
       detail.size.height*2==_normal.size.height*3)_image.image=detail;
}
- (void)scrollViewDidZoom:(UIScrollView*)view{
    if(view!=_scroll || !_pdf || !_region.w)return;
    [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(sharpen) object:nil];
    [self performSelector:@selector(sharpen) withObject:nil afterDelay:.16];
}
- (void)zoom{[_scroll setZoomScale:_scroll.zoomScale>1?1:2 animated:YES];}
- (void)tap:(UITapGestureRecognizer*)gesture{
    CGFloat ratio=[gesture locationInView:self.view].x/self.view.bounds.size.width;
    if((ratio>.33 && ratio<.67)||_scroll.zoomScale>1){
        _chrome.hidden=!_chrome.hidden;_footer.hidden=_chrome.hidden;
    }else if((ratio>.5)!=_rtl)[self forward];
    else [self back];
}
#include "Videos.inc"
- (void)dealloc{if(_pdf)CGPDFDocumentRelease(_pdf);}
@end

@interface QuadroDelegate:NSObject <UIApplicationDelegate>
@property(strong,nonatomic) UIWindow *window;
@end
@implementation QuadroDelegate
- (BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)options{
    self.window=[[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    self.window.backgroundColor=[UIColor blackColor];
    self.window.rootViewController=[Reader new];
    [self.window makeKeyAndVisible];
    return YES;
}
@end
int main(int argc,char **argv){
    @autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass([QuadroDelegate class]));}
}
