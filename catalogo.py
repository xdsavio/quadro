"""Sugestões de título e coleções virtuais. Nada é movido na biblioteca."""
from collections import defaultdict
from pathlib import Path
import re
import unicodedata


def key(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def suggest(stem):
    name = re.sub(r'(?i)(?: - (?:Retrato|Leve))+$', '', stem.strip(' ;'))
    name = re.sub(r'^\s*\[[^]]+\]\s*', '', name)
    name = re.sub(r'\[[^]]*\]', ' ', name)
    name = re.sub(r'(?i)\s*\((?:digital|scan|web[-. ]?dl|rip|(?:480|720|1080|2160)p)\).*$', '', name)
    name = re.sub(r'(?i)\b(?:480p|720p|1080p|2160p|web-dl|webrip|bluray|x26[45])\b.*', '', name)
    name = re.sub(r'[_]+|(?<!\d)\.(?!\d)', ' ', name)
    name = re.sub(r'(?<=\d)\s*\((?:19|20)\d\d\)\s*$', '', name)
    name = " ".join(name.split()).strip(' -.;')
    ep = re.fullmatch(r'(.+?)[\s-]+[sStT](\d{1,2})[ .-]*[eE](\d{1,3})', name)
    if ep:
        return f"{ep[1]} - T{int(ep[2]):02}E{int(ep[3]):02}"
    pair = issue(name)
    if pair and pair[0] and pair[2] is None:
        return f'{pair[0]} - {pair[1]:02}'
    return name or stem


def issue(title):
    title = title.strip(' ;')
    title = re.sub(r'(?i)\s*\((?:digital|scan)\).*$', '', title)
    title = re.sub(r'(?<=\d)\s*\((?:19|20)\d\d\)\s*$', '', title)
    m = re.fullmatch(r'(.+?)[\s-]+[st](\d{1,2})[ .-]*e(\d{1,3})', title, re.I)
    if m:
        return m[1], int(m[3]), int(m[2])
    m = re.fullmatch(r'(.+?)(?:\s*[-–#]\s*|\s+)(?:(?:vol\.?|ed\.?|nº|ep\.?|v)\s*)?(\d{1,3})', title, re.I)
    if m and m[1].strip(' -'):
        return m[1].strip(' -'), int(m[2]), None


def number(item):
    match = issue(item['title'])
    return match[1] if match else 10**6


def groups(items):
    singles, buckets = [], defaultdict(list)
    for item in items:
        parts = issue(item['title'])
        if not parts:
            singles.append(item)
            continue
        series, edition, season = parts
        kind = 'pdf' if Path(item['name']).suffix.lower() == '.pdf' else 'video'
        buckets[(key(series), season, kind)].append(item)
    for identity, members in buckets.items():
        if len(members) < 2:
            singles.extend(members)
            continue
        members.sort(key=number)
        first = members[0]
        series, _, season = issue(first['title'])
        if season is not None:
            series += f' · T{season:02}'
        nums = {number(m) for m in members}
        missing = sorted(set(range(min(nums), max(nums)+1)) - nums)
        singles.append(dict(first, title=series, group=identity, members=members,
                            missing=missing, bytes=sum(m['bytes'] for m in members),
                            cover_bytes=first['bytes']))
    return singles


def repeated(items):
    # O hash cadastrado pelo iBooks é mais confiável que comparar títulos.
    seen = defaultdict(list)
    for item in items:
        if item.get('digest'):
            seen[item['digest'].casefold()].append(item)
    return [group for group in seen.values() if len(group) > 1]


def validate_plan(rows, existing, clean):
    occupied = {key(title) for title in existing}
    result = []
    for old, new in rows:
        if old == new:
            continue
        value = clean(new)
        if key(value) in occupied and key(value) != key(old):
            raise ValueError('Título já usado ou troca de nomes em conflito. Escolha outro título para ' + value)
        occupied.add(key(value))
        result.append((old, value))
    return result
