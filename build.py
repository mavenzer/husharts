#!/usr/bin/env python3
"""Builds the hushArts site into dist/. GitHub runs this after every change.

Each photo in paintings/ becomes a painting. The file name carries the details:
    Title, 60x80 cm, 240 EUR.jpg
    Title, 60x80 cm, 240 EUR, sold.jpg
    Title (2).jpg                        extra photo of the same painting
"""
import html, json, pathlib, re, shutil, sys, unicodedata
from urllib.parse import quote
from PIL import Image, ImageOps
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except ImportError:
    pass

ROOT = pathlib.Path(__file__).parent
SITE = json.loads((ROOT / 'site.json').read_text('utf-8'))
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'paintings'
OUT = ROOT / 'dist'
KINDS = {'.jpg', '.jpeg', '.png', '.webp', '.heic'}
E = html.escape
ARTIST, MAIL, IG = SITE['artist'], SITE['email'], SITE['instagram']
IGURL = f'https://www.instagram.com/{IG}/'
URL = f"https://{SITE['domain']}/"

LOTUS = ('<svg viewBox="0 26 160 106" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linejoin="round" aria-hidden="true">'
  + ''.join(f'<g transform="rotate({a} 80 124)"><path fill="FILL" d="M80 124C60 104 60 70 80 44C100 70 100 104 80 124Z"/><path d="M80 124C70 108 70 88 80 72C90 88 90 108 80 124Z"/></g>' for a in (-60, 60, -30, 30, 0))
  + '<circle cx="80" cy="124" r="7" fill="#d9962b" stroke="none"/></svg>')


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'painting'


def read(path):
    name = unicodedata.normalize('NFC', path.stem)
    parts = [p.strip() for p in name.split(',')]
    title = re.sub(r'^\d+[\s._-]+', '', parts[0])
    m = re.search(r'\s*\((\d+)\)\s*$', title)
    nth = int(m[1]) if m else 1
    title = title[:m.start()] if m else title
    d = dict(title=title, nth=nth, path=path, size=None, price=None, sold=False)
    for p in parts[1:]:
        s = re.search(r'(\d+(?:\.\d+)?)\s*[x×X]\s*(\d+(?:\.\d+)?)', p)
        if s: d['size'] = (float(s[1]), float(s[2]))
        elif p.lower() == 'sold': d['sold'] = True
        elif re.search(r'\d', p): d['price'] = int(re.sub(r'\D', '', p))
    return d


def photo(path, base):
    """Resizes only. The colours of the painting are never touched."""
    im = ImageOps.exif_transpose(Image.open(path))
    icc = im.info.get('icc_profile')
    if im.mode not in ('RGB', 'L'): im = im.convert('RGB')
    made = []
    for edge in (900, 2200):
        c = im.copy(); c.thumbnail((edge, edge), Image.LANCZOS)
        f = f'{base}-{edge}.webp'
        c.save(OUT / 'photos' / f, quality=86, method=5, icc_profile=icc)
        made.append((f, *c.size))
    return made


def paintings():
    got = {}
    for p in sorted(SRC.iterdir(), key=lambda p: p.name.lower()):
        if p.suffix.lower() in KINDS and not p.name.startswith('.'):
            d = read(p); got.setdefault(slug(d['title']), []).append(d)
    out = []
    for s, shots in got.items():
        shots.sort(key=lambda d: d['nth'])
        a = dict(shots[0], slug=s, sold=any(d['sold'] for d in shots))
        a['photos'] = [photo(d['path'], f'{s}-{i}') for i, d in enumerate(shots, 1)]
        _, w, h = a['photos'][0][0]
        if a['size'] and (a['size'][0] > a['size'][1]) != (w > h) and w != h:
            a['size'] = a['size'][::-1]                       # 60x80 or 80x60, the photo decides
        a['width'] = a['size'][0] if a['size'] else 60 * min(1, w / h)
        out.append(a)
    return sorted(out, key=lambda a: a['sold'])               # sold ones hang last


num = lambda n: f'{n:g}'
size = lambda a: f"{num(a['size'][0])} × {num(a['size'][1])} cm" if a['size'] else ''
price = lambda a: 'Sold' if a['sold'] else f"€{a['price']:,}" if a['price'] else 'Price on request'


def lotus(fill, width='3.4', dot='#d9962b'):
    return LOTUS.replace('FILL', fill).replace('stroke-width="3.4"', f'stroke-width="{width}"').replace('#d9962b', dot)


