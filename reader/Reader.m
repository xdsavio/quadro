// Quadro Reader experimental. iPad, iOS 8.4, ARMv7.
#ifdef QUADRO_PORTABLE
#import "Interfaces.h"
#else
#import <UIKit/UIKit.h>
#import <CoreGraphics/CoreGraphics.h>
#endif

static NSString *const Inbox=@"/var/mobile/Media/Leitura";
static NSString *const Library=@"/var/mobile/Media/Books/Purchases";
static NSString *const Marks=@"/var/mobile/Media/Leitura/.quadro-reader.json";

static UIColor *accent(void){return [UIColor colorWithRed:1 green:.52 blue:.43 alpha:1];}
static UIColor *night(void){return [UIColor colorWithRed:.065 green:.069 blue:.094 alpha:1];}
static UIColor *dim(void){return [UIColor colorWithRed:.69 green:.71 blue:.78 alpha:1];}

static UILabel *caption(UIView *parent,CGRect frame,NSString *text,int size,UIColor *color){
    UILabel *v=[[UILabel alloc] initWithFrame:frame];
    v.text=text; v.font=[UIFont boldSystemFontOfSize:size];
    v.textColor=color; v.numberOfLines=2;
    [parent addSubview:v];
    return v;
}

static UIButton *button(UIView *parent,CGRect frame,NSString *text,id target,SEL action){
    UIButton *v=[UIButton buttonWithType:UIButtonTypeCustom];
    v.frame=frame;
    [v setTitle:text forState:UIControlStateNormal];
    [v setTitleColor:accent() forState:UIControlStateNormal];
    [v setTitleColor:[UIColor whiteColor] forState:UIControlStateHighlighted];
    v.titleLabel.font=[UIFont boldSystemFontOfSize:17];
    [v addTarget:target action:action forControlEvents:UIControlEventTouchUpInside];
    [parent addSubview:v];
    return v;
}

static CGPDFDocumentRef openPDF(NSString *path){
    return CGPDFDocumentCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path]);
}

static UIImage *render(CGPDFDocumentRef pdf,int index,CGSize size){
    if(!pdf || index<1)return nil;
    CGPDFPageRef page=CGPDFDocumentGetPage(pdf,index);
    if(!page)return nil;
    UIGraphicsBeginImageContextWithOptions(size,YES,1);
    CGContextRef ctx=UIGraphicsGetCurrentContext();
    if(!ctx){UIGraphicsEndImageContext();return nil;}
    CGRect rect=CGRectMake(0,0,size.width,size.height);
    CGContextSetRGBFillColor(ctx,1,1,1,1);
    CGContextFillRect(ctx,rect);
    CGContextTranslateCTM(ctx,0,size.height);
    CGContextScaleCTM(ctx,1,-1);
    CGContextConcatCTM(ctx,CGPDFPageGetDrawingTransform(page,kCGPDFCropBox,rect,0,YES));
    CGContextDrawPDFPage(ctx,page);
    UIImage *result=UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return result;
}

static NSInteger compareBooks(id a,id b,void *context){
    return [(NSString*)a[@"title"] localizedStandardCompare:b[@"title"]];
}

static NSString *seriesName(NSString *title){
    NSRange all=NSMakeRange(0,title.length);
    return [title stringByReplacingOccurrencesOfString:@"[ -]+[0-9]{1,3}$" withString:@"" options:NSRegularExpressionSearch range:all];
}

@interface Reader : UIViewController <UIScrollViewDelegate>
@end

