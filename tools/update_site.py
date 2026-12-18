#!/usr/bin/env python3
"""Check events.json and rebuild the parts of index.html that come from it.

Builds index.html, the city and kids pages (lagos/, abuja/, calabar/, uyo/, kids/)
and sitemap.xml from events.json.

Usage (from the repo root):
  python3 tools/update_site.py            # check, then rewrite index.html
  python3 tools/update_site.py --check    # check only, change nothing
  python3 tools/update_site.py --files    # list every file it writes (commit all of them)

It exits with an error and changes nothing if events.json is broken, if an
event is missing a field, or if the number of events drops by more than 5
compared with the last commit. Run it before every commit.
"""
import json, re, sys, subprocess, datetime, html

ROOT = __file__.rsplit('/tools/', 1)[0]
EV, IDX = f'{ROOT}/events.json', f'{ROOT}/index.html'
DOW = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
REQ = ['id', 'start', 'title', 'detail', 'venue', 'city', 'status']
DATE = re.compile(r'^2026-12-(0[1-9]|[12]\d|3[01])$')

def fail(msg):
    print('ERROR:', msg); sys.exit(1)

def load_events():
    try:
        raw = open(EV, encoding='utf-8').read()
    except OSError as e:
        fail(f'cannot read events.json: {e}')
    if len(raw) < 1000:
        fail(f'events.json is only {len(raw)} characters. It was probably overwritten with a placeholder. Restore it with: git checkout HEAD -- events.json')
    try:
        d = json.loads(raw)
    except json.JSONDecodeError as e:
        fail(f'events.json is not valid JSON: {e}')
    if not isinstance(d, dict) or not isinstance(d.get('events'), list):
        fail('events.json must be {"updated": "...", "events": [...]}')
    return d

def validate(d):
    errs, ids = [], set()
    for i, e in enumerate(d['events']):
        tag = e.get('id', f'#{i}')
        for k in REQ:
            if not isinstance(e.get(k), str) or not e[k].strip():
                errs.append(f'{tag}: missing "{k}"')
        if e.get('id') in ids: errs.append(f'{tag}: duplicate id')
        ids.add(e.get('id'))
        if e.get('status') not in ('confirmed', 'tbc'): errs.append(f'{tag}: status must be confirmed or tbc')
        for k in ('start', 'end'):
            if k in e and not DATE.match(str(e[k])): errs.append(f'{tag}: {k} must look like 2026-12-DD')
        if e.get('end') and e.get('start') and e['end'] < e['start']: errs.append(f'{tag}: end is before start')
        for k in ('ticket', 'info'):
            if k in e and not str(e[k]).startswith('https://'): errs.append(f'{tag}: {k} must start with https://')
        for k, v in e.items():
            if isinstance(v, str) and '—' in v: errs.append(f'{tag}: em dash in {k}')
    if not DATE.match(str(d.get('updated', ''))): errs.append('"updated" must look like 2026-12-DD')
    try:
        prev = json.loads(subprocess.run(['git', '-C', ROOT, 'show', 'HEAD:events.json'], capture_output=True, text=True).stdout)
        before, now = len(prev['events']), len(d['events'])
        if now < before - 5:
            errs.append(f'event count dropped from {before} to {now}. Events should only be removed one at a time on purpose')
    except Exception:
        pass
    if errs: fail('\n  ' + '\n  '.join(errs))

esc = lambda s: html.escape(str(s), quote=True)
safe = lambda u: u if isinstance(u, str) and u.startswith('https://') else ''
dnum = lambda s: int(s[8:10])

# The live address. Change this one line if the site moves (for example to raenest.com/december).
BASE = 'https://raenest-december.pages.dev'