def page(title, desc, body, up='', image=None):
    home_ = not up
    top = f'''<header class="top">
<a class="brand" href="{up or './'}" aria-label="hushArts home">{lotus('#cfc5b7' if home_ else '#f6f1e9')}<span><i>hush</i>Arts</span></a>
<nav><a href="{up}#paintings">Paintings</a><a href="{up}#about">About</a><a href="{up}#buy">Buy</a></nav>
</header>'''
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{URL}{image or 'assets/share.jpg'}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="{'#cfc5b7' if home_ else '#f6f1e9'}">
<link rel="icon" href="{up}assets/icon.svg" type="image/svg+xml">
<link rel="preload" href="{up}assets/cormorant.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/style.css">
<script src="{up}assets/site.js" defer></script>
</head>
<body>
{body.replace('<!--top-->', top)}
<footer><span>© {E(ARTIST)}</span><a href="{IGURL}">Instagram</a><a href="{up}impressum/">Impressum</a><a href="{up}privacy/">Privacy</a></footer>
</body>
</html>
'''


ratio = lambda a: a['photos'][0][0][1] / a['photos'][0][0][2]
facts = lambda a: (f"<span>{size(a)}</span>" if a['size'] else '') + (f"<b>Sold</b>" if a['sold'] else f"<span>{price(a)}</span>")
said = lambda a: f"{a['title']}, {size(a)}"


def hang(a, up=''):
    f, w, h = a['photos'][0][1]
    return f'<img class="hung" style="--w:{num(a["size"][0])}" src="{up}photos/{f}" width="{w}" height="{h}" alt="{E(a["title"])} hanging in a room" loading="lazy">'


def plate(up=''):
    return f'''<picture><source media="(max-aspect-ratio:4/5)" srcset="{up}assets/room-tall.webp" width="964" height="1340"><img src="{up}assets/room.webp" width="2000" height="1200" alt="" loading="lazy"></picture>'''


def rows(all_):
    """Fills each row with paintings of equal height."""
    out, row = [], []
    for a in all_:
        row.append(a)
        if sum(map(ratio, row)) >= 1.65: out.append(row); row = []
    if row: out.append(row)
    return out


def home(all_):
    wall, n = '', 0
    for row in rows(all_):
        total = sum(map(ratio, row)); wall += '<ul class="row"' + (f' style="max-width:{total / 1.9 * 100:.0f}%"' if total < 1.65 else '') + '>\n'
        for a in row:
            (f, w, h), big = a['photos'][0]; n += 1
            share = round(100 * ratio(a) / max(total, 1.65))
            wall += f'''<li style="--r:{ratio(a):.4f}"><a href="paintings/{a['slug']}/"><img src="photos/{f}" srcset="photos/{f} {w}w, photos/{big[0]} {big[1]}w" sizes="(max-width:820px) 90vw, {share}vw" width="{w}" height="{h}" alt="{E(a['title'])}, textured painting"{' loading="lazy"' if n > 2 else ''}>
<h3>{E(a['title'])}</h3><div class="facts">{facts(a)}</div></a></li>
'''
        wall += '</ul>\n'
    if not all_:
        wall = f'<p>The paintings will be listed here soon. Until then, you can see them on <a href="{IGURL}">Instagram</a>.</p>'
    sized = [a for a in all_ if a['size']]
    room = ''
    if sized:
        first = max(sized, key=lambda a: (not a['sold'], a['size'][0] * a['size'][1]))      # the biggest one hangs first
        picks = ''.join(f'''<button aria-pressed="{'true' if a is first else 'false'}" aria-label="Hang {E(a['title'])}" data-src="photos/{a['photos'][0][1][0]}" data-w="{num(a['size'][0])}" data-pw="{a['photos'][0][1][1]}" data-ph="{a['photos'][0][1][2]}" data-alt="{E(a['title'])} hanging in a room" data-now="{E(said(a))}"><img src="photos/{a['photos'][0][0][0]}" width="{a['photos'][0][0][1]}" height="{a['photos'][0][0][2]}" alt="" loading="lazy"></button>''' for a in sized)
        room = f'''<section aria-label="Paintings in a room"><figure class="room">{plate()}{hang(first)}</figure>
<div class="seen"><div><h2>See the real size</h2><p><span class="now" aria-live="polite">{E(said(first))}</span>. The bench is 175 cm wide.</p></div>
<div class="pick">{picks if len(sized) > 1 else ''}</div></div></section>
'''
    body = f'''<section class="hero"><picture><source media="(max-aspect-ratio:4/5)" srcset="assets/sun-tall-02.webp"><img src="assets/sun-03.webp" alt="A lotus carved in white plaster, lit by window light" fetchpriority="high"></picture><canvas aria-hidden="true"></canvas>
