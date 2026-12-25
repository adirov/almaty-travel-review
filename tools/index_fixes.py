"""Indexing fixes (07.12.2026, after the Search Console check).

1. School pages on the agency site point search engines to the school's own site (snow-school.kz):
   cross-domain canonical, no hreflang. They stay open for visitors; the sitemap drops them because
   their canonical is not their own address.
2. The tours catalogue (/ru/tours/, /en/tours/) lists every private tour, so Google reaches all
   /private-tours/ pages in one click from a strong page (57 pages were "discovered, not indexed").
3. (25.12.2026) 17 pages were still "discovered, not indexed": the catalogue also links the older /tours/ programmes,
   winter tours, biking and every guide article; the home page and the tour pages link the ones that matter to them.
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
HUB_MORE = ['tours/817/', 'tours/379/', 'tours/50/', 'tours/401/', 'tours/810/', 'winter/tours/', 'pages/149.html']
HOME_LINKS = ['private-tours/4-day-golden-ring-almaty/', 'private-tours/3-day-altyn-emel-charyn-kolsai-kaindy/', 'tours/817/',
              'tours/379/', 'tours/50/', 'winter/tours/', 'guide/charyn-canyon-day-trip-from-almaty/', 'guide/almaty-in-winter/']
HOME_TITLE = {'ru': 'Популярные туры и советы', 'en': 'Popular tours and tips'}
GUIDE_TITLE = {'ru': 'Советы перед поездкой', 'en': 'Tips before your trip'}
TOUR_LINKS = [  # (keys in the page path, extra links for its related-tours block)
    (('charyn', 'tours/57/', 'tours/817/'), ['guide/charyn-canyon-day-trip-from-almaty/']),
    (('kolsai', 'tours/54/', 'tours/58/', 'tours/817/'), ['guide/kolsai-kaindy-one-or-two-days/']),
    (('altyn-emel',), ['tours/379/']),
    (('winter', 'tours/400/', 'tours/401/', 'tours/398/'), ['winter/tours/', 'guide/almaty-in-winter/']),
    (('',), ['tours/810/', 'guide/booking-private-tour-from-almaty/']),
]


def _school(s, target):
    s = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', '<link rel="canonical" href="%s">' % target, s, count=1)
    s = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*"\s*/?>\s*', '', s)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + target, s)
    return s


def _h1(s):
    m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    return html.unescape(re.sub(r'<[^>]+>|\s+', ' ', m.group(1)).strip()) if m else ''


def _items(paths, lang, page_map):
    out = []
    for path in paths:
        page = page_map.get('%s/%s%s' % (lang, path, 'index.html' if path.endswith('/') else ''))
        title = _h1(page) if page else ''
        if title:
            out.append('<li><a href="/%s/%s">%s</a></li>' % (lang, path, html.escape(title, quote=False)))
    return ''.join(out)


def _guides(lang, page_map):
    return [rel[3:-len('index.html')] for rel in sorted(page_map) if re.fullmatch(r'%s/guide/[a-z0-9-]+/index\.html' % lang, rel)]


def _home(s, lang, page_map):
    if 'home-popular' in s:
        return s
    items = _items(HOME_LINKS, lang, page_map)
    block = '<div class="home-articles home-popular"><h3>%s</h3><ul>%s</ul></div>' % (HOME_TITLE[lang], items)
    return re.sub(r'</section>(?=</div>\s*<div id="center_footer">)', lambda m: block + m.group(0), s, count=1) if items else s


def _tour(s, path, lang, page_map):
    m = re.search(r'(<!--related:start-->.*?)(</ul></nav><!--related:end-->)', s, re.S)
    if not m:
        return s
    extra = []
    for keys, links in TOUR_LINKS:
        if any(k in path for k in keys):
            extra += [x for x in links if x != path and x not in extra and '/%s/%s"' % (lang, x) not in m.group(1)]
    return s[:m.end(1)] + _items(extra, lang, page_map) + s[m.start(2):]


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
    items.append(_items(HUB_MORE, lang, page_map))
    block = ('<nav class="private-tours-hub" aria-label="%s"><h2>%s</h2><ul>%s</ul></nav>'
             % (HUB_TITLE[lang], HUB_TITLE[lang], ''.join(items)))
    guides = _items(_guides(lang, page_map), lang, page_map)
    if guides:
        block += '<nav class="private-tours-hub" aria-label="%s"><h2>%s</h2><ul>%s</ul></nav>' % (GUIDE_TITLE[lang], GUIDE_TITLE[lang], guides)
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
        for rel in ['%s/index.html' % lang] + (['index.html'] if lang == 'ru' else []):
            if rel in page_map:
                page_map[rel] = _home(page_map[rel], lang, page_map)
        for rel in list(page_map):
            m = re.fullmatch(r'%s/((?:private-tours/[a-z0-9-]+|tours/\d+)/)index\.html' % lang, rel)
            if m:
                page_map[rel] = _tour(page_map[rel], m.group(1), lang, page_map)
    return page_map
