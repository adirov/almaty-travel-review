"""Indexing fixes (07.12.2026, after the Search Console check).

1. School pages on the agency site point search engines to the school's own site (snow-school.kz):
   cross-domain canonical, no hreflang. They stay open for visitors; the sitemap drops them because
   their canonical is not their own address.
2. The tours catalogue (/ru/tours/, /en/tours/) lists every private tour, so Google reaches all
   /private-tours/ pages in one click from a strong page (57 pages were "discovered, not indexed").
"""
import html
import re

SCHOOL = 'https://snow-school.kz'
SCHOOL_CANONICAL = {
    'ru/winter/almaty-snow-school/index.html': SCHOOL + '/ru/',
    'en/winter/almaty-snow-school/index.html': SCHOOL + '/en/',
    'ru/winter/ski-lessons/index.html': SCHOOL + '/ru/services/ski-lessons/',
    'en/winter/ski-lessons/index.html': SCHOOL + '/en/services/ski-lessons/',
}
HUB_TITLE = {'ru': 'Все частные туры из Алматы', 'en': 'All private tours from Almaty'}


def _school(s, target):
    s = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', '<link rel="canonical" href="%s">' % target, s, count=1)
    s = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*"\s*/?>\s*', '', s)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + target, s)
    return s


def _h1(s):
    m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    return html.unescape(re.sub(r'<[^>]+>|\s+', ' ', m.group(1)).strip()) if m else ''


def _hub(s, lang, page_map):
    if 'private-tours-hub' in s:
        return s
    items = []
    for rel in sorted(page_map):
        m = re.fullmatch(r'%s/private-tours/([a-z0-9-]+)/index\.html' % lang, rel)
        if not m:
            continue
        title = _h1(page_map[rel]) or m.group(1).replace('-', ' ')
        items.append('<li><a href="/%s/private-tours/%s/">%s</a></li>' % (lang, m.group(1), html.escape(title, quote=False)))
    if not items:
        return s
    block = ('<nav class="private-tours-hub" aria-label="%s"><h2>%s</h2><ul>%s</ul></nav>'
             % (HUB_TITLE[lang], HUB_TITLE[lang], ''.join(items)))
    s2 = re.sub(r'(<section class="almaty-seo-block">.*?)(</section>)', lambda m: m.group(1) + block + m.group(2), s, count=1, flags=re.S)
    if s2 == s:
        s2 = re.sub(r'(<h1[^>]*>.*?</h1>)', lambda m: m.group(1) + block, s, count=1, flags=re.S)
    return s2


def apply(page_map):
    for rel, target in SCHOOL_CANONICAL.items():
        for r in (rel, 'summer/' + rel):
            if r in page_map:
                page_map[r] = _school(page_map[r], target)
    for lang in ('ru', 'en'):
        rel = '%s/tours/index.html' % lang
        if rel in page_map:
            page_map[rel] = _hub(page_map[rel], lang, page_map)
    return page_map
