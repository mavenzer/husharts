#!/usr/bin/env python3
"""Builds the hushArts site into dist/. GitHub runs this after every change.

Each photo in paintings/ becomes a painting. The file name carries the facts:
    Gilded Tide, textured, 30x40 cm.jpg
    Afterglow, blended, 55x75 cm, 240 EUR.jpg
    Afterglow, blended, 55x75 cm, sold.jpg
    Gilded Tide (2).jpg                  extra photo of the same painting
A text file with the same title tells its story:
    Gilded Tide.txt                      first line: the material, the rest: the story
The colours of the living paint are read from the photo itself.
"""
import colorsys, html, json, pathlib, re, shutil, sys, unicodedata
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
    d = dict(title=title, nth=nth, path=path, size=None, price=None, sold=False, kind=None)
    for p in parts[1:]:
        s = re.search(r'(\d+(?:\.\d+)?)\s*[x×X]\s*(\d+(?:\.\d+)?)', p)
        if s: d['size'] = (float(s[1]), float(s[2]))
        elif p.lower() == 'sold': d['sold'] = True
        elif p.lower() in ('blended', 'textured'): d['kind'] = p.lower()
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


def look(path, kind):
    """Six colours from top to bottom of the painting, plus its brightest accent."""
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB').resize((48, 60), Image.LANCZOS)
    hexa = lambda c: '#%02x%02x%02x' % tuple(int(max(0, min(1, x)) * 255) for x in c)
    stops = []
    for i in range(6):
        px = [im.getpixel((x, y)) for y in range(i * 10, i * 10 + 10) for x in range(5, 43)]
        h, l, v = colorsys.rgb_to_hls(*[sum(p[k] for p in px) / len(px) / 255 for k in range(3)])
        stops.append(hexa(colorsys.hls_to_rgb(h, min(l, .62), min(1, v * 1.35))))
    big = ImageOps.exif_transpose(Image.open(path)).convert('RGB').resize((160, 200))
    vivid = sorted((big.getpixel((x, y)) for y in range(200) for x in range(160)), key=lambda c: (max(c) - min(c)) / 255 * (.35 + max(c) / 255))[-60:]
    h, l, v = colorsys.rgb_to_hls(*[sum(c[k] for c in vivid) / 60 / 255 for k in range(3)])
    accent = hexa(colorsys.hls_to_rgb(h, max(.58, min(l, .7)), min(1, v * 1.3)))
    return dict(stops=stops, accent=accent, relief=1 if kind == 'textured' else 0)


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
        a['look'] = look(shots[0]['path'], a['kind'])
        t = SRC / f"{a['title']}.txt"
        lines = [x.strip() for x in t.read_text('utf-8').splitlines() if x.strip()] if t.exists() else []
        a['made'], a['story'] = (lines[0], lines[1:]) if lines else ({'blended': 'Blended acrylic on canvas', 'textured': 'Textured painting on canvas'}.get(a['kind'], 'Original on canvas'), [])
        _, w, h = a['photos'][0][0]
        if a['size'] and (a['size'][0] > a['size'][1]) != (w > h) and w != h:
            a['size'] = a['size'][::-1]                       # 60x80 or 80x60, the photo decides
        a['width'] = a['size'][0] if a['size'] else 60 * min(1, w / h)
        out.append(a)
    return sorted(out, key=lambda a: a['sold'])               # sold ones come last


num = lambda n: f'{n:g}'
size = lambda a: f"{num(a['size'][0])} × {num(a['size'][1])} cm" if a['size'] else ''
price = lambda a: 'Sold' if a['sold'] else f"€{a['price']:,}" if a['price'] else 'Price on request'


def lotus(fill, width='3.4'):
    return LOTUS.replace('FILL', fill).replace('stroke-width="3.4"', f'stroke-width="{width}"')


def name(t):
    """Gilded Tide: first word in italics, last in bold, as on the Instagram covers."""
    w = t.split()
    return f'<b>{E(t)}</b>' if len(w) == 1 else f"<i>{E(' '.join(w[:-1]))}</i> <b>{E(w[-1])}</b>"


def data(k, **more):
    return f" data-look='{json.dumps({**k, **more})}'"