@implementation Reader {
    CGPDFDocumentRef _pdf;
    NSMutableArray *_books,*_thumbs;
    NSMutableDictionary *_marks;
    NSDictionary *_book;
    UIView *_shelf,*_chrome,*_footer;
    UIScrollView *_library,*_scroll;
    UILabel *_position,*_heading;
    UIImageView *_image;
    UIImage *_next;
    UIButton *_order;
    NSString *_group;
    int _page,_count,_nextPage;
    NSUInteger _coverIndex;
    BOOL _rtl,_canSave;
}
- (BOOL)prefersStatusBarHidden{return YES;}
- (void)viewDidLoad{
    [super viewDidLoad];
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
    _book=nil; _next=nil; _image.image=nil;
    [_scroll removeFromSuperview]; [_chrome removeFromSuperview]; [_footer removeFromSuperview];
    _scroll=nil; _chrome=nil; _footer=nil; _image=nil; _order=nil; _position=nil;
    [_shelf removeFromSuperview];
    [self loadBooks];
    _shelf=[[UIView alloc] initWithFrame:self.view.bounds];
    _shelf.backgroundColor=night();
    [self.view addSubview:_shelf];
    CGFloat width=_shelf.bounds.size.width;
    _heading=caption(_shelf,CGRectMake(26,12,width-192,60),_group ?: @"Quadro Reader",28,[UIColor whiteColor]);
    button(_shelf,CGRectMake(width-156,18,140,50),_group ? @"‹ Biblioteca" : @"Atualizar",self,@selector(refresh));
    _library=[[UIScrollView alloc] initWithFrame:CGRectMake(0,86,width,_shelf.bounds.size.height-86)];
    [_shelf addSubview:_library];
    NSMutableDictionary *groups=[NSMutableDictionary dictionary];
    for(NSUInteger i=0;i<_books.count;i++){
        NSDictionary *book=_books[i];
        NSString *key=seriesName(book[@"title"]);
        groups[key]=@([groups[key] intValue]+1);
    }
    _thumbs=[NSMutableArray array];
    CGFloat w=(width-80)/4;
    CGFloat h=w*4/3;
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
        CGFloat x=20+(slot%4)*(w+13),y=(slot/4)*(h+92);
        UIImageView *thumb=[[UIImageView alloc] initWithFrame:CGRectMake(x,y,w,h)];
        thumb.backgroundColor=[UIColor colorWithRed:.14 green:.15 blue:.2 alpha:1];
        thumb.tag=i; thumb.contentMode=UIViewContentModeScaleAspectFit;
        [_library addSubview:thumb];[_thumbs addObject:thumb];
        caption(_library,CGRectMake(x,y+h+4,w,43),grouped?key:book[@"title"],15,[UIColor whiteColor]);
        NSDictionary *m=_marks[book[@"id"]];
        NSString *sub=grouped ? [NSString stringWithFormat:@"%d edições",count] : @"PDF";
        if(!grouped && [m isKindOfClass:[NSDictionary class]])
            sub=[NSString stringWithFormat:@"Página %@ de %@",m[@"page"],m[@"total"]];
        caption(_library,CGRectMake(x,y+h+47,w,22),sub,13,grouped?accent():dim());
        UIButton *b=button(_library,CGRectMake(x,y,w,h+68),@"",self,@selector(open:));
        b.tag=grouped ? -(NSInteger)i-1 : (NSInteger)i;
        slot++;
    }
    _library.contentSize=CGSizeMake(width,((slot+3)/4)*(h+92));
    if(!slot)caption(_library,CGRectMake(30,85,width-60,80),@"Nenhum PDF disponível. Confira a pasta Leitura.",18,dim());
    _coverIndex=0;[self loadCover];
}
- (void)refresh{_group=nil;[self showShelf];}
- (void)loadCover{
    if(_pdf || _coverIndex>=_thumbs.count)return;
    @autoreleasepool{
        UIImageView *thumb=_thumbs[_coverIndex++];
        CGPDFDocumentRef doc=openPDF(_books[thumb.tag][@"path"]);
        if(doc){
            thumb.image=render(doc,1,CGSizeMake(154,205));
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
    _scroll.delegate=self; _scroll.maximumZoomScale=3;
    _image=[[UIImageView alloc] initWithFrame:_scroll.bounds];
    _image.contentMode=UIViewContentModeScaleAspectFit;
    [_scroll addSubview:_image]; [self.view addSubview:_scroll];
    UITapGestureRecognizer *tap=[[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(tap:)];
    UITapGestureRecognizer *zoom=[[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(zoom)];
    zoom.numberOfTapsRequired=2;
    [tap requireGestureRecognizerToFail:zoom];
    [_scroll addGestureRecognizer:tap]; [_scroll addGestureRecognizer:zoom];
    CGSize size=self.view.bounds.size;
    _chrome=[[UIView alloc] initWithFrame:CGRectMake(0,0,size.width,65)];
    _chrome.backgroundColor=night(); [self.view addSubview:_chrome];
    button(_chrome,CGRectMake(0,0,130,65),@"‹ Voltar",self,@selector(showShelf));
    caption(_chrome,CGRectMake(138,4,size.width-290,57),_book[@"title"],16,[UIColor whiteColor]);
    _order=button(_chrome,CGRectMake(size.width-150,0,145,65),@"",self,@selector(toggle));
    _footer=[[UIView alloc] initWithFrame:CGRectMake(0,size.height-64,size.width,64)];
    _footer.backgroundColor=night();[self.view addSubview:_footer];
    button(_footer,CGRectMake(0,0,155,64),@"Anterior",self,@selector(back));
    button(_footer,CGRectMake(size.width-155,0,155,64),@"Próxima",self,@selector(forward));
    _position=caption(_footer,CGRectMake(156,0,size.width-312,64),@"",15,dim());
    _position.textAlignment=NSTextAlignmentCenter;
    NSDictionary *m=_marks[_book[@"id"]];
    if(![m isKindOfClass:[NSDictionary class]])m=nil;
    if(m && (![m[@"page"] isKindOfClass:[NSNumber class]] || ![m[@"rtl"] isKindOfClass:[NSNumber class]]))m=nil;
    _rtl=[m[@"rtl"] boolValue];
    CGPDFDictionaryRef info=CGPDFDocumentGetInfo(_pdf);
    CGPDFStringRef key=NULL;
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
    _marks[_book[@"id"]]=@{@"page":@(_page),@"total":@(_count),@"rtl":@(_rtl)};
    BOOL ok=NO;
    if(_canSave && [[NSFileManager defaultManager] createDirectoryAtPath:Inbox withIntermediateDirectories:YES attributes:nil error:nil]){
        NSData *data=[NSJSONSerialization dataWithJSONObject:_marks options:0 error:nil];
        ok=[data writeToFile:Marks atomically:YES];
    }
    _position.text=[NSString stringWithFormat:@"%d de %d%@",_page,_count,ok?@"":@"  ·  não salvo"];
    [_order setTitle:_rtl?@"Mangá  ←":@"HQ  →" forState:UIControlStateNormal];
}
- (void)go:(int)page{
    if(page<1 || page>_count)return;
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    UIImage *pic=(_next && page==_nextPage)?_next:render(_pdf,page,CGSizeMake(960,1280));
    _next=nil;
    if(!pic){_position.text=@"Página indisponível";return;}
    [_scroll setZoomScale:1 animated:NO];
    _scroll.contentOffset=(CGPoint){0,0};
    _image.image=pic;_page=page;
    [self save];
    if(_page<_count)[self performSelector:@selector(preload) withObject:nil afterDelay:.18];
}
- (void)preload{
    if(_pdf && _page<_count){
        _nextPage=_page+1;
        _next=render(_pdf,_nextPage,CGSizeMake(960,1280));
    }
}
- (void)didReceiveMemoryWarning{
    [super didReceiveMemoryWarning];
    _next=nil;
    if(_pdf)[NSObject cancelPreviousPerformRequestsWithTarget:self];
}
- (void)back{[self go:_page-1];}
- (void)forward{[self go:_page+1];}
- (void)toggle{_rtl=!_rtl;[self save];}
- (UIView*)viewForZoomingInScrollView:(UIScrollView*)view{return _image;}
- (void)zoom{[_scroll setZoomScale:_scroll.zoomScale>1?1:2 animated:YES];}
- (void)tap:(UITapGestureRecognizer*)gesture{
    CGFloat ratio=[gesture locationInView:self.view].x/self.view.bounds.size.width;
    if((ratio>.33 && ratio<.67)||_scroll.zoomScale>1){
        _chrome.hidden=!_chrome.hidden;_footer.hidden=_chrome.hidden;
    }else if((ratio>.5)!=_rtl)[self forward];
    else [self back];
}
- (void)dealloc{if(_pdf)CGPDFDocumentRelease(_pdf);}
@end

@interface QuadroDelegate:NSObject <UIApplicationDelegate>
@property(strong,nonatomic) UIWindow *window;
@end
@implementation QuadroDelegate
- (BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)options{
    self.window=[[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    self.window.rootViewController=[Reader new];
    [self.window makeKeyAndVisible];
    return YES;
}
@end
int main(int argc,char **argv){
    @autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass([QuadroDelegate class]));}
}
