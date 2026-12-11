#!/usr/bin/env python3
"""Check events.json and rebuild the parts of index.html that come from it.

Usage (from the repo root):
  python3 tools/update_site.py            # check, then rewrite index.html
  python3 tools/update_site.py --check    # check only, change nothing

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
    return (f'<article class="ev{past}" data-id="{esc(e["id"])}"><div><h3>{esc(e["title"])}</h3><p>{esc(e["detail"])}</p>'
            f'<div class="meta">{tags}<span>{esc(e["venue"])}</span></div></div>{act}</article>')

def build(d, h):
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).date().isoformat()
    conf = [e for e in d['events'] if e['status'] != 'tbc']
    tbc = sorted([e for e in d['events'] if e['status'] == 'tbc'], key=lambda e: e['start'])
    tix = sum(1 for e in conf if safe(e.get('ticket')) and not e.get('soldOut'))
    stats = (f'<div><b>{len(conf)}</b>confirmed events</div><div><b>{len({e["city"] for e in conf})}</b>cities</div>'
             f'<div><b>{tix}</b>with ticket links</div><div><b>{sum(1 for e in conf if e.get("free"))}</b>free to watch</div>'
             f'<div><b>{sum(1 for e in conf if e.get("family"))}</b>for kids and family</div>')
    groups = []
    for day in sorted({dnum(e['start']) for e in conf}):
        items = [e for e in conf if dnum(e['start']) == day]
        name = DOW[datetime.date(2026, 12, day).weekday()]
        groups.append(f'<section class="group"><div class="dhead"><div class="dnum">{day}</div><div class="dname">{name}, Dec</div></div>'
                      f'<div>{"".join(ev_html(e, today) for e in items)}</div></section>')
    lst = ''.join(groups)
    tb = (f'<section class="group"><div></div><div>{"".join(ev_html({**e, "detail": f"{dnum(e['start'])} Dec. {e['detail']}"}, today) for e in tbc)}</div></section>'
          if tbc else '<p class="empty">Nothing waiting on confirmation right now.</p>')
    seed = json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    for name, body in (('stats', stats), ('list', lst), ('tbc', tb)):
        pat = re.compile(rf'(<!--static:{name}-->).*?(<!--/static:{name}-->)', re.S)
        if not pat.search(h): fail(f'index.html is missing the <!--static:{name}--> markers')
        h = pat.sub(lambda m: m.group(1) + body + m.group(2), h, count=1)
    if not h.lstrip().lower().startswith('<!doctype html>') or len(re.findall(r'<head[\s>]', h, re.I)) != 1 or h.lower().count('</html>') != 1:
        fail('index.html has extra wrapper markup (more than one <head> or </html>, or it does not start with <!DOCTYPE html>). Link previews break when this happens. Restore it from the last good commit')
    pat = re.compile(r'(<script type="application/json" id="seed">).*?(</script>)', re.S)
    if not pat.search(h): fail('index.html is missing the seed script')
    h = pat.sub(lambda m: m.group(1) + seed + m.group(2), h, count=1)
    back = json.loads(re.search(r'id="seed">(.*?)</script>', h, re.S).group(1).replace('<\\/', '</'))
    if back != d: fail('seed check failed after rebuilding index.html')
    return h, len(conf), len(tbc), tix

if __name__ == '__main__':
    d = load_events(); validate(d)
    d['events'].sort(key=lambda e: (e['status'] == 'tbc', e['start'], e.get('end') or e['start']))
    h, n, t, tix = build(d, open(IDX, encoding='utf-8').read())
    if '--check' in sys.argv:
        print(f'OK: {n} confirmed, {t} awaiting confirmation, {tix} with ticket links. Nothing changed.'); sys.exit(0)
    json.dump(d, open(EV, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); open(EV, 'a').write('\n')
    open(IDX, 'w', encoding='utf-8').write(h)
    print(f'OK: {n} confirmed, {t} awaiting confirmation, {tix} with ticket links. events.json and index.html updated.')