CHAT = f'https://ig.me/m/{IG}'
SKY = dict(stops=['#0e1140', '#171f6b', '#1f6fe0', '#ffd23c', '#d63a0e', '#120b12'], accent='#ffd36a', relief=0, stars=1)
TIDE = dict(stops=['#34363c', '#4a4c52', '#57595f', '#3d3e44', '#292a2f', '#1c1d21'], accent='#e0b24e', relief=1, eye=[.70, .45])
EMBER = dict(stops=['#2a0710', '#6d0f1c', '#b3202a', '#a01a26', '#4d0a15', '#190509'], accent='#ff8f7a', relief=0)
TONES = {
    'sunset blue and gold': SKY,
    'deep crimson': EMBER,
    'ink and gold': TIDE,
    'northern green': dict(stops=['#0c2417', '#1d5a2c', '#5fae2f', '#cfe3c8', '#3c5a48', '#0d1412'], accent='#c6f07a'),
    'chalk and sand': dict(stops=['#f3ebde', '#e8dac5', '#d8bd99', '#c9a27e', '#b3855c', '#8f6744'], accent='#fff6e4'),
}


def page(title, desc, body, up='', image=None, paint=True, ld=None):
    top = f"""<header class="top">
<a class="brand" href="{up or './'}" aria-label="hushArts home">{lotus('none')}<span><i>hush</i>Arts</span></a>
<nav><a href="{up}#paintings">Paintings</a><a href="{up}#why">Why buy</a><a href="{up}#commission">Commission</a></nav>
</header>"""
    return f"""<!DOCTYPE html>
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
<meta name="theme-color" content="#15171b">
<link rel="icon" href="{up}assets/icon.svg" type="image/svg+xml">
<link rel="preload" href="{up}assets/cormorant.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/style.css">
{f'<script type="application/ld+json">{json.dumps(ld)}</script>' if ld else ''}
</head>
<body>
{'<canvas id="paint" aria-hidden="true"></canvas>' if paint else ''}
{top}
{body}
<footer><span>© {E(ARTIST)}, Hamburg</span><a href="{IGURL}">Instagram</a><a href="mailto:{MAIL}">{MAIL}</a><a href="{up}impressum/">Impressum</a><a href="{up}privacy/">Privacy</a></footer>
<script src="{up}assets/paint.js"></script><script src="{up}assets/site.js"></script>
</body>
</html>
"""


ratio = lambda a: a['photos'][0][0][1] / a['photos'][0][0][2]
said = lambda a: f"{a['title']}, {size(a)}"


def facts(a):
    return '<ul>' + ''.join(f'<li>{E(x)}</li>' for x in (a['made'], size(a), price(a) if a['sold'] or a['price'] else '') if x) + '</ul>'


def ask(a):
    subject = quote(f"{a['title']} (hushArts)")
    return f"""<div class="act"><a class="button" href="{CHAT}">{'Ask for one like it' if a['sold'] else f"Ask about {E(a['title'])}"}</a><a class="plain" href="mailto:{MAIL}?subject={subject}">or by email</a></div>"""


def hang(a, up=''):
    f, w, h = a['photos'][0][1]
    return f'<img class="hung" style="--w:{num(a["size"][0])}" src="{up}photos/{f}" width="{w}" height="{h}" alt="{E(a["title"])} hanging in a room" loading="lazy">'


def stage(a, up=''):
    return f"""<div class="stage"><picture><source media="(max-aspect-ratio:4/5)" srcset="{up}assets/room-tall.webp" width="964" height="1340"><img src="{up}assets/room.webp" width="2000" height="1200" alt="" loading="lazy"></picture>{hang(a, up)}</div>"""


def chapter(a, i):
    f, w, h = a['photos'][0][1]
    s = a['look']['stops']
    side = -1 if i % 2 else 1
    return f"""<section class="piece"{data(a['look'], dim=.42, eye=[.30 if i % 2 == 0 else .70, .46])}><div>
<a class="box" data-side="{side}" href="paintings/{a['slug']}/" aria-label="{E(a['title'])}, see it up close" style="--r:{ratio(a):.4f};--s1:{s[0]};--s2:{s[2]};--s3:{s[5]}"><span class="shade"></span><span class="l"></span><span class="r"></span><span class="front"><img src="photos/{f}" width="{w}" height="{h}" alt="{E(a['title'])}, {E(a['made'].lower())}"></span></a>
<div class="say"><h2>{name(a['title'])}</h2>{''.join(f'<p>{E(x)}</p>' for x in a['story'])}{facts(a)}{ask(a)}</div>
</div></section>
"""


