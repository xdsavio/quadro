"""Perfil PDF com análise independente de cada página, sem serviços externos."""
from PIL import Image, ImageChops, ImageFilter


def trim(image, maximum=6):
    if not maximum:
        return image
    w,h = image.size
    # Só corta faixas quase brancas. O menor canal protege traços coloridos.
    r,g,b = image.split()
    darkest = ImageChops.darker(ImageChops.darker(r,g),b)
    box = darkest.point(lambda p: 255 if p < 243 else 0).getbbox()
    if not box:
        return image
    l,t,x,y = box
    pad = max(4,round(min(w,h)*.012))
    # Uma ilustração isolada no centro pode fazer parte da composição.
    if x-l < .60*w or y-t < .60*h:
        return image
    dx,dy = int(w*maximum/100),int(h*maximum/100)
    return image.crop((min(dx,max(0,l-pad)),min(dy,max(0,t-pad)),
                       max(w-dx,min(w,x+pad)),max(h-dy,min(h,y+pad))))


def optimize(page, margin=6):
    page = trim(page,margin)
    sample = page.convert('L')
    sample.thumbnail((800,1000),Image.Resampling.LANCZOS)
    edges = sample.filter(ImageFilter.FIND_EDGES)
    w,h = edges.size
    density=0
    if min(w,h)>8:
        histogram=edges.crop((2,2,w-2,h-2)).histogram()
        density=sum(histogram[70:])/max(1,sum(histogram))
    # Traços finos, retículas e muitos balões recebem mais pixels.
    limit=1792 if density>.085 else 1536 if density>.025 else 1152
    page.thumbnail((limit,limit),Image.Resampling.LANCZOS)
    return page, (93 if density>.085 else 90 if density>.025 else 87)
