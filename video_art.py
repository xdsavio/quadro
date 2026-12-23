"""Capas locais de filmes e episódios. Nunca consulta catálogos na internet."""
import io
from pathlib import Path

import av
from PIL import Image, ImageOps, ImageStat


def _jpg(image):
    image.thumbnail((480, 510), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.convert('RGB').save(out, 'JPEG', quality=86)
    return out.getvalue()


def _picture(raw):
    if not raw or len(raw) > 16 * 1024**2:
        return None
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.width * im.height > 32_000_000:
                return None
            return _jpg(ImageOps.exif_transpose(im))
    except (ValueError, OSError, Image.DecompressionBombError):
        return None


def _attached(stream):
    return bool(stream.disposition & av.stream.Disposition.attached_pic)


def _artwork(container):
    for stream in container.streams.video:
        if _attached(stream):
            for packet in container.demux(stream):
                if packet.size:
                    data = _picture(bytes(packet))
                    if data:
                        return data
                    break
    for stream in container.streams.attachments:
        name = stream.metadata.get('filename', '').lower()
        if name.startswith(('cover', 'poster', 'folder', 'small_cover')):
            data = _picture(stream.data)
            if data:
                return data
    return None


def _score(image):
    # Ignora as barras e privilegia contraste e detalhes no centro do quadro.
    small = ImageOps.fit(image.convert('L'), (96, 54))
    hist = small.histogram()
    lo, hi = sum(hist[:22]), sum(hist[236:])
    std = ImageStat.Stat(small).stddev[0]
    return small.entropy() * 10 + min(std, 65) - 110 * (lo + hi) / (96 * 54)


def _scene(container, stop):
    stream = next((v for v in container.streams.video if not _attached(v)), None)
    if stream is None:
        return None
    best, score = None, float('-inf')
    duration = container.duration or 0
    start = container.start_time or 0
    targets = (.18, .34, .49, .07) if duration > 3 * av.time_base else (.5, 0.)
    for ratio in targets:
        if stop():
            return None
        try:
            offset = start + int(duration * ratio)
            if duration:
                container.seek(offset, backward=True)
            frames = container.decode(stream)
            frame = next(frames, None)
            # Em clipes curtos, o único quadro-chave pode ser a tela preta inicial.
            if duration <= 12 * av.time_base:
                for _ in range(120):
                    if stop():
                        return None
                    if frame is None or frame.time is None or frame.time >= offset/av.time_base:
                        break
                    frame = next(frames, None)
            if frame is None:
                continue
            factor = min(480 / frame.width, 510 / frame.height, 1)
            image = frame.to_image(width=max(1,round(frame.width*factor)),
                                   height=max(1,round(frame.height*factor)))
            value = _score(image)
            if value > score:
                best, score = image, value
            if value > 105:
                break
        except (av.error.FFmpegError, ValueError, OSError):
            continue
    return _jpg(best) if best is not None else None


def thumbnail(source, stop=lambda:False, embedded_only=False):
    # O chamador fornece um arquivo aberto, sem resolver URLs do contêiner.
    options = {'protocol_whitelist':'none',
               'format_whitelist':'mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi'}
    with av.open(source,mode='r',options=options) as container:
        data = _artwork(container)
        if data or embedded_only:
            return data
        return _scene(container, stop)


def local(path, embedded_only=False, stop=lambda:False):
    try:
        with Path(path).open('rb') as source:
            return thumbnail(source, stop, embedded_only)
    except (OSError, ValueError, av.error.FFmpegError):
        return None