def home(all_):
    pieces = ''.join(chapter(a, i) for i, a in enumerate(all_))
    if not all_:
        pieces = f'<section class="story"{data(TIDE, dim=.5)}><h2>The paintings arrive here soon</h2><p>Until then, you can see them on <a href="{IGURL}">Instagram</a>.</p></section>'
    sized = [a for a in all_ if a['size']]
    room = ''
    if sized:
        first = max(sized, key=lambda a: (not a['sold'], a['size'][0] * a['size'][1]))      # the biggest one hangs first
        picks = ''.join(f"""<button aria-pressed="{'true' if a is first else 'false'}" aria-label="Hang {E(a['title'])}" data-src="photos/{a['photos'][0][1][0]}" data-w="{num(a['size'][0])}" data-pw="{a['photos'][0][1][1]}" data-ph="{a['photos'][0][1][2]}" data-alt="{E(a['title'])} hanging in a room" data-now="{E(said(a))}"><img src="photos/{a['photos'][0][0][0]}" width="{a['photos'][0][0][1]}" height="{a['photos'][0][0][2]}" alt="" loading="lazy"></button>""" for a in sized)
        room = f"""<section class="room" aria-label="Paintings in a room"><div>{stage(first)}
<div class="bar"><div><h2>This is the real size</h2><p><span class="now" aria-live="polite">{E(said(first))}</span>, above a 175 cm bench.</p></div>
<div class="pick">{picks if len(sized) > 1 else ''}</div></div></div></section>
"""
    steps = sorted(p for p in (ROOT / 'making').glob('*') if p.suffix.lower() in KINDS) if (ROOT / 'making').exists() else []
    made = ''
    if len(steps) > 1:
        pics = ''.join(f'<li><img src="photos/{photo(p, f"making-{i}")[0][0]}" width="666" height="666" alt="" loading="lazy"><p>{E(re.sub(r"^[0-9]+ *", "", p.stem))}</p></li>' for i, p in enumerate(steps, 1))
        made = f'<section class="made"{data(EMBER, dim=.5)}><div><h2>From white canvas to one of one</h2><ol style="--n:{len(steps)}">{pics}</ol></div></section>\n'
    promises = SITE.get('promises') or []
    tones = ''.join(f"""<label class="tone" title="{E(t)}"><input type="radio" name="tone" value="{E(t)}"{' checked' if t == 'ink and gold' else ''} aria-label="{E(t)}"><span style="--g:linear-gradient({','.join(k['stops'])})"></span></label>""" for t, k in TONES.items())
    chips = lambda n, opts, on: ''.join(f'<label><input type="radio" name="{n}" value="{E(v)}"{" checked" if v == on else ""}><span>{E(l)}</span></label>' for v, l in opts)
    sizes = [('30 × 40 cm',) * 2, ('40 × 40 cm',) * 2, ('50 × 40 cm',) * 2, ('55 × 75 cm',) * 2, ('in a size that fits my wall', 'My own size')]
    body = f"""<div class="intro" aria-hidden="true">{lotus('none', '1.3')}</div>
<main>
<section class="hero"{data(SKY)}><h1>Own the only one</h1>
<div><p>Original paintings by {E(ARTIST)}, blended and built by hand in Hamburg. When one is gone, it&rsquo;s gone.</p><a class="button" href="#paintings">See the paintings</a></div>
</section>
<section class="two"><i{data(SKY, dim=.72, stars=1)}></i><i{data(TIDE, dim=1)}></i>
<div><h2>Some are blended until every edge disappears</h2><h2>Others are built until they throw a shadow</h2></div>
</section>
<div id="paintings">
{pieces}</div>
{room}{made}<section class="why" id="why"{data(TIDE, dim=.46)}><h2>Why it&rsquo;s worth your wall</h2>
<article><h3>It exists once</h3><p>Every piece is an original on canvas, never a print. Nobody else will have yours.</p></article>
<article><h3>It changes with the day</h3><p>Raised paint and gold edges catch morning sun and lamplight differently. You&rsquo;ll keep noticing new things in it.</p></article>
<article><h3>It can start from your room</h3><p>Tell Priyanka the size and the colours you live with, and she can paint one for that wall.</p></article>
<article><h3>You talk to the painter</h3><p>Your message goes to Priyanka, not to a gallery. Ask her anything about how a piece was made.</p></article>
{'<ul>' + ''.join(f'<li>{E(x)}</li>' for x in promises) + '</ul>' if promises else ''}
</section>
<section class="story"{data(SKY, dim=.62)}><blockquote><h2>&ldquo;Somewhere between India and Hamburg, I stopped pretending I wanted my old career back.&rdquo;</h2></blockquote>
<div><p>{E(ARTIST)} was a data analyst. Then she walked into a supermarket in Hamburg, picked up some colours and brushes, and started painting.</p>
<p>&ldquo;For the first time in a long while, I felt calm. Really calm.&rdquo;</p>
<p>That calm is what the name hushArts stands for, and it&rsquo;s what you hang on your wall.</p></div>
</section>
<section class="make" id="commission"{data(TIDE)}><form data-mail="{MAIL}" data-tones='{E(json.dumps(TONES), quote=False).replace(chr(39), "&#39;")}'>
<h2>Paint one for my wall</h2>
<fieldset><legend>Style</legend>{chips('style', [('blended', 'Blended'), ('textured', 'Textured')], 'textured')}</fieldset>
<fieldset><legend>Colours</legend>{tones}</fieldset>
<fieldset><legend>Size</legend>{chips('size', sizes, '55 × 75 cm')}</fieldset>
<output></output>
<div class="act"><a class="button dm" href="{CHAT}" target="_blank" rel="noopener">Copy and open Instagram</a><a class="plain mail" href="mailto:{MAIL}">Send as email</a></div>
</form></section>
</main>"""
    return page('hushArts, original paintings by ' + ARTIST, f'Original blended and textured paintings by {ARTIST}, made by hand in Hamburg. Each one exists once.', body)