<!--top-->
<div><h1>Textured paintings by {E(ARTIST)}</h1>
<p>Made by hand in Hamburg.</p>
<a class="button" href="#paintings">See the paintings</a></div>
</section>
<main>
<section class="wall" id="paintings"><h2>Paintings</h2>
{wall}</section>
{room}<section class="about" id="about">{lotus('#1f2328', '1.1')}
<div><h2>About Priyanka</h2><p>Priyanka worked as a data analyst in India. When she married and moved to Hamburg, she decided not to go back to IT.</p>
<p>She bought paint and brushes at the supermarket and started painting. She has kept going ever since.</p></div>
</section>
<section class="buy" id="buy"><h2>Buy a painting</h2>
<div><p>Email Priyanka with the name of the painting and the city you live in. She will reply with the delivery cost and how to pay.</p>
<p class="mail"><a href="mailto:{MAIL}">{MAIL}</a></p></div>
</section>
</main>'''
    return page(f'hushArts, textured paintings by {ARTIST}', f'Textured paintings by {ARTIST}, made by hand in Hamburg.', body)


def piece(a):
    up = '../../'
    shots = ''.join(f'''<button class="zoom" aria-label="Zoom in on {E(a['title'])}"><span><img src="{up}photos/{p[1][0]}" width="{p[1][1]}" height="{p[1][2]}" alt="{E(a['title'])}{', another view' if i else ''}"></span></button>
''' for i, p in enumerate(a['photos']))
    subject = quote(f"{a['title']} (hushArts)")
    body = f'''<!--top-->
<main><div class="piece"><div class="shots">
{shots}</div>
<div class="label"><h1>{E(a['title'])}</h1>
{f'<p>{size(a)}</p>' if a['size'] else ''}<p>{price(a)}</p>
<a class="button" href="mailto:{MAIL}?subject={subject}">{'Ask about similar work' if a['sold'] else 'Email to buy'}</a>
<p>{MAIL}</p><p><a href="{IGURL}">Message on Instagram</a></p></div></div>
{f'<figure class="room">{plate(up)}{hang(a, up)}</figure>' if a['size'] else ''}
</main>'''
    f = ', '.join(x for x in (size(a), price(a)) if x)
    return page(f"{a['title']} by {ARTIST}, hushArts", f"{a['title']}, a textured painting by {ARTIST}. {f}.", body, up, f"photos/{a['photos'][0][1][0]}")


def impressum():
    addr = SITE.get('impressum_address', '').strip()
    lines = '<br>'.join(E(x.strip()) for x in addr.split(',') if x.strip())
    return page('Impressum, hushArts', 'Legal notice for hushArts.', f'''<!--top-->
<main class="text"><h1>Impressum</h1>
<p>{E(ARTIST)}<br>hushArts{'<br>' + lines if lines else ''}</p>
<h2>Contact</h2><p><a href="mailto:{MAIL}">{MAIL}</a></p>
<h2>Copyright</h2><p>All paintings and photos on this site are by {E(ARTIST)}. Please ask before using them.</p>
</main>''', '../')


def privacy():
    return page('Privacy, hushArts', 'How hushArts handles your data.', f'''<!--top-->
<main class="text"><h1>Privacy</h1>
<p>This site sets no cookies, uses no analytics and loads nothing from other companies. The fonts are served from this site.</p>
<h2>Hosting</h2><p>The site is hosted on GitHub Pages by GitHub, Inc. (USA). GitHub logs the IP address of visitors for security. The <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub privacy statement</a> explains how.</p>
<h2>When you write to us</h2><p>If you send an email or an Instagram message, your details are used only to answer you and to handle a purchase.</p>
<h2>Your rights</h2><p>You can ask to see, correct or delete the data held about you, and you can complain to a data protection authority. Write to <a href="mailto:{MAIL}">{MAIL}</a>.</p>
</main>''', '../')


def write(path, text):
    f = OUT / path; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text, 'utf-8')


if __name__ == '__main__':
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / 'assets', OUT / 'assets'); (OUT / 'photos').mkdir()
    (OUT / 'assets/icon.svg').write_text(LOTUS.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace('currentColor', '#1f2328').replace('FILL', '#f6f1e9').replace('viewBox="0 26 160 106"', 'viewBox="0 6 160 160"').replace('stroke-width="3.4"', 'stroke-width="5"'))
    all_ = paintings()
    write('index.html', home(all_))
    for a in all_: write(f"paintings/{a['slug']}/index.html", piece(a))
    write('impressum/index.html', impressum()); write('privacy/index.html', privacy())
    pages = [''] + [f"paintings/{a['slug']}/" for a in all_]
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{URL}{p}</loc></url>' for p in pages) + '</urlset>\n')
    write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {URL}sitemap.xml\n')
    print(f'{len(all_)} painting(s) built:')
    for a in all_: print(f"  {a['title']}  {size(a) or 'NO SIZE'}  {price(a)}  {len(a['photos'])} photo(s)")