# Extra pages built from index.html, each showing a slice of the calendar.
# {n} is replaced with the number of confirmed events on that page.
PAGES = [
    dict(slug='lagos', city='Lagos', crumb='Lagos',
         title='Lagos Events December 2026: Concerts, Parties and Detty December Calendar | Raenest',
         desc='{n} confirmed concerts, raves, beach parties, carol services and family events in Lagos this December 2026, with ticket links. Updated daily.',
         h1='Lagos in December',
         lede='Every confirmed Detty December concert, rave, beach party and family day in Lagos, from Victoria Island and Lekki to the mainland, with ticket links where they exist. We check for new events every day.'),
    dict(slug='abuja', city='Abuja', crumb='Abuja',
         title='Abuja Events December 2026: Concerts, Christmas and New Year Calendar | Raenest',
         desc='{n} confirmed concerts, Christmas events, family days and New Year parties in Abuja this December 2026, with ticket links. Updated daily.',
         h1='Abuja in December',
         lede='Every confirmed concert, Christmas village, family day and New Year party in Abuja this December, with ticket links where they exist. We check for new events every day.'),
    dict(slug='calabar', city='Calabar', crumb='Calabar',
         title='Carnival Calabar 2026: Dates, Parade and December Events in Calabar | Raenest',
         desc='Carnival Calabar 2026 dates, from the dry runs to the main parade, bikers carnival and street party, plus {n} confirmed December events in Calabar. Updated daily.',
         h1='Calabar in December',
         lede='Carnival Calabar dates and every confirmed December event in Calabar, from the dry runs and junior carnival to the parade of the bands and the street party. Most carnival events are free to watch.'),
    dict(slug='uyo', city='Uyo', crumb='Uyo',
         title='Uyo and Akwa Ibom Events December 2026: Christmas Calendar | Raenest',
         desc='{n} confirmed Christmas concerts, carols, family events and parties in Uyo and Akwa Ibom this December 2026. Updated daily.',
         h1='Uyo in December',
         lede='Every confirmed December event in Uyo and Akwa Ibom, from Ibom Christmas Unplugged to carol festivals and family parties. We check for new events every day.'),
    dict(slug='kids', fam=True, crumb='Kids and family',
         title='Kids and Family Christmas Events in Nigeria, December 2026 | Raenest',
         desc='{n} Christmas villages, Santa grottos, funfairs, carol concerts and family fun days in Lagos, Abuja and across Nigeria this December 2026. Updated daily.',
         h1='Kids and family in December',
         lede='Christmas villages, Santa grottos, funfairs, carol concerts and family fun days across Nigeria this December, with ticket links where they exist. We check for new events every day.'),
]
MAIN = dict(slug='', crumb='')

def in_page(e, page):
    return (not page.get('city') or e['city'] == page['city']) and (not page.get('fam') or e.get('family'))

def page_url(page):
    return f'{BASE}/{page["slug"]}/' if page['slug'] else f'{BASE}/'

def ev_html(e, today):
    url = safe(e.get('ticket')); info = safe(e.get('info'))
    det = f'<br><a href="{esc(info)}" target="_blank" rel="noopener">Event details</a>' if info else ''
    if e.get('soldOut'):
        act = '<span class="note"><b>Sold out</b>' + (f'<br><a href="{esc(url)}" target="_blank" rel="noopener">Ticket page</a>' if url else '') + '</span>'
    elif url:
        act = f'<a class="cta" href="{esc(url)}" target="_blank" rel="noopener">Get tickets</a>'
    elif e.get('free'):
        act = f'<span class="note">Free, no ticket needed{det}</span>'
    else:
        act = f'<span class="note">{esc(e.get("ticketNote") or ("No ticket link yet" if info else "Tickets not out yet"))}{det}</span>'
    past = ' past' if (e.get('end') or e['start']) < today else ''
    rng = f'{dnum(e["start"])}–{dnum(e["end"])} Dec' if e.get('end') and e['end'] != e['start'] else ''
    tags = f'<span class="tag">{esc(e["city"])}</span>' + ('<span class="tag free">Free</span>' if e.get('free') else '') \
        + ('<span class="tag fam">Kids &amp; family</span>' if e.get('family') else '') + (f'<span class="tag run">{esc(rng)}</span>' if rng else '')
    return (f'<article class="ev{past}" id="ev-{esc(e["id"])}" data-id="{esc(e["id"])}"><div><h3>{esc(e["title"])}</h3><p>{esc(e["detail"])}</p>'
            f'<div class="meta">{tags}<span>{esc(e["venue"])}</span></div></div>{act}</article>')

TBA = re.compile(r'to be announced|tbc|shared with ticket|details on ticket', re.I)