def piece(a):
    up = '../../'
    shots = ''.join(f"""<button class="zoom" aria-label="Zoom in on {E(a['title'])}"><span><img src="{up}photos/{p[1][0]}" width="{p[1][1]}" height="{p[1][2]}" alt="{E(a['title'])}{', another view' if i else ''}"></span></button>
""" for i, p in enumerate(a['photos']))
    body = f"""<main>
<section class="solo"{data(a['look'], dim=.40, eye=[.32, .46])}><div class="shots">
{shots}</div>
<div class="say"><h1>{name(a['title'])}</h1>{''.join(f'<p>{E(x)}</p>' for x in a['story'])}{facts(a)}{ask(a)}</div></section>
{f'<figure class="still" style="margin:0">{stage(a, up)}</figure>' if a['size'] else ''}
</main>"""
    ld = {'@context': 'https://schema.org', '@type': 'VisualArtwork', 'name': a['title'], 'creator': {'@type': 'Person', 'name': ARTIST}, 'artMedium': a['made'], 'image': f"{URL}photos/{a['photos'][0][1][0]}"}
    return page(f"{a['title']} by {ARTIST}, hushArts", f"{a['title']}. {a['made']}, {size(a)}, by {ARTIST}.", body, up, f"photos/{a['photos'][0][1][0]}", ld=ld)


def impressum():
    addr = SITE.get('impressum_address', '').strip()
    lines = '<br>'.join(E(x.strip()) for x in addr.split(',') if x.strip())
    return page('Impressum, hushArts', 'Legal notice for hushArts.', f'''<main class="text"><h1>Impressum</h1>
<p>{E(ARTIST)}<br>hushArts{'<br>' + lines if lines else ''}</p>
<h2>Contact</h2><p><a href="mailto:{MAIL}">{MAIL}</a></p>
<h2>Copyright</h2><p>All paintings and photos on this site are by {E(ARTIST)}. Please ask before using them.</p>
</main>''', '../', paint=False)


def privacy():
    return page('Privacy, hushArts', 'How hushArts handles your data.', f'''<main class="text"><h1>Privacy</h1>
<p>This site sets no cookies, uses no analytics and loads nothing from other companies. The fonts are served from this site.</p>
<h2>Hosting</h2><p>The site is hosted on GitHub Pages by GitHub, Inc. (USA). GitHub logs the IP address of visitors for security. The <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub privacy statement</a> explains how.</p>
<h2>When you write to us</h2><p>If you send an email or an Instagram message, your details are used only to answer you and to handle a purchase.</p>
<h2>Your rights</h2><p>You can ask to see, correct or delete the data held about you, and you can complain to a data protection authority. Write to <a href="mailto:{MAIL}">{MAIL}</a>.</p>
</main>''', '../', paint=False)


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
    for a in all_: print(f"  {a['title']}  {size(a) or 'NO SIZE'}  {a['kind'] or 'NO STYLE'}  {price(a)}  {len(a['photos'])} photo(s)")
