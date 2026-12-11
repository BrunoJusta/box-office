import io, json, os, re, sys, datetime, urllib.parse, urllib.request
sys.path.insert(0, 'scripts')
import update as u

def show(title):
    print('\n=====', title)

page = u.get('https://www.ica-ip.pt/pt/downloads/box-office/').decode('utf-8', 'replace')
links = sorted(set(re.findall(r'[^"\']*rankings_\d{4}[^"\']*\.xlsx', page)))
show('ICA box-office links'); print(links)
import openpyxl
url = links[-1] if links[-1].startswith('http') else 'https://www.ica-ip.pt' + links[-1]
wb = openpyxl.load_workbook(io.BytesIO(u.get(url)), data_only=True)
for name in wb.sheetnames:
    rows = [r for r in wb[name].iter_rows(values_only=True) if any(c not in (None, '') for c in r)]
    show('SHEET %s (%d linhas)' % (name, len(rows)))
    for r in rows[:7]:
        print(' | '.join(str(c)[:28] for c in r[:14] if c not in (None, '')))
    isos = {}
    for r in rows:
        for c in r:
            if isinstance(c, str) and re.fullmatch(r'[A-Z]{2}(/[A-Z]{2})*', c.strip()):
                isos[c.strip()] = isos.get(c.strip(), 0) + 1
    if isos:
        print('ISO:', sorted(isos.items(), key=lambda x: -x[1])[:12])

show('ICA exibicao e distribuicao')
p2 = u.get('https://www.ica-ip.pt/pt/downloads/exibicao-e-distribuicao/').decode('utf-8', 'replace')
for href, text in re.findall(r'<a[^>]+href="([^"]+\.(?:xlsx|xls|pdf|csv))"[^>]*>(.*?)</a>', p2, re.S)[:80]:
    print(u.txt(text)[:110], '->', href[-90:])
xl = [h for h in re.findall(r'href="([^"]+\.xlsx)"', p2)]
for href in xl[:6]:
    try:
        full = href if href.startswith('http') else 'https://www.ica-ip.pt' + href
        data = u.get(full)
        w2 = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        show('XLSX %s (%d KB) folhas: %s' % (href[-70:], len(data) // 1024, w2.sheetnames[:20]))
        for name in w2.sheetnames[:6]:
            n = 0
            for r in w2[name].iter_rows(values_only=True):
                if any(c not in (None, '') for c in r):
                    print('  [%s] ' % name[:18] + ' | '.join(str(c)[:24] for c in r[:14] if c not in (None, '')))
                    n += 1
                    if n >= 6:
                        break
    except Exception as e:
        print('falhou', href[-60:], repr(e)[:120])

show('TMDB estreias em Portugal nas proximas duas semanas')
key = os.environ.get('TMDB_API_KEY', '')
if key:
    t = datetime.date.today()
    for types in ('3', '2|3'):
        r = u.tm_get('/discover/movie', key, region='PT', language='pt-PT', sort_by='popularity.desc', with_release_type=types, **{'release_date.gte': t.isoformat(), 'release_date.lte': (t + datetime.timedelta(days=14)).isoformat()})
        print('tipos', types, 'total', r.get('total_results'), 'paginas', r.get('total_pages'))
        for m in r.get('results', [])[:14]:
            print('  ', m.get('release_date'), '|', m.get('title'), '|', m.get('original_title'), '| pop', round(m.get('popularity', 0), 1), '| cartaz', bool(m.get('poster_path')))
    m = r.get('results', [{}])[0]
    if m.get('id'):
        d = u.tm_get('/movie/%d/release_dates' % m['id'], key)
        print('release_dates PT de', m.get('title'), [x for x in d.get('results', []) if x.get('iso_3166_1') == 'PT'])
else:
    print('sem chave')
