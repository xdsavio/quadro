// Declarações mínimas para a compilação experimental de 32 bits sem SDK.
// Para usar o SDK oficial, compile Reader.m sem QUADRO_PORTABLE.
typedef signed char BOOL;
typedef unsigned int NSUInteger;
typedef int NSInteger;
typedef struct _NSRange { NSUInteger location,length; } NSRange;
static inline NSRange NSMakeRange(NSUInteger x,NSUInteger n){return (NSRange){x,n};}
#define NSRegularExpressionSearch 1024
typedef unsigned int size_t;
typedef float CGFloat;
typedef struct CGPoint { CGFloat x,y; } CGPoint;
typedef struct CGSize { CGFloat width,height; } CGSize;
typedef struct CGRect { CGPoint origin; CGSize size; } CGRect;
typedef struct CGAffineTransform { CGFloat a,b,c,d,tx,ty; } CGAffineTransform;
typedef void *CGContextRef;
typedef void *CGPDFDocumentRef;
typedef void *CGPDFPageRef;
typedef void *CGPDFDictionaryRef;
typedef void *CGPDFObjectRef;
typedef void *CGPDFStreamRef;
typedef int CGPDFInteger;
typedef int CGPDFDataFormat;
typedef const void *CFDataRef;
typedef void *CGPDFStringRef;
typedef const void *CFURLRef;
static inline CGRect CGRectMake(float x,float y,float w,float h){return (CGRect){{x,y},{w,h}};}
static inline CGSize CGSizeMake(float w,float h){return (CGSize){w,h};}
#define YES ((BOOL)1)
#define NO ((BOOL)0)
#define nil ((void*)0)
#define NULL ((void*)0)
#define UIControlEventTouchUpInside (1u<<6)
#define UIControlStateNormal 0
#define UIControlStateHighlighted 1
#define NSTextAlignmentCenter 1
#define UIViewContentModeScaleAspectFit 1
#define UIViewContentModeScaleAspectFill 2
#define UIGestureRecognizerStateEnded 3
#define UIControlEventValueChanged (1u<<12)
typedef void *CGImageRef;
#define UIButtonTypeCustom 0
#define kCGPDFCropBox 1
#define NSOrderedAscending (-1)
#define NSOrderedDescending 1
@class NSString,NSArray,NSDictionary,NSData,NSURL,NSError,UIColor,UIFont,UIImage,UIView,UIViewController,UILabel,UIGestureRecognizer;
@protocol UIApplicationDelegate @end
@protocol UIScrollViewDelegate @end
@protocol UIGestureRecognizerDelegate @end
__attribute__((objc_root_class))
// O primeiro ponteiro pertence ao runtime. Sem ele, o setter de window
// sobrescreve a classe do delegado na primeira atribuição.
@interface NSObject {
    Class isa;
}
+ (id)alloc;
+ (id)new;
+ (Class)class;
- (id)init;
- (BOOL)isKindOfClass:(Class)c;
- (void)performSelector:(SEL)s withObject:(id)o afterDelay:(double)time;
+ (void)cancelPreviousPerformRequestsWithTarget:(id)target;
+ (void)cancelPreviousPerformRequestsWithTarget:(id)target selector:(SEL)sel object:(id)obj;
@end
@interface NSString:NSObject
+ (instancetype)stringWithFormat:(NSString*)s,...;
- (NSUInteger)length;
- (NSString*)stringByAppendingPathComponent:(NSString*)file;
- (NSString*)stringByDeletingPathExtension;
- (NSString*)pathExtension;
- (NSString*)lastPathComponent;
- (NSString*)lowercaseString;
- (BOOL)isEqualToString:(NSString*)s;
- (NSInteger)localizedStandardCompare:(NSString*)s;
- (NSString*)stringByReplacingOccurrencesOfString:(NSString*)a withString:(NSString*)b options:(NSUInteger)opt range:(struct _NSRange)range;
@end
@interface NSNumber:NSObject
+ (NSNumber*)numberWithInt:(int)n;
+ (NSNumber*)numberWithBool:(BOOL)b;
- (int)intValue;
- (BOOL)boolValue;
- (unsigned long long)unsignedLongLongValue;
@end
@interface NSArray:NSObject
@property(readonly) NSUInteger count;
- (id)objectAtIndexedSubscript:(NSUInteger)n;
@end
@interface NSMutableArray:NSArray
+ (instancetype)array;
- (void)addObject:(id)item;
- (void)sortUsingFunction:(NSInteger(*)(id,id,void*))fn context:(void*)context;
@end
@interface NSDictionary:NSObject
+ (instancetype)dictionaryWithContentsOfFile:(NSString*)file;
+ (instancetype)dictionaryWithObjects:(const id[])objects forKeys:(const id[])keys count:(NSUInteger)n;
- (id)objectForKeyedSubscript:(id)key;
- (NSArray*)allKeys;
@end
@interface NSMutableDictionary:NSDictionary
+ (instancetype)dictionary;
+ (instancetype)dictionaryWithDictionary:(NSDictionary*)source;
- (void)setObject:(id)obj forKeyedSubscript:(id)key;
@end
@interface NSData:NSObject
@property(readonly) NSUInteger length;
@property(readonly) const void *bytes;
+ (instancetype)dataWithContentsOfFile:(NSString*)file;
- (BOOL)writeToFile:(NSString*)file atomically:(BOOL)flag;
@end
@interface NSURL:NSObject
+ (instancetype)fileURLWithPath:(NSString*)path;
@end
@interface NSJSONSerialization:NSObject
+ (id)JSONObjectWithData:(NSData*)data options:(NSUInteger)o error:(NSError**)error;
+ (NSData*)dataWithJSONObject:(id)obj options:(NSUInteger)o error:(NSError**)error;
@end
@interface NSFileManager:NSObject
+ (instancetype)defaultManager;
- (BOOL)fileExistsAtPath:(NSString*)path;
- (NSArray*)contentsOfDirectoryAtPath:(NSString*)path error:(NSError**)error;
- (NSDictionary*)attributesOfItemAtPath:(NSString*)path error:(NSError**)error;
- (BOOL)createDirectoryAtPath:(NSString*)path withIntermediateDirectories:(BOOL)flag attributes:(NSDictionary*)a error:(NSError**)err;
@end
@interface UIColor:NSObject
+ (instancetype)clearColor;
+ (instancetype)colorWithRed:(CGFloat)r green:(CGFloat)g blue:(CGFloat)b alpha:(CGFloat)a;
+ (instancetype)whiteColor;
+ (instancetype)blackColor;
@end
@interface UIFont:NSObject
+ (instancetype)fontWithName:(NSString*)name size:(CGFloat)size;
+ (instancetype)boldSystemFontOfSize:(CGFloat)s;
+ (instancetype)systemFontOfSize:(CGFloat)s;
@end
@interface CALayer:NSObject
@property CGFloat cornerRadius;
@end
@interface UIView:NSObject
@property(readonly) CALayer *layer;
@property BOOL opaque;
- (instancetype)initWithFrame:(CGRect)rect;
@property CGRect frame,bounds;
@property CGPoint center;
@property(getter=isHidden) BOOL hidden;
@property(getter=isUserInteractionEnabled) BOOL userInteractionEnabled;
@property BOOL clipsToBounds;
@property NSInteger tag,contentMode;
@property(retain) UIColor *backgroundColor;
- (void)sizeToFit;
- (void)addSubview:(UIView*)v;
- (void)removeFromSuperview;
- (void)addGestureRecognizer:(UIGestureRecognizer*)g;
@end
@interface UIViewController:NSObject
@property BOOL automaticallyAdjustsScrollViewInsets;
@property(retain) UIView *view;
- (void)viewDidLoad;
- (void)viewDidLayoutSubviews;
- (void)didReceiveMemoryWarning;
@end
@interface UIScreen:NSObject
+ (instancetype)mainScreen;
@property(readonly) CGRect bounds;
@end
@interface UIWindow:UIView
@property(retain) UIViewController *rootViewController;
- (void)makeKeyAndVisible;
@end
@interface UIApplication:NSObject @end
@interface UIApplication (Video)
+ (instancetype)sharedApplication;
- (BOOL)openURL:(NSURL*)url;
@end
@interface UITextField:UIView
@property(copy) NSString *text, *placeholder;
@property NSInteger borderStyle,returnKeyType;
@property(assign) id delegate;
- (BOOL)resignFirstResponder;
@end
@interface NSCharacterSet:NSObject
+ (instancetype)alphanumericCharacterSet;
+ (instancetype)whitespaceAndNewlineCharacterSet;
@end
@interface NSString (Video)
- (instancetype)initWithData:(NSData*)d encoding:(NSUInteger)e;
- (NSString*)stringByAddingPercentEncodingWithAllowedCharacters:(NSCharacterSet*)s;
- (NSString*)stringByTrimmingCharactersInSet:(NSCharacterSet*)s;
- (NSString*)stringByReplacingOccurrencesOfString:(NSString*)a withString:(NSString*)b;
- (NSString*)substringWithRange:(NSRange)r;
@end
@interface NSURL (Video)
+ (instancetype)URLWithString:(NSString*)s;
@end
@interface NSMutableData:NSData
+ (instancetype)data;
- (void)appendData:(NSData*)data;
@end
@interface NSURLRequest:NSObject @end
@interface NSMutableURLRequest:NSURLRequest
+ (instancetype)requestWithURL:(NSURL*)url cachePolicy:(NSUInteger)p timeoutInterval:(double)t;
@property BOOL HTTPShouldHandleCookies;
@end
@interface NSURLResponse:NSObject @end
@interface NSHTTPURLResponse:NSURLResponse
@property(readonly) NSInteger statusCode;
@end
@interface NSURLConnection:NSObject
- (instancetype)initWithRequest:(NSURLRequest*)request delegate:(id)delegate;
- (void)cancel;
@end
@interface NSTextCheckingResult:NSObject
- (NSRange)rangeAtIndex:(NSUInteger)n;
@end
@interface NSRegularExpression:NSObject
+ (instancetype)regularExpressionWithPattern:(NSString*)p options:(NSUInteger)o error:(NSError**)e;
- (NSArray*)matchesInString:(NSString*)s options:(NSUInteger)o range:(NSRange)r;
@end
@interface UILabel:UIView
@property(retain) UIColor *textColor;
@property(copy) NSString *text;
@property(retain) UIFont *font;
@property NSInteger textAlignment,numberOfLines;
@end
@interface UIControl:UIView
- (void)addTarget:(id)target action:(SEL)action forControlEvents:(NSUInteger)events;
@end
@interface UISlider:UIControl
@property float minimumValue,maximumValue,value;
@property BOOL continuous;
@property(retain) UIColor *minimumTrackTintColor;
@end
@interface UIButton:UIControl
+ (instancetype)buttonWithType:(NSInteger)type;
@property(readonly) UILabel *titleLabel;
- (void)setTitle:(NSString*)title forState:(NSUInteger)state;
- (void)setTitleColor:(UIColor*)color forState:(NSUInteger)state;
@end
@interface UIScrollView:UIView
@property CGSize contentSize;
@property CGPoint contentOffset;
@property CGFloat maximumZoomScale,minimumZoomScale,zoomScale;
@property(assign) id<UIScrollViewDelegate> delegate;
- (void)setZoomScale:(CGFloat)scale animated:(BOOL)flag;
@end
@interface UIImage:NSObject
+ (instancetype)imageWithData:(NSData*)data;
@property(readonly) CGImageRef CGImage;
@property(readonly) CGSize size;
+ (instancetype)imageWithCGImage:(CGImageRef)image;
@end
@interface UIImageView:UIView
@property(retain) UIImage *image;
@end
@interface UIGestureRecognizer:NSObject
@property(assign) id<UIGestureRecognizerDelegate> delegate;
@property(readonly) NSInteger state;
- (instancetype)initWithTarget:(id)target action:(SEL)selector;
- (CGPoint)locationInView:(UIView*)view;
- (void)requireGestureRecognizerToFail:(UIGestureRecognizer*)g;
@end
@interface UIPanGestureRecognizer:UIGestureRecognizer
@property NSUInteger maximumNumberOfTouches;
- (CGPoint)translationInView:(UIView*)view;
@end
@interface UITapGestureRecognizer:UIGestureRecognizer
@property NSUInteger numberOfTapsRequired;
@end
extern int UIApplicationMain(int,char **,NSString*,NSString*);
extern NSString* NSStringFromClass(Class);
extern CGPDFDocumentRef CGPDFDocumentCreateWithURL(CFURLRef);
extern void CGPDFDocumentRelease(CGPDFDocumentRef);
extern size_t CGPDFDocumentGetNumberOfPages(CGPDFDocumentRef);
extern CGPDFDictionaryRef CGPDFDocumentGetInfo(CGPDFDocumentRef);
extern CGPDFDictionaryRef CGPDFPageGetDictionary(CGPDFPageRef);
extern size_t CGPDFDictionaryGetCount(CGPDFDictionaryRef);
extern _Bool CGPDFDictionaryGetDictionary(CGPDFDictionaryRef,const char*,CGPDFDictionaryRef*);
extern _Bool CGPDFDictionaryGetStream(CGPDFDictionaryRef,const char*,CGPDFStreamRef*);
extern _Bool CGPDFDictionaryGetInteger(CGPDFDictionaryRef,const char*,CGPDFInteger*);
extern _Bool CGPDFDictionaryGetName(CGPDFDictionaryRef,const char*,const char**);
extern void CGPDFDictionaryApplyFunction(CGPDFDictionaryRef,void(*)(const char*,CGPDFObjectRef,void*),void*);
extern CGPDFDictionaryRef CGPDFStreamGetDictionary(CGPDFStreamRef);
extern CFDataRef CGPDFStreamCopyData(CGPDFStreamRef,CGPDFDataFormat*);
extern _Bool CGPDFDictionaryGetString(CGPDFDictionaryRef,const char *,CGPDFStringRef *);
extern const void *CGPDFStringCopyTextString(CGPDFStringRef);
extern CGPDFPageRef CGPDFDocumentGetPage(CGPDFDocumentRef,size_t);
extern CGAffineTransform CGPDFPageGetDrawingTransform(CGPDFPageRef,int,CGRect,int,BOOL);
extern void CGContextTranslateCTM(CGContextRef,CGFloat,CGFloat);
extern void CGContextScaleCTM(CGContextRef,CGFloat,CGFloat);
extern void CGContextConcatCTM(CGContextRef,CGAffineTransform);
extern void CGContextSetInterpolationQuality(CGContextRef,int);
extern void CGContextSetShouldAntialias(CGContextRef,_Bool);
extern void CGContextDrawPDFPage(CGContextRef,CGPDFPageRef);
extern void CGContextDrawImage(CGContextRef,CGRect,CGImageRef);
typedef void *CGColorSpaceRef;
extern CGColorSpaceRef CGColorSpaceCreateDeviceRGB(void);
extern void CGColorSpaceRelease(CGColorSpaceRef);
extern CGContextRef CGBitmapContextCreate(void*,size_t,size_t,size_t,size_t,CGColorSpaceRef,unsigned);
extern CGImageRef CGBitmapContextCreateImage(CGContextRef);
extern void CGContextRelease(CGContextRef);
extern size_t CGBitmapContextGetBytesPerRow(CGContextRef);
extern size_t CGBitmapContextGetBitsPerPixel(CGContextRef);
extern void *CGBitmapContextGetData(CGContextRef);
extern CGImageRef CGImageCreateWithImageInRect(CGImageRef,CGRect);
extern void CGImageRelease(CGImageRef);
extern void CGContextSetRGBFillColor(CGContextRef,CGFloat,CGFloat,CGFloat,CGFloat);
extern void CGContextFillRect(CGContextRef,CGRect);
extern void UIGraphicsBeginImageContextWithOptions(CGSize,BOOL,CGFloat);
extern CGContextRef UIGraphicsGetCurrentContext(void);
extern UIImage *UIGraphicsGetImageFromCurrentImageContext(void);
extern void UIGraphicsEndImageContext(void);

@interface NSError:NSObject
@property(readonly) NSInteger code;
@end

@interface NSUserDefaults:NSObject
+ (instancetype)standardUserDefaults;
- (id)objectForKey:(NSString*)key;
- (BOOL)boolForKey:(NSString*)key;
- (void)setBool:(BOOL)value forKey:(NSString*)key;
- (BOOL)synchronize;
@end