def event_ld(d, events, page, today):
    """Schema.org markup for the page, written into the HTML so search engines see it without running JavaScript."""
    url = page_url(page)
    items = []
    for e in events:
        if (e.get('end') or e['start']) < today or TBA.search(e['venue']):
            continue
        o = {'@type': 'Event', 'name': e['title'], 'description': e['detail'], 'url': f'{url}#ev-{e["id"]}',
             'startDate': e['start'], 'endDate': e.get('end') or e['start'],
             'eventStatus': 'https://schema.org/EventScheduled',
             'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
             'location': {'@type': 'Place', 'name': e['venue'],
                          'address': {'@type': 'PostalAddress', 'streetAddress': e['venue'], 'addressLocality': e['city'], 'addressCountry': 'NG'}},
             'image': [f'{BASE}/og.png']}
        if e.get('free'):
            o['isAccessibleForFree'] = True
            o['offers'] = {'@type': 'Offer', 'price': 0, 'priceCurrency': 'NGN', 'availability': 'https://schema.org/InStock', 'url': safe(e.get('ticket')) or safe(e.get('info')) or o['url']}
        elif safe(e.get('ticket')):
            o['offers'] = {'@type': 'Offer', 'url': safe(e['ticket']),
                           'availability': 'https://schema.org/SoldOut' if e.get('soldOut') else 'https://schema.org/InStock'}
        items.append(o)
    graph = [{'@type': 'WebPage', '@id': f'{url}#webpage', 'url': url, 'isPartOf': {'@id': f'{BASE}/#website'},
              'dateModified': d['updated'], 'inLanguage': 'en-NG'},
             {'@type': 'ItemList', 'name': 'December 2026 events', 'numberOfItems': len(items),
              'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'item': o} for i, o in enumerate(items)]}]
    return json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

def sub(h, pat, fn, what, flags=re.S):
    rx = re.compile(pat, flags)
    if not rx.search(h): fail(f'index.html is missing {what}')
    return rx.sub(fn, h, count=1)

def hubs(page):
    out = [('/', 'All of Nigeria', not page['slug'])] + [(f'/{p["slug"]}/', p['crumb'], p['slug'] == page['slug']) for p in PAGES]
    return ''.join(f'<li><a class="chip" href="{u}"{" aria-current=\"page\"" if cur else ""}>{esc(t)}</a></li>' for u, t, cur in out)

def head_for(h, d, page, n):
    """Rewrite the head and hero of the main page for one of the extra pages."""
    url = page_url(page); title = page['title']; desc = page['desc'].format(n=n)
    h = sub(h, r'<title>.*?</title>', lambda m: f'<title>{esc(title)}</title>', 'the <title>')
    for attr, key, val in (('name', 'description', desc), ('property', 'og:url', url), ('property', 'og:title', title),
                           ('property', 'og:description', desc), ('name', 'twitter:title', title), ('name', 'twitter:description', desc)):
        h = sub(h, rf'<meta {attr}="{re.escape(key)}" content="[^"]*">', lambda m, a=attr, k=key, v=val: f'<meta {a}="{k}" content="{esc(v)}">', f'the {key} tag')
    h = sub(h, r'<link rel="canonical" href="[^"]*">', lambda m: f'<link rel="canonical" href="{url}">', 'the canonical link')
    # site-wide markup without the FAQ (it belongs to the main page), plus breadcrumbs
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    if not m: fail('index.html is missing the site schema')
    g = json.loads(m.group(1))
    g['@graph'] = [x for x in g['@graph'] if x.get('@type') != 'FAQPage'] + [{'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'December in Nigeria', 'item': f'{BASE}/'},
        {'@type': 'ListItem', 'position': 2, 'name': page['crumb'], 'item': url}]}]
    h = h[:m.start(1)] + json.dumps(g, ensure_ascii=False, separators=(',', ':')) + h[m.end(1):]
    h = sub(h, r'<h1>.*?</h1>', lambda m: f'<p class="crumb"><a href="/">December in Nigeria</a> / {esc(page["crumb"])}</p><h1>{esc(page["h1"])}</h1>', 'the <h1>')
    h = sub(h, r'<p class="lede">.*?</p>', lambda m: f'<p class="lede">{esc(page["lede"])}</p>', 'the lede')
    h = sub(h, r'const PAGE=\{\};', lambda m: 'const PAGE=' + json.dumps({k: page[k] for k in ('city', 'fam') if k in page}) + ';', 'the PAGE setting')
    if page.get('city'):
        h = sub(h, r'data-city="All" aria-pressed="true"', lambda m: 'data-city="All" aria-pressed="false"', 'the All cities chip')
    if page.get('fam'):
        h = sub(h, r'id="famBtn" aria-pressed="false"', lambda m: 'id="famBtn" aria-pressed="true"', 'the Kids chip')
    return h

def build(d, h, page=MAIN):
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).date().isoformat()
    conf = [e for e in d['events'] if e['status'] != 'tbc' and in_page(e, page)]
    tbc = sorted([e for e in d['events'] if e['status'] == 'tbc' and in_page(e, page)], key=lambda e: e['start'])
    tix = sum(1 for e in conf if safe(e.get('ticket')) and not e.get('soldOut'))
    nc = len({e['city'] for e in conf})
    stats = (f'<div><b>{len(conf)}</b>confirmed events</div>'
             + ('' if page.get('city') else f'<div><b>{nc}</b>{"city" if nc == 1 else "cities"}</div>')
             + f'<div><b>{tix}</b>with ticket links</div><div><b>{sum(1 for e in conf if e.get("free"))}</b>free to watch</div>'
             + ('' if page.get('fam') else f'<div><b>{sum(1 for e in conf if e.get("family"))}</b>for kids and family</div>'))
    groups = []
    for day in sorted({dnum(e['start']) for e in conf}):
        items = [e for e in conf if dnum(e['start']) == day]
        dt = datetime.date(2026, 12, day)
        groups.append(f'<section class="group"><h2 class="dhead"><span class="dnum" aria-hidden="true">{day}</span>'
                      f'<span class="dname" aria-hidden="true">{DOW[dt.weekday()]}, Dec</span><span class="vh">{dt.strftime("%A")} {day} December</span></h2>'
                      f'<div>{"".join(ev_html(e, today) for e in items)}</div></section>')
    lst = ''.join(groups) or '<p class="empty">No confirmed events here yet. We check for new ones every day.</p>'
    tb = (f'<section class="group"><div></div><div>{"".join(ev_html({**e, "detail": f"{dnum(e['start'])} Dec. {e['detail']}"}, today) for e in tbc)}</div></section>'
          if tbc else '<p class="empty">Nothing waiting on confirmation right now.</p>')
    seed = json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    if page['slug']:
        h = head_for(h, d, page, len(conf))
    for name, body in (('stats', stats), ('list', lst), ('tbc', tb), ('hubs', hubs(page))):
        h = sub(h, rf'(<!--static:{name}-->).*?(<!--/static:{name}-->)', lambda m: m.group(1) + body + m.group(2), f'the <!--static:{name}--> markers')
    if not h.lstrip().lower().startswith('<!doctype html>') or len(re.findall(r'<head[\s>]', h, re.I)) != 1 or h.lower().count('</html>') != 1:
        fail('index.html has extra wrapper markup (more than one <head> or </html>, or it does not start with <!DOCTYPE html>). Link previews break when this happens. Restore it from the last good commit')
    upd = datetime.date.fromisoformat(d['updated'])
    h = sub(h, r'<p id="updated">.*?</p>', lambda m: f'<p id="updated">Last checked for new events on {upd.day} {upd.strftime("%B %Y")}.</p>', 'the updated line')
    h = sub(h, r'(<script type="application/ld\+json" id="evld">).*?(</script>)', lambda m: m.group(1) + event_ld(d, conf, page, today) + m.group(2), 'the evld script')
    h = sub(h, r'(<script type="application/json" id="seed">).*?(</script>)', lambda m: m.group(1) + seed + m.group(2), 'the seed script')
    back = json.loads(re.search(r'id="seed">(.*?)</script>', h, re.S).group(1).replace('<\\/', '</'))
    if back != d: fail('seed check failed after rebuilding the page')
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', h, re.S):
        try: json.loads(m.group(1).replace('<\\/', '</'))
        except json.JSONDecodeError as ex: fail(f'schema markup on /{page["slug"]} is not valid JSON: {ex}')
    return h, len(conf), len(tbc), tix

