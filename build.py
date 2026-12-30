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




def rewind_media(src_dir, out_dir):
    """Copies and optimizes private 2026 rewind photos & video without altering colors."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for p in sorted(src_dir.iterdir()):
        if p.name.startswith('.'):
            continue
        ext = p.suffix.lower()
        if ext in KINDS:
            im = ImageOps.exif_transpose(Image.open(p))
            icc = im.info.get('icc_profile')
            if im.mode not in ('RGB', 'L'):
                im = im.convert('RGB')
            im.thumbnail((1600, 1600), Image.LANCZOS)
            name_webp = f'{p.stem}.webp'
            im.save(out_dir / name_webp, quality=88, method=5, icc_profile=icc)
            sizes[p.stem] = (name_webp, *im.size)
        elif ext in ('.mp4', '.webm', '.mov'):
            shutil.copy2(p, out_dir / p.name)
            sizes[p.stem] = (p.name, None, None)
    return sizes


def rewind_2026():
    """Builds the private /appr/priyanka/2026-rewind/ page if rewind/ media exists."""
    src_dir = ROOT / 'rewind'
    if not src_dir.exists():
        return False
    route = 'appr/priyanka/2026-rewind'
    up = '../../../'
    media = rewind_media(src_dir, OUT / route / 'media')

    def img_tag(stem, alt, extra_cls=''):
        if stem not in media:
            return ''
        fn, w, h = media[stem]
        cls = f' class="{extra_cls}"' if extra_cls else ''
        return f'<img{cls} src="media/{fn}" width="{w}" height="{h}" alt="{E(alt)}" loading="lazy">'

    poster_attr = f' poster="media/{media["04-crepe-poster"][0]}"' if '04-crepe-poster' in media else ''
    video_fn = media.get('04-crepe', ('04-crepe.mp4', None, None))[0]
    prague_fn = media.get('05-prague', ('05-prague.webp', 960, 1280))[0]

    PRAGUE_LOOK = dict(stops=['#0c1024', '#181e3b', '#2b2b44', '#6b4e3d', '#c78c46', '#100c10'], accent='#f0be67', relief=0, stars=1)
    NORTH_LOOK = dict(stops=['#0c2417', '#1d5a2c', '#457d3a', '#8aa88b', '#2c4235', '#0d1412'], accent='#c6f07a', relief=0)

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>For Priyanka — 2026 Rewind</title>
<meta name="description" content="A private 2026 rewind for Priyanka, from Hamburg.">
<meta name="theme-color" content="#15171b">
<link rel="icon" href="{up}assets/icon.svg" type="image/svg+xml">
<link rel="preload" href="{up}assets/cormorant.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/style.css">
<link rel="stylesheet" href="{up}assets/rewind.css">
</head>
<body class="rw-page">
<canvas id="paint" aria-hidden="true"></canvas>
<header class="top">
<a class="brand" href="{up}" aria-label="hushArts home">{lotus('none')}<span><i>hush</i>Arts</span></a>
<nav><span class="rw-badge-top">Private Edition · 2026 → 2027</span><a href="{up}">Back to studio</a></nav>
</header>
<main>

<section class="rw-hero"{data(SKY, dim=.62, stars=1)}>
<div>
<p class="rw-eyebrow">December 2025 → December 2026 · Hamburg</p>
<h1><i>For Panda,</i> <b>at the end of 2026.</b></h1>
</div>
<div class="rw-hero-foot">
<p>You walked into this year freshly married, packed up an entire life in India, landed in a grey city called Hamburg, bought paintbrushes at a supermarket on a whim, and quietly turned the whole thing into home.</p>
<div class="rw-hero-actions">
<a class="button" href="#chapters">Read your 2026</a>
<a class="plain" href="#approved">Skip to the only photo you like</a>
</div>
</div>
</section>

<section class="rw-wrap rw-chapters" id="chapters"{data(NORTH_LOOK, dim=.48)}>
<div class="rw-inner">
<div class="rw-section-head">
<p class="rw-eyebrow">The Year You Built</p>
<h2><i>Not a highlight reel.</i> <b>Just the real stuff.</b></h2>
<p>If someone had told us a year ago what 2026 would look like, we probably would have laughed. Looking back from the last night of the year, here is what I actually saw you do.</p>
</div>
<div class="rw-chapter-list">
<article class="rw-chapter">
<div class="rw-num">01</div>
<div><h3>Landing in Hamburg</h3><span class="rw-when">May → Autumn 2026</span></div>
<div>
<p>Starting over in a new country is hard in a hundred small, unglamorous ways—different weather, different language, grey afternoons, unfamiliar streets. You didn&rsquo;t wait for Hamburg to feel easy before embracing it.</p>
<p>You figured out the U-Bahn platforms, turned our Niendorf apartment into an actual home (Wintergarten chill and all), and brought warmth into every corner of it. You made a strange city feel like ours.</p>
</div>
</article>
<article class="rw-chapter">
<div class="rw-num">02</div>
<div><h3>The Supermarket Brushes</h3><span class="rw-when">The hushArts Plot Twist</span></div>
<div>
<p>This is still my favorite thing that happened all year. You stopped forcing yourself to miss a job you didn&rsquo;t want back, walked into a Hamburg supermarket, picked up colours and brushes, and just started.</p>
<p>Watching you go from a plain white canvas to <em>Afterglow</em>, <em>Velvet Ember</em>, <em>Gilded Tide</em>, and <em>Emerald Veil</em>—learning blending, texture paste, palette knives, gold edges—and seeing that genuine, unhurried calm on your face while you work has been unreal. You didn&rsquo;t just pick up a hobby. You built <strong>hushArts</strong> from scratch.</p>
</div>
</article>
<article class="rw-chapter">
<div class="rw-num">03</div>
<div><h3>Growing, Quietly</h3><span class="rw-when">Every Ordinary Week</span></div>
<div>
<p>What I respect most about you isn&rsquo;t loud or showy. It&rsquo;s how steadily you keep growing as a person—curious about new things, willing to be a beginner again, and honest enough to know what you actually enjoy.</p>
<p>You hold your ground on the things that matter (including a deeply sensible, non-negotiable under-5 km daily walking limit and zero patience for scary cable cars), while staying endlessly kind, funny, and open to the world.</p>
</div>
</article>
<article class="rw-chapter">
<div class="rw-num">04</div>
<div><h3>The Detours</h3><span class="rw-when">Prague &amp; Garmisch</span></div>
<div>
<p>Night lights reflected on the river in Prague. Quiet snow around Eibsee and Riessersee in Garmisch-Partenkirchen. Warm cafés, chocolate-strawberry crepes, and finding the best plates of food wherever the train drops us.</p>
<p>You have a habit of making normal Tuesdays feel lighter and real trips feel completely unhurried.</p>
</div>
</article>
</div>
</div>
</section>

<section class="rw-wrap rw-archive" id="unapproved"{data(EMBER, dim=.44)}>
<div class="rw-inner">
<div class="rw-section-head">
<p class="rw-eyebrow">Strictly Against Your Editorial Guidelines</p>
<h2><i>The</i> <b>Unapproved Archive</b></h2>
<p>Before we get to the single photograph that actually passed your strict quality control, here are four unfiltered exhibits from 2026 that you would probably veto—and that I refuse to delete.</p>
</div>
<div class="rw-grid">
<article class="rw-card">
<button type="button" class="rw-media-frame rw-photo-btn" data-lb-src="media/{media.get('01-mask', ('01-mask.webp',))[0]}" data-lb-cap="Exhibit 01 — Full clay mask commitment. Zero camera shyness.">
<span class="rw-stamp">Unapproved · 01</span>
{img_tag('01-mask', 'Priyanka smiling warmly wearing a white clay face mask')}
</button>
<div class="rw-card-meta">
<div class="rw-card-tag">Skincare Mode · 100% Commitment</div>
<h3>The Clay Mask Diplomat</h3>
<p>Half a face of white clay mask, maroon t-shirt, and a full-wattage smile straight into the lens. Zero hesitation. Iconic behavior.</p>
</div>
</article>

<article class="rw-card">
<button type="button" class="rw-media-frame rw-photo-btn" data-lb-src="media/{media.get('02-ubahn', ('02-ubahn.webp',))[0]}" data-lb-cap="Exhibit 02 — Certified Hamburg U-Bahn commuter, caught completely off guard.">
<span class="rw-stamp">Unapproved · 02</span>
{img_tag('02-ubahn', 'Priyanka on a Hamburg U-Bahn platform wearing a navy bear sweatshirt')}
</button>
<div class="rw-card-meta">
<div class="rw-card-tag">Hamburg U-Bahn · Deep Focus</div>
<h3>Peak Commuter Energy</h3>
<p>Bear sweatshirt, serious platform concentration, completely unaware a photo is being taken. Officially a Hamburg local.</p>
</div>
</article>

<article class="rw-card">
<button type="button" class="rw-media-frame rw-photo-btn" data-lb-src="media/{media.get('03-smile', ('03-smile.webp',))[0]}" data-lb-cap="Exhibit 03 — The mischievous smile right before another brilliant idea.">
<span class="rw-stamp">Unapproved · 03</span>
{img_tag('03-smile', 'Priyanka making a playful cheeky smile in front of a colorful abstract painting')}
</button>
<div class="rw-card-meta">
<div class="rw-card-tag">Mischief Level · High</div>
<h3>The &ldquo;I Have an Idea&rdquo; Face</h3>
<p>That exact sideways grin right before you convince me we definitely need dessert, one more café stop, or another canvas.</p>
</div>
</article>

<article class="rw-card">
<div class="rw-media-frame">
<span class="rw-stamp">Unapproved · 04 (Video)</span>
<video id="rw-crepe-video" src="media/{video_fn}#t=0.1"{poster_attr} autoplay muted loop playsinline controls preload="metadata"></video>
</div>
<div class="rw-card-meta">
<div class="rw-card-tag">Café Footage · 10 Seconds</div>
<h3>Precision Crepe Operations</h3>
<p>Pink heart sweater, tiny avocado badge, surgical fork-and-knife technique on a chocolate-strawberry crepe—and that grin straight at the camera.</p>
<div class="rw-video-note">
<span>Plays muted by default</span>
<button type="button" class="rw-mini-btn" id="rw-mute-btn">Unmute video</button>
</div>
</div>
</article>
</div>
</div>
</section>

<section class="rw-wrap rw-approved" id="approved"{data(PRAGUE_LOOK, dim=.52, stars=1)}>
<div class="rw-stage">
<p class="rw-eyebrow">Exhibit 05 · Officially Certified</p>
<h2><i>Okay, okay.</i> <b>Here is the good one.</b></h2>
<p class="rw-lead">Out of all the photos we took this year, exactly <em>one</em> survived your quality audit. Tap below to unlock the only picture Priyanka officially approves of.</p>

<div class="rw-reveal-box" id="rw-reveal-box">
<div class="rw-reveal-media">
<span class="rw-seal">Approved by Priyanka ✓</span>
<img src="media/{prague_fn}" width="{media.get('05-prague', ('', 960, 1280))[1] or 960}" height="{media.get('05-prague', ('', 960, 1280))[2] or 1280}" alt="Priyanka smiling over her shoulder on a bridge at night in Prague overlooking the illuminated river">
<div class="rw-curtain">
<p>&ldquo;Please delete the other four and only use this one.&rdquo;</p>
<button type="button" class="button" id="rw-reveal-btn">Reveal the approved photo</button>
</div>
</div>
<div class="rw-approved-caption">
<p>Prague at night—cold air, golden bridge lights on the water, wrapped up in your scarf, turning back with that smile. Fine: I will admit it. This photo really is magic.</p>
<p class="rw-punchline">You say this is the only good picture out of the five. You&rsquo;re right that you look incredible here—and completely wrong about the first four. I&rsquo;m keeping all of them.</p>
<div class="rw-approved-bar">
<button type="button" class="rw-mini-btn" data-lb-src="media/{prague_fn}" data-lb-cap="Exhibit 05 — The one Priyanka actually likes. (Prague, 2026)">View full size</button>
<button type="button" class="rw-mini-btn" id="rw-hide-btn">Hide it again</button>
</div>
</div>
</div>
</div>
</section>

<section class="rw-wrap rw-next" id="next"{data(TIDE, dim=.5)}>
<div class="rw-inner">
<div class="rw-section-head">
<p class="rw-eyebrow">What Comes Next · 2027</p>
<h2><i>Here is what</i> <b>2027</b> <i>gets to bring</i></h2>
<p>No grand resolutions or pressure—just the things I&rsquo;m genuinely excited to watch unfold for you this year.</p>
</div>
<div class="rw-wishes">
<article class="rw-wish">
<h3>Your art on strangers&rsquo; walls</h3>
<p>Watching <strong>hushArts</strong> grow from four canvases in our apartment into real homes across Hamburg and beyond—and seeing people fall in love with the exact calm you paint into them.</p>
</article>
<article class="rw-wish">
<h3>Room to keep experimenting</h3>
<p>More mornings with paint on your hands, trying bold new textures, learning whatever catches your curiosity next, and growing into the version of yourself that feels most like <em>you</em>.</p>
</article>
<article class="rw-wish">
<h3>More quiet trains &amp; slow trips</h3>
<p>More snowy lakes, warm saunas, good spicy dinners, cozy cafés, and itineraries that strictly respect the under-5 km walking rule.</p>
</article>
<article class="rw-wish">
<h3>More ordinary Hamburg evenings</h3>
<p>Keeping our Niendorf home warm, cooking together, arguing about which photos are &ldquo;good,&rdquo; and laughing our way through year two.</p>
</article>
</div>

<div class="rw-letter">
<p>Priyanka,</p>
<p>Entering 2026, you took a leap across continents and built a whole new rhythm from the ground up. Somewhere between unpacking suitcases in Hamburg and picking up a palette knife for the first time, you found a quieter, braver, more creative groove—and it has been the biggest privilege watching you grow into it.</p>
<p>Whatever 2027 brings—new canvases, new skills, new places, or just quiet evenings at home—I&rsquo;m proud of who you are, and I&rsquo;m in your corner for all of it.</p>
<div class="rw-sign">
<strong>Happy New Year, Panda.</strong>
<span>— Soumen · Hamburg, 31 December 2026</span>
</div>
</div>
</div>
</section>

</main>
<footer><span>Made for Panda · Hamburg, December 2026</span><a href="{up}">hushArts home</a><a href="{IGURL}">Instagram</a></footer>

<div class="rw-lightbox" id="rw-lightbox" role="dialog" aria-modal="true" aria-label="Full size photo">
<button type="button" class="rw-lb-close" id="rw-lb-close">Close ×</button>
<figure><img id="rw-lb-img" src="" alt=""><figcaption id="rw-lb-cap"></figcaption></figure>
</div>

<script src="{up}assets/paint.js"></script><script src="{up}assets/site.js"></script>
<script>
{{
const box = document.getElementById('rw-reveal-box');
const revBtn = document.getElementById('rw-reveal-btn');
const hideBtn = document.getElementById('rw-hide-btn');
if (box && revBtn) {{
  revBtn.addEventListener('click', () => box.classList.add('open'));
}}
if (box && hideBtn) {{
  hideBtn.addEventListener('click', () => box.classList.remove('open'));
}}
const vid = document.getElementById('rw-crepe-video');
const muteBtn = document.getElementById('rw-mute-btn');
if (vid && muteBtn) {{
  const sync = () => {{ muteBtn.textContent = vid.muted ? 'Unmute video' : 'Mute video'; }};
  muteBtn.addEventListener('click', () => {{ vid.muted = !vid.muted; vid.play().catch(() => {{}}); sync(); }});
  vid.addEventListener('volumechange', sync);
}}
const lb = document.getElementById('rw-lightbox');
const lbImg = document.getElementById('rw-lb-img');
const lbCap = document.getElementById('rw-lb-cap');
const lbClose = document.getElementById('rw-lb-close');
const closeLb = () => {{ lb.classList.remove('open'); document.body.style.overflow = ''; }};
document.querySelectorAll('[data-lb-src]').forEach(el => {{
  el.addEventListener('click', () => {{
    lbImg.src = el.dataset.lbSrc;
    lbImg.alt = el.dataset.lbCap || '';
    lbCap.textContent = el.dataset.lbCap || '';
    lb.classList.add('open');
    document.body.style.overflow = 'hidden';
  }});
}});
lbClose?.addEventListener('click', closeLb);
lb?.addEventListener('click', e => {{ if (e.target === lb) closeLb(); }});
addEventListener('keydown', e => {{ if (e.key === 'Escape' && lb?.classList.contains('open')) closeLb(); }});
}}
</script>
</body>
</html>
"""
    write(f'{route}/index.html', html_doc)
    return True


if __name__ == '__main__':
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / 'assets', OUT / 'assets'); (OUT / 'photos').mkdir()
    (OUT / 'assets/icon.svg').write_text(LOTUS.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace('currentColor', '#1f2328').replace('FILL', '#f6f1e9').replace('viewBox="0 26 160 106"', 'viewBox="0 6 160 160"').replace('stroke-width="3.4"', 'stroke-width="5"'))
    all_ = paintings()
    write('index.html', home(all_))
    for a in all_: write(f"paintings/{a['slug']}/index.html", piece(a))
    write('impressum/index.html', impressum()); write('privacy/index.html', privacy())
    has_rewind = rewind_2026()
    pages = [''] + [f"paintings/{a['slug']}/" for a in all_]
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{URL}{p}</loc></url>' for p in pages) + '</urlset>\n')
    write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {URL}sitemap.xml\n')
    print(f'{len(all_)} painting(s) built:')
    for a in all_: print(f"  {a['title']}  {size(a) or 'NO SIZE'}  {a['kind'] or 'NO STYLE'}  {price(a)}  {len(a['photos'])} photo(s)")
    if has_rewind: print('  + private page: /appr/priyanka/2026-rewind/')