def sitemap(d):
    urls = [page_url(MAIN)] + [page_url(p) for p in PAGES]
    body = ''.join(f'<url><loc>{u}</loc><lastmod>{d["updated"]}</lastmod><changefreq>daily</changefreq></url>' for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n'

# Every file this script writes. The daily commit must include all of them:
#   git add $(python3 tools/update_site.py --files)
OUTPUTS = ['events.json', 'index.html', 'sitemap.xml'] + [f'{p["slug"]}/index.html' for p in PAGES]

if __name__ == '__main__':
    if '--files' in sys.argv:
        print(' '.join(OUTPUTS)); sys.exit(0)
    d = load_events(); validate(d)
    d['events'].sort(key=lambda e: (e['status'] == 'tbc', e['start'], e.get('end') or e['start']))
    tpl = open(IDX, encoding='utf-8').read()
    h, n, t, tix = build(d, tpl)
    extra = {f'{p["slug"]}/index.html': build(d, h, p)[0] for p in PAGES}
    if '--check' in sys.argv:
        print(f'OK: {n} confirmed, {t} awaiting confirmation, {tix} with ticket links. Nothing changed.'); sys.exit(0)
    json.dump(d, open(EV, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); open(EV, 'a').write('\n')
    open(IDX, 'w', encoding='utf-8').write(h)
    for rel, body in extra.items():
        import os; os.makedirs(f'{ROOT}/{rel.rsplit("/", 1)[0]}', exist_ok=True)
        open(f'{ROOT}/{rel}', 'w', encoding='utf-8').write(body)
    open(f'{ROOT}/sitemap.xml', 'w', encoding='utf-8').write(sitemap(d))
    print(f'OK: {n} confirmed, {t} awaiting confirmation, {tix} with ticket links. {", ".join(OUTPUTS)} updated.')
