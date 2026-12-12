"""Atualiza films.csv e market.csv a partir das fontes publicas.

Fontes:
  EUA e Mundo  the-numbers.com (fim de semana, ano, mundial)
  Portugal     ficheiro de rankings do ICA (ica-ip.pt), descoberto na pagina de downloads

Regras:
  - o titulo mostrado e o original (ingles quando existe); filmes portugueses ficam em portugues
  - nunca se inventam valores: o que a fonte nao traz fica vazio
  - cada fonte e independente: se uma falhar, as outras atualizam na mesma
  - titles.json guarda as correspondencias de titulos e pode ser corrigido a mao
"""
import calendar
import csv, datetime, difflib, html, io, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
MON = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}
MONTHS = {m: i + 1 for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'])}
TOP = 50
MESES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
ENGLISH = {'US', 'GB', 'IE', 'CA', 'AU', 'NZ'}
FH = ['id', 'country', 'period', 'period_label', 'title', 'gross', 'admissions', 'adm_est', 'cum_gross', 'cum_admissions', 'change_pct', 'release', 'distributor', 'film', 'alt', 'view']
MH = ['id', 'country', 'period', 'period_label', 'gross', 'admissions', 'adm_est', 'view']
log = []


def say(*a):
    s = ' '.join(str(x) for x in a)
    log.append(s)
    print(s)


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()


def slug(s):
    s = unicodedata.normalize('NFD', str(s))
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def clean(s):
    s = re.sub(r'\s+', ' ', str(s or '')).strip().replace('’', "'").replace('‘', "'")
    return s.replace(';', ',').replace('"', "'").replace('—', '-')


def txt(s):
    return clean(html.unescape(re.sub(r'<[^>]+>', ' ', s)))


def num(s):
    s = re.sub(r'[^0-9.\-]', '', str(s or ''))
    return float(s) if s not in ('', '-', '.') else None


def tables(page):
    out = []
    for t in re.findall(r'<table.*?</table>', page, re.S):
        out.append([[txt(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)] for r in re.findall(r'<tr.*?</tr>', t, re.S)])
    return out


def span(a, b):
    """Rotulo de um intervalo de datas, por exemplo 3 a 6 dez 2026."""
    if a.month == b.month:
        return '%d a %d %s %d' % (a.day, b.day, MES[b.month - 1], b.year)
    return '%d %s a %d %s %d' % (a.day, MES[a.month - 1], b.day, MES[b.month - 1], b.year)


def when(label):
    """Chave de ordenacao de um rotulo: o fim do periodo."""
    y = re.search(r'(20\d\d)', label)
    y = int(y.group(1)) if y else 0
    found = [(m.start(), i + 1) for i, k in enumerate(MES) for m in re.finditer(r'\b%s\b' % k, label)]
    if not found:
        return (y, 12, 31)
    pos, mo = max(found)
    d = re.findall(r'(\d{1,2}) *$', label[:pos])
    return (y, mo, int(d[0]) if d else 31)


def view(c, p, lab):
    return slug(c + ' ' + p + ' ' + lab)


def key_us(t):
    k = slug(re.sub(r'\(\d{4}\)', '', t))
    return re.sub(r'^(disney-s-|the-)', '', k)


class Store:
    def __init__(self):
        # films.csv e market.csv tem o ano mais recente; os anos anteriores ficam em films-AAAA.csv e market-AAAA.csv
        self.films, self.market = [], []
        for name, rows in (('films', self.films), ('market', self.market)):
            for f in [name + '.csv'] + sorted(x for x in os.listdir(ROOT) if re.fullmatch(name + r'-20\d\d\.csv', x)):
                if os.path.exists(os.path.join(ROOT, f)):
                    rows += list(csv.DictReader(open(os.path.join(ROOT, f), encoding='utf-8'), delimiter=';'))
        for i, r in enumerate(self.films, 1):
            r['id'] = 'f%03d' % i
        for i, r in enumerate(self.market, 1):
            r['id'] = 'm%02d' % i
        self.n = max([int(r['id'][1:]) for r in self.films] + [0])
        self.m = max([int(re.sub(r'\D', '', r['id']) or 0) for r in self.market] + [0])
        tp = os.path.join(ROOT, 'titles.json')
        self.titles = json.load(open(tp, encoding='utf-8')) if os.path.exists(tp) else {}
        # o que ja se sabe de cada filme, pelo titulo mostrado
        self.known = {}
        self.usmeta = {}
        for r in self.films:
            pt = r['country'] == 'PT'
            k = self.known.setdefault(r['title'], dict(film=r['film'], alt=r['alt'], release='', distributor=''))
            for f in ('alt', 'release', 'distributor'):
                if not k[f] and r[f] and (pt or f == 'alt'):
                    k[f] = r[f]
        # correspondencias de titulos portugueses ja usadas na pagina
        for r in self.films:
            if r['country'] == 'PT':
                e = dict(title=r['title'], film=r['film'], pt=r['alt'] or r['title'])
                if not r['alt']:
                    e['auto'] = 'pt'
                self.titles.setdefault(slug(r['alt'] or r['title']), e)

    def fulltitle(self, title):
        """A fonte corta os titulos compridos: devolve o titulo completo ja conhecido, se houver."""
        if title.endswith('…') or title.endswith('...'):
            pre = title.rstrip('.…').strip()
            fullt = sorted(t for t in self.known if t.startswith(pre) and not t.endswith('…') and not t.endswith('...'))
            if fullt:
                return fullt[0]
        return title

    def us_index(self):
        ix = {}
        for r in self.films:
            if r['country'] in ('US', 'WW'):
                ix.setdefault(key_us(r['title']), r)
        return ix

    def drop(self, test):
        self.films = [r for r in self.films if not test(r)]

    def drop_market(self, test):
        self.market = [r for r in self.market if not test(r)]

    def add(self, c, p, lab, title, gross='', adm='', est=0, cg='', ca='', chg='', rel='', dist='', film='', alt=''):
        title = self.fulltitle(title)
        k = self.known.get(title, {})
        self.n += 1
        f = lambda v: '' if v is None or v == '' else str(int(round(v))) if isinstance(v, float) else str(v)
        meta = k if c == 'PT' else self.usmeta.get(title, {})
        row = dict(id='f%03d' % self.n, country=c, period=p, period_label=lab, title=title, gross=f(gross), admissions=f(adm), adm_est=str(est),
                   cum_gross=f(cg), cum_admissions=f(ca), change_pct='' if chg in ('', None) else str(chg), release=rel or meta.get('release', ''),
                   distributor=dist or meta.get('distributor', ''), film=film or k.get('film') or slug(title), alt=alt if alt else k.get('alt', ''), view=view(c, p, lab))
        if row['alt'] == row['title']:
            row['alt'] = ''
        self.films.append(row)
        self.known.setdefault(title, dict(film=row['film'], alt=row['alt'], release=row['release'] if c == 'PT' else '', distributor=row['distributor'] if c == 'PT' else ''))
        return row

    def add_market(self, c, p, lab, gross, adm, est):
        v = view(c, p, lab)
        self.drop_market(lambda r: r['view'] == v)
        self.m += 1
        f = lambda x: '' if x is None else str(int(round(x)))
        self.market.append(dict(id='m%02d' % self.m, country=c, period=p, period_label=lab, gross=f(gross), admissions=f(adm), adm_est=str(est), view=v))

    def save(self):
        co = {'PT': 0, 'US': 1, 'WW': 2}
        po = {'week': 0, 'fullweek': 1, 'month': 2, 'year': 3}
        order = {}
        for i, r in enumerate(self.films):
            order.setdefault(r['view'], i)

        def k(r):
            y, m, d = when(r['period_label'])
            return (co.get(r['country'], 9), po.get(r['period'], 9), -y, -m, -d)
        # a mesma linha lida duas vezes (semana que atravessa dois anos, ficheiro lido duas vezes): fica a ultima
        last = {}
        for i, r in enumerate(self.films):
            last[(r['view'], r['title'], r['release'])] = i
        self.films = [r for i, r in enumerate(self.films) if last[(r['view'], r['title'], r['release'])] == i]
        self.films = [r for _, r in sorted(enumerate(self.films), key=lambda x: (k(x[1]), x[0]))]
        self.market = [r for _, r in sorted(enumerate(self.market), key=lambda x: (k(x[1]), x[0]))]
        years = sorted({when(r['period_label'])[0] for r in self.films if when(r['period_label'])[0]}, reverse=True)
        for name, rows, head, pat in (('films', self.films, FH, 'f%03d'), ('market', self.market, MH, 'm%02d')):
            for y in years:
                part = [dict(r) for r in rows if when(r['period_label'])[0] == y or (y == years[0] and not when(r['period_label'])[0])]
                for i, r in enumerate(part, 1):
                    r['id'] = pat % i
                with open(os.path.join(ROOT, name + ('.csv' if y == years[0] else '-%d.csv' % y)), 'w', newline='', encoding='utf-8') as f:
                    w = csv.DictWriter(f, fieldnames=head, delimiter=';', quoting=csv.QUOTE_NONE, escapechar='\\')
                    w.writeheader()
                    w.writerows(part)
        with open(os.path.join(ROOT, 'years.json'), 'w', encoding='utf-8') as f:
            json.dump(years, f)
            f.write('\n')
        with open(os.path.join(ROOT, 'titles.json'), 'w', encoding='utf-8') as f:
            json.dump(self.titles, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')


# ---------------------------------------------------------------- EUA

def fridays(year, today):
    d = datetime.date(year, 1, 1)
    d += datetime.timedelta(days=(4 - d.weekday()) % 7)
    while d <= today and d.year == year:
        yield d
        d += datetime.timedelta(days=7)


def chart(cache, kind, fri, today):
    """Tabela de um fim de semana (sex a dom) ou de uma semana (sex a qui) dos EUA, com cache em data/us_charts.json."""
    last = fri + datetime.timedelta(days=2 if kind == 'weekend' else 6)
    if last >= today:
        return None
    k = kind + '/' + fri.isoformat()
    if k in cache and (today - last).days > 10:
        return cache[k]
    try:
        page = get('https://www.the-numbers.com/box-office-chart/%s/%04d/%02d/%02d' % (kind, fri.year, fri.month, fri.day)).decode('utf-8', 'replace')
        time.sleep(0.4)
        m = re.search(r'Box Office Chart for ([A-Z][a-z]+) (\d{1,2}), (\d{4})', txt(re.search(r'<title>(.*?)</title>', page, re.S).group(1)))
        if not m or datetime.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2))) != fri:
            return cache.get(k)
        t = [x for x in tables(page) if x and 'Title' in x[0] and 'Total Gross' in x[0]][0]
        h = t[0]
        rows = []
        for r in t[1:]:
            if len(r) == len(h) and num(r[h.index('Gross')]):
                ch = num(r[h.index('Weekly Change')])
                rows.append([r[h.index('Title')], int(num(r[h.index('Gross')])), '' if ch is None else int(ch), int(num(r[h.index('Total Gross')]) or 0)])
        rep = [num(c) for r in t if 'Reporting' in ' '.join(r) for c in r]
        rep = [x for x in rep if x and x > 100000]
        if len(rows) < 5:
            return cache.get(k)
        cache[k] = dict(rows=rows, total=int(rep[0]) if rep else sum(r[1] for r in rows))
    except Exception as e:
        say('  EUA', k, 'falhou:', repr(e)[:100])
    return cache.get(k)


def us(st, today, year=None):
    year = year or (today - datetime.timedelta(days=3)).year
    cp = os.path.join(ROOT, 'data', 'us_charts.json')
    cache = json.load(open(cp, encoding='utf-8')) if os.path.exists(cp) else {}
    price = ticket_price(st)
    ends, months, mtot, ytot = [], {}, {}, 0
    wk, full = [], []
    for fri in fridays(year, today):
        we = chart(cache, 'weekend', fri, today)
        wy = chart(cache, 'weekly', fri, today)
        if we:
            wk.append((fri, we))
        if wy:
            full.append((fri, wy))
            mid = fri + datetime.timedelta(days=3)
            mk = (mid.year, mid.month)
            mtot[mk] = mtot.get(mk, 0) + wy['total']
            ytot += wy['total']
            for t, g, ch, cg in wy['rows']:
                months.setdefault(mk, {})
                months[mk][t] = months[mk].get(t, 0) + g
        elif we:
            ytot += we['total']
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    json.dump(cache, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    if len(wk) < 1:
        raise ValueError('sem fins de semana dos EUA')
    st.drop(lambda r: r['country'] == 'US' and r['period'] in ('week', 'fullweek', 'month') and when(r['period_label'])[0] == year)
    st.drop_market(lambda r: r['country'] == 'US' and r['period'] in ('week', 'fullweek', 'month') and when(r['period_label'])[0] == year)
    for fri, we in wk:
        sun = fri + datetime.timedelta(days=2)
        lab = span(fri, sun)
        for t, g, ch, cg in we['rows'][:TOP]:
            st.add('US', 'week', lab, t, g, g / price, 1, cg or '', cg / price if cg else '', ch)
        st.add_market('US', 'week', lab, we['total'], we['total'] / price, 1)
    for fri, wy in full:
        lab = span(fri, fri + datetime.timedelta(days=6))
        for t, g, ch, cg in wy['rows'][:TOP]:
            st.add('US', 'fullweek', lab, t, g, g / price, 1, cg or '', cg / price if cg else '', ch)
        st.add_market('US', 'fullweek', lab, wy['total'], wy['total'] / price, 1)
    for (y, mo), films in months.items():
        lab = '%s %d' % (MES[mo - 1], y)
        for t, g in sorted(films.items(), key=lambda x: -x[1])[:TOP]:
            st.add('US', 'month', lab, t, g, g / price, 1)
        st.add_market('US', 'month', lab, mtot[(y, mo)], mtot[(y, mo)] / price, 1)
    upto = wk[-1][0] + datetime.timedelta(days=2)
    say('EUA:', len(wk), 'fins de semana,', len(full), 'semanas completas,', len(months), 'meses (soma das semanas de sexta a quinta), ultimo', span(wk[-1][0], upto))
    return upto, ytot


def ticket_price(st):
    for r in st.films:
        if r['country'] == 'US' and r['period'] == 'year' and r['gross'] and r['admissions']:
            return int(r['gross']) / int(r['admissions'])
    return 11.96


def us_year_fetch(st, y, need=20):
    """Le o top anual dos EUA e guarda estreia e distribuidor de cada filme para as outras vistas."""
    page = get('https://www.the-numbers.com/market/%d/top-grossing-movies' % y).decode('utf-8', 'replace')
    t = [x for x in tables(page) if x and 'Movie' in x[0] and 'Tickets Sold' in x[0]][0]
    h = t[0]
    gi = [i for i, c in enumerate(h) if 'Gross' in c][0]
    out = []
    for r in t[1:]:
        if len(r) != len(h) or not num(r[gi]):
            continue
        rel = ''
        m = re.match(r'([A-Z][a-z]{2}) (\d{1,2}), (\d{4})', r[h.index('Release Date')])
        if m:
            rel = datetime.date(int(m.group(3)), MON[m.group(1)], int(m.group(2))).isoformat()
        dist = r[h.index('Distributor')]
        dist = '' if dist.endswith('…') or dist.endswith('...') else dist
        out.append(dict(title=r[h.index('Movie')], gross=num(r[gi]), tickets=num(r[h.index('Tickets Sold')]), release=rel, distributor=dist))
    if len(out) < need:
        raise ValueError('tabela anual com poucas linhas')
    for o in out:
        st.usmeta[st.fulltitle(o['title'])] = dict(release=o['release'], distributor=o['distributor'])
    return out


def us_year(st, upto, ytot=0, rows=None):
    y = upto.year
    rows = rows or us_year_fetch(st, y)
    lab = '%d até %d %s' % (y, upto.day, MES[upto.month - 1])
    st.drop(lambda r: r['country'] == 'US' and r['period'] == 'year' and str(y) in r['period_label'])
    st.drop(lambda r: r['country'] == 'US' and r['period'] == 'year' and str(y) in r['period_label'])
    for o in rows:
        st.add('US', 'year', lab, o['title'], o['gross'], o['tickets'], 1, rel=o['release'], dist=o['distributor'])
    # total anual de todas as salas: soma das semanas completas mais o ultimo fim de semana
    st.drop_market(lambda r: r['country'] == 'US' and r['period'] == 'year' and str(y) in r['period_label'])
    st.add_market('US', 'year', lab, ytot or None, ytot / ticket_price(st) if ytot else None, 1)
    say('EUA ano:', lab, len(rows), 'filmes')


def world(st, upto, need=20):
    y = upto.year
    page = get('https://www.the-numbers.com/box-office-records/worldwide/all-movies/cumulative/released-in-%d' % y).decode('utf-8', 'replace')
    t = [x for x in tables(page) if x and 'Movie' in x[0] and 'Worldwide Box Office' in x[0]][0]
    h = t[0]
    rows = [r for r in t[1:] if len(r) == len(h) and num(r[h.index('Worldwide Box Office')])]
    if len(rows) < need:
        raise ValueError('tabela mundial com poucas linhas')
    lab = '%d até %d %s' % (y, upto.day, MES[upto.month - 1])
    st.drop(lambda r: r['country'] == 'WW' and r['period'] == 'year' and str(y) in r['period_label'])
    for r in rows:
        st.add('WW', 'year', lab, r[h.index('Movie')], num(r[h.index('Worldwide Box Office')]))
    say('Mundo ano:', lab, len(rows), 'filmes')


# ---------------------------------------------------------------- Portugal

def sheet(wb, name):
    return [list(r) for r in wb[name].iter_rows(values_only=True)]


def col(head, *words):
    for i, c in enumerate(head):
        c = slug(c or '')
        if all(slug(w) in c for w in words):
            return i
    raise KeyError(words)


def day(v):
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, datetime.date):
        return v
    return None


def ranked(wb, name):
    """Folha do ICA com uma tabela numerada: devolve o cabecalho e as linhas que comecam por um numero."""
    rows = sheet(wb, name)
    hi = [i for i, r in enumerate(rows) if r and slug(str(r[0] or '')).split('-')[0] == 'n'][0]
    return rows[hi], [r for r in rows[hi + 1:] if str(r[0] or '').strip().isdigit() and r[1]]


def film_of(st, pt):
    """Chave do filme no site, se o titulo portugues ja for conhecido."""
    return st.titles.get(slug(clean(re.sub(r'\s*\((19|20)\d\d\)\s*$', '', clean(pt)))), {}).get('film', '')


def nationals(st, wb):
    """Cinema portugues: estreias nacionais do ano e os filmes nacionais mais vistos desde 2004. Escreve nacionais.json."""
    def read(name, extra):
        h, rows = ranked(wb, name)
        ct, ca, cg, cr = col(h, 'titulo'), col(h, 'espectadores'), col(h, 'receita'), col(h, 'estreia')
        opt = {}
        for k, w in extra.items():
            try:
                opt[k] = col(h, w)
            except KeyError:
                pass
        out = []
        for r in rows:
            if not isinstance(r[ca], (int, float)):
                continue
            d = day(r[cr])
            o = dict(t=clean(r[ct]), a=int(r[ca]), g=int(round(r[cg])) if isinstance(r[cg], (int, float)) else None, d=d.isoformat() if d else '')
            for k, i in opt.items():
                if r[i] not in (None, ''):
                    o[k] = int(r[i]) if isinstance(r[i], (int, float)) else clean(str(r[i]))
            f = film_of(st, o['t'])
            if f:
                o['f'] = f
            out.append(o)
        return out
    ano = read('ESTREIAS NACIONAIS', dict(tipo='tipo', real='realizador', prod='produtor', dist='distribuidor', s='sess'))
    sempre = read('NACIONAIS', dict(tipo='tipo', real='realizador', s='sess'))
    if not ano and not sempre:
        raise ValueError('folhas de filmes nacionais sem dados')
    if '--dry' not in sys.argv:
        with open(os.path.join(ROOT, 'nacionais.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(ano=ano, sempre=sempre), f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
    say('Cinema portugues:', len(ano), 'estreias nacionais do ano,', sum(o['a'] for o in ano), 'espectadores;', len(sempre), 'mais vistos desde 2004')
    return ano, sempre


def history(st, wb):
    """Historico desde 2004: os filmes mais vistos (folha do ficheiro de rankings) e os totais de cada ano
    (ficheiro 'Exibidos e Estreados' do ICA, que e grande e so muda de vez em quando: le-se no maximo uma vez por semana).
    Escreve historico.json."""
    import openpyxl
    hp = os.path.join(ROOT, 'historico.json')
    old = json.load(open(hp, encoding='utf-8')) if os.path.exists(hp) else {}
    h, rows = ranked(wb, 'MAIS_VISTOS_DESDE_2004')
    ct, ca, cg, cr = col(h, 'titulo'), col(h, 'espectadores'), col(h, 'receita'), col(h, 'estreia')
    try:
        cd = col(h, 'realizador')
    except KeyError:
        cd = None
    top = []
    for r in rows:
        if not isinstance(r[ca], (int, float)):
            continue
        d = day(r[cr])
        o = dict(t=clean(r[ct]), a=int(r[ca]), g=int(round(r[cg])) if isinstance(r[cg], (int, float)) else None, d=d.isoformat() if d else '')
        if cd is not None and r[cd]:
            o['real'] = clean(str(r[cd]))
        f = film_of(st, o['t'])
        if f:
            o['f'] = f
        top.append(o)
    today = datetime.date.today()
    anos, lido = old.get('anos', []), old.get('lido', '')
    if not anos or not lido or (today - datetime.date.fromisoformat(lido)).days >= 7:
        page = get('https://www.ica-ip.pt/pt/downloads/exibicao-e-distribuicao/').decode('utf-8', 'replace')
        links = sorted(set(re.findall(r'[^"\']*exibidos_e_estreados[^"\']*\.xlsx', page)))
        if links:
            url = links[-1] if links[-1].startswith('http') else 'https://www.ica-ip.pt' + links[-1]
            w2 = openpyxl.load_workbook(io.BytesIO(get(url)), data_only=True, read_only=True)
            rep_rows = [list(r) for r in w2['report'].iter_rows(values_only=True)]
            hi = [i for i, r in enumerate(rep_rows) if any(slug(str(c or '')) == 'ano' for c in r)][0]
            hh = rep_rows[hi]
            cy = [i for i, c in enumerate(hh) if slug(str(c or '')) == 'ano'][0]
            ix = dict(s=col(hh, 'sess'), le=col(hh, 'estreadas'), lx=col(hh, 'exibidas'), a=col(hh, 'espectadores'), g=col(hh, 'rec'))
            try:
                ix['apt'] = col(hh, 'espectadores', 'pt')
            except KeyError:
                pass
            new = []
            for r in rep_rows[hi + 1:]:
                if len(r) > cy and isinstance(r[cy], (int, float)) and 2000 < int(r[cy]) < 2100 and isinstance(r[ix['a']], (int, float)):
                    o = dict(y=int(r[cy]))
                    for k, i in ix.items():
                        if isinstance(r[i], (int, float)):
                            o[k] = int(round(r[i]))
                    new.append(o)
            if len(new) >= 10:
                anos, lido = new, today.isoformat()
    if '--dry' not in sys.argv:
        with open(hp, 'w', encoding='utf-8') as f:
            json.dump(dict(lido=lido, top=top, anos=anos), f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
    say('Historico:', len(top), 'filmes mais vistos desde 2004,', len(anos), 'anos de totais')
    return top, anos


def pt_title(st, pt, orig='', iso='', usix=None):
    """Devolve (titulo mostrado, chave do filme, titulo portugues para a pesquisa)."""
    pt = clean(re.sub(r'\s*\((19|20)\d\d\)\s*$', '', clean(pt)))
    k = slug(pt)
    hit = st.titles.get(k)
    if hit and not (orig and hit.get('auto') == 'pt'):
        return hit['title'], hit['film'], ('' if hit['title'] == pt else pt)
    orig = clean(orig)
    first = (iso or '').replace(' ', '').split(',')[0].upper()
    u = None
    if usix and not orig and first != 'PT':
        # titulo igual ao da tabela dos EUA: e o mesmo filme
        u = usix.get(key_us(pt))
    if usix and orig and first != 'PT':
        u = usix.get(key_us(orig))
        if not u:
            near = difflib.get_close_matches(key_us(orig), list(usix), 1, 0.92)
            u = usix[near[0]] if near else None
    if first == 'PT':
        title, src = pt, 'nacional'
    elif u:
        title, src = u['title'], 'original'
    elif orig and first in ENGLISH:
        title, src = orig, 'original'
    else:
        # original noutra lingua ou desconhecido: fica o titulo portugues ate alguem corrigir em titles.json
        title, src = pt, 'pt'
    film = u['film'] if u else slug(title)
    st.titles[k] = dict(title=title, film=film, pt=pt, auto=src)
    if src == 'original' and title != pt:
        say('  titulo novo:', pt, '->', title)
    elif src == 'pt' and orig and not hit:
        say('  original noutra lingua, fica em portugues:', pt, '(original: %s)' % orig)
    return title, film, ('' if title == pt else pt)


def base(t):
    return slug(re.sub(r'\s*\((19|20)\d\d\)\s*$', '', clean(t)))


def portugal(st, which=-1):
    """which=-1 le o ficheiro do ano mais recente do ICA; which=-2 le o do ano anterior, para o fechar em janeiro."""
    import openpyxl
    page = get('https://www.ica-ip.pt/pt/downloads/box-office/').decode('utf-8', 'replace')
    links = sorted(set(re.findall(r'[^"\']*rankings_\d{4}[^"\']*\.xlsx', page)), key=lambda u: re.search(r'rankings_(\d{4})', u).group(1))
    if not links:
        raise ValueError('ficheiro de rankings do ICA nao encontrado')
    if len(links) < -which:
        say('ICA: nao ha ficheiro do ano anterior para fechar')
        return
    url = links[which] if links[which].startswith('http') else 'https://www.ica-ip.pt' + links[which]
    say('ICA:', url)
    wb = openpyxl.load_workbook(io.BytesIO(get(url)), data_only=True)
    usix = st.us_index()

    # o que cada folha sabe de cada filme: titulo original, paises, distribuidor
    info = {}
    det = sheet(wb, 'FDS DETALHE')
    hi = [i for i, r in enumerate(det) if any(slug(c or '') == 'titulo-original' for c in r)][0]
    dh = [slug(c or '') for c in det[hi]]
    for r in det[hi + 1:]:
        if r[dh.index('titulo')]:
            info[base(r[dh.index('titulo')])] = dict(orig=r[dh.index('titulo-original')], iso=r[dh.index('iso')], dist=clean(r[dh.index('distribuidor')]))

    # semanas completas (quinta a quarta), para os meses
    weeks = {}
    cur = None
    for r in sheet(wb, 'ACUMULADOS'):
        m = re.match(r'RANKING DA SEMANA (\d{2}-\d{2}-\d{4} a \d{2}-\d{2}-\d{4})', str(r[0] or ''))
        if m:
            cur = weeks.setdefault(m.group(1), [])
        elif cur is not None and str(r[0] or '').strip().isdigit() and r[1] and isinstance(r[6], (int, float)):
            cur.append((clean(r[1]), r[6], r[7] or 0, r[9] if isinstance(r[9], (int, float)) else None, r[10] if isinstance(r[10], (int, float)) else None))
            info.setdefault(base(r[1]), dict(orig='', iso=r[4] or '', dist=clean(r[2])))

    def resolve(pt):
        i = info.get(base(pt), {})
        return pt_title(st, pt, i.get('orig', ''), i.get('iso', ''), usix) + (i.get('dist', ''),)

    # todos os fins de semana do ano
    fa = sheet(wb, 'FIM_DE_SEMANA_ACUMULADOS')
    blocks = []
    for i, r in enumerate(fa):
        if r and slug(r[0] or '') == 'n':
            h = r
            rows = []
            for x in fa[i + 1:]:
                if not str(x[0] or '').strip().isdigit():
                    break
                rows.append(x)
            if rows:
                blocks.append((h, rows))
    if not blocks:
        raise ValueError('folha FIM_DE_SEMANA_ACUMULADOS sem dados')
    out = []
    for h, rows in blocks:
        c_rel, c_days = col(h, 'estreia'), col(h, 'dias')
        c_g = [i for i, c in enumerate(h) if 'receita' in slug(c or '')]
        c_a = [i for i, c in enumerate(h) if 'espectadores' in slug(c or '')]
        ends = {}
        for r in rows:
            d = day(r[c_rel])
            if d and isinstance(r[c_days], (int, float)) and d.year >= 2000:
                e = d + datetime.timedelta(days=int(r[c_days]) - 1)
                if e.weekday() == 6:
                    ends[e] = ends.get(e, 0) + 1
        if not ends:
            continue
        sun = max(ends, key=ends.get)
        out.append((sun, rows, c_rel, c_g, c_a))
    out.sort(key=lambda x: x[0])
    # o ano do ficheiro e o da maioria dos fins de semana (o ultimo pode acabar ja em janeiro do ano seguinte)
    ys = [x[0].year for x in out]
    year = max(set(ys), key=ys.count)
    # o fim de semana mais recente primeiro, para os titulos originais ficarem registados
    for r in out[-1][1]:
        resolve(clean(r[1]))
    st.drop(lambda r: r['country'] == 'PT' and r['period'] in ('week', 'fullweek', 'month') and when(r['period_label'])[0] == year)
    st.drop_market(lambda r: r['country'] == 'PT' and r['period'] in ('week', 'fullweek', 'month') and when(r['period_label'])[0] == year)
    before, prev_sun = {}, None
    for sun, rows, c_rel, c_g, c_a in out:
        lab = span(sun - datetime.timedelta(days=3), sun)
        now = {}
        sg = sa = 0
        for r in rows:
            title, film, alt, dist = resolve(clean(r[1]))
            g, a = r[c_g[0]] or 0, r[c_a[0]] or 0
            sg += g
            sa += a
            now[film] = a
            d = day(r[c_rel])
            ch = round((a / before[film] - 1) * 100, 1) if a and before.get(film) and prev_sun and (sun - prev_sun).days == 7 else ''
            st.add('PT', 'week', lab, title, float(g), int(a), 0, float(r[c_g[1]]) if r[c_g[1]] else '', int(r[c_a[1]]) if r[c_a[1]] else '', ch,
                   d.isoformat() if d else '', dist, film, alt)
        st.add_market('PT', 'week', lab, sg, sa, 0)
        before, prev_sun = now, sun
    say('Portugal:', len(out), 'fins de semana, ultimo', span(out[-1][0] - datetime.timedelta(days=3), out[-1][0]), 'com', len(out[-1][1]), 'filmes')

    # total do ano, meses e data de referencia, da evolucao semanal
    yg = ya = 0
    last = None
    mk = {}
    wmonth = {}
    wtot = {}
    for r in sheet(wb, 'EVOLUCAO SEMANAL'):
        m = re.match(r'(\d{2}-\d{2}-\d{4}) a (\d{2})-(\d{2})-(\d{4})', str(r[2] or '')) if len(r) > 5 else None
        if m and isinstance(r[3], (int, float)) and isinstance(r[5], (int, float)):
            yg += r[3]
            ya += r[5]
            last = datetime.date(int(m.group(4)), int(m.group(3)), int(m.group(2)))
            mo = slug(r[1] or '')
            if mo in MESES:
                key = (int(r[0]) if str(r[0]).isdigit() else last.year, MESES.index(mo) + 1)
                wmonth[str(r[2]).strip()] = key
                wtot[str(r[2]).strip()] = (r[3], r[5])
                t = mk.setdefault(key, [0, 0])
                t[0] += r[3]
                t[1] += r[5]
    if not last:
        raise ValueError('folha EVOLUCAO SEMANAL sem semanas')
    def wdates(s):
        a, b = s.split(' a ')
        f = lambda x: datetime.date(int(x[6:10]), int(x[3:5]), int(x[0:2]))
        return f(a), f(b)
    before, prev_end = {}, None
    for wk in sorted(weeks, key=lambda s: wdates(s)[0]):
        if not weeks[wk]:
            continue
        d0, d1 = wdates(wk)
        lab = span(d0, d1)
        now = {}
        for t, g, a, cg, ca in weeks[wk]:
            title, film, alt, dist = resolve(t)
            now[film] = a
            ch = round((a / before[film] - 1) * 100, 1) if a and before.get(film) and prev_end and (d1 - prev_end).days == 7 else ''
            st.add('PT', 'fullweek', lab, title, float(g), int(a), 0, float(cg) if cg else '', int(ca) if ca else '', ch, dist=dist, film=film, alt=alt)
        tot = wtot.get(wk) or (sum(x[1] for x in weeks[wk]), sum(x[2] for x in weeks[wk]))
        st.add_market('PT', 'fullweek', lab, tot[0], tot[1], 0)
        before, prev_end = now, d1
    say('Portugal:', len([w for w in weeks if weeks[w]]), 'semanas completas (quinta a quarta, 20 filmes cada)')
    nm = 0
    for key in sorted(mk):
        films = {}
        for wk, rows in weeks.items():
            if wmonth.get(wk) == key:
                for t, g, a, cg, ca in rows:
                    f = films.setdefault(base(t), [t, 0, 0])
                    f[1] += g
                    f[2] += a
        if not films:
            continue
        lab = '%s %d' % (MES[key[1] - 1], key[0])
        for t, g, a in sorted(films.values(), key=lambda x: -x[2])[:TOP]:
            title, film, alt, dist = resolve(t)
            st.add('PT', 'month', lab, title, float(g), int(a), 0, dist=dist, film=film, alt=alt)
        st.add_market('PT', 'month', lab, mk[key][0], mk[key][1], 0)
        nm += 1
    say('Portugal:', nm, 'meses (soma das semanas de quinta a quarta, 20 filmes por semana)')
    ylab = span(datetime.date(last.year, 1, 1), last)

    # filmes mais vistos do ano
    rk = sheet(wb, 'RANK GERAL DE FILMES')
    hi = [i for i, r in enumerate(rk) if r and slug(r[0] or '') == 'n'][0]
    h = rk[hi]
    cg, ca, cdist = col(h, 'bruta'), col(h, 'espectadores'), col(h, 'distribuidor')
    rows = [r for r in rk[hi + 1:] if r[1] and isinstance(r[cg], (int, float))]
    if len(rows) >= 5:
        st.drop(lambda r: r['country'] == 'PT' and r['period'] == 'year' and str(last.year) in r['period_label'])
        st.drop_market(lambda r: r['country'] == 'PT' and r['period'] == 'year' and str(last.year) in r['period_label'])
        for r in rows:
            title, film, alt, dist = resolve(clean(r[1]))
            st.add('PT', 'year', ylab, title, float(r[cg]), int(r[ca]), 0, dist=clean(r[cdist]), film=film, alt=alt)
        st.add_market('PT', 'year', ylab, yg, ya, 0)
        say('Portugal ano:', ylab, len(rows), 'filmes,', int(ya), 'espectadores,', int(yg), 'euros')
    if which == -1:
        try:
            nationals(st, wb)
        except Exception as e:
            say('Cinema portugues falhou:', repr(e)[:160])
        try:
            history(st, wb)
        except Exception as e:
            say('Historico falhou:', repr(e)[:160])
    pend = sorted(v['pt'] for v in st.titles.values() if v.get('auto') == 'pt')
    same = sum(1 for v in st.titles.values() if v.get('auto') == 'original' and v['title'] == v['pt'])
    say('Titulos: %d em portugues por falta de titulo ingles, %d iguais nas duas linguas' % (len(pend), same))


# ---------- TMDB: titulo original e cartaz ----------
# A chave vem do segredo TMDB_API_KEY e nunca e escrita em ficheiros nem no registo.
# data/tmdb.json guarda o que ja foi procurado; data/tmdb_fix.json (opcional, a mao) fixa o id de um filme
# ({"id-do-filme": 12345}) ou desliga-o ({"id-do-filme": 0}); data/tmdb_review.json lista os casos duvidosos.
TMDB = 'https://api.themoviedb.org/3'


def tm_get(path, key, **q):
    q['api_key'] = key
    u = TMDB + path + '?' + urllib.parse.urlencode(q)
    for wait in (0, 2, 6):
        time.sleep(wait)
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code in (401, 404):
                raise RuntimeError('TMDB respondeu %d em %s' % (e.code, path))
            err = 'HTTP %d' % e.code
        except Exception as e:
            err = type(e).__name__
    raise RuntimeError('TMDB nao respondeu em %s (%s)' % (path, err))


def latin(t):
    return all(unicodedata.name(c, 'LATIN').startswith('LATIN') for c in t if c.isalpha())


def tmdb(st):
    key = os.environ.get('TMDB_API_KEY', '').strip()
    cp, fp = os.path.join(ROOT, 'data', 'tmdb.json'), os.path.join(ROOT, 'data', 'tmdb_fix.json')
    cache = json.load(open(cp, encoding='utf-8')) if os.path.exists(cp) else {}
    fix = json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else {}
    films = {}
    for r in st.films:
        f = films.setdefault(r['film'], dict(titles=[], year=None, pt=''))
        for t in (r['title'], r.get('alt', '')):
            if t and t not in f['titles']:
                f['titles'].append(t)
        if r['country'] == 'PT' and not f['pt']:
            f['pt'] = r.get('alt') or r['title']
        if r.get('release') and not f['year']:
            f['year'] = int(str(r['release'])[:4])
    today = datetime.date.today()
    todo = []
    for fid, f in films.items():
        c = cache.get(fid)
        if fid in fix and (not c or c.get('fix') != fix[fid]):
            todo.append(fid)
        elif not c:
            todo.append(fid)
        elif c.get('s') != 'ok' and fid not in fix and (c.get('v') != 2 or (today - datetime.date.fromisoformat(c['d'])).days >= 14):
            todo.append(fid)
    if not key:
        say('TMDB: sem chave (segredo TMDB_API_KEY), titulos e cartazes ficam como estao;', len(todo), 'filmes por procurar')
    done = 0

    def entry(m, f):
        title = m.get('original_title') or m.get('title') or ''
        if not latin(title):
            title = tm_get('/movie/%d' % m['id'], key, language='en-US').get('title') or title
        e = dict(s='ok', id=m['id'], t=clean(title), pt=clean(m.get('title') or ''), p=m.get('poster_path') or '', y=(m.get('release_date') or '')[:4], d=today.isoformat())
        if 'imdb_id' in m:
            rate(e, m)
        return e

    def rate(e, m):
        # nota e numero de votos do TMDB, e o codigo do IMDb para a ligacao direta
        e['i'] = m.get('imdb_id') or ''
        e['r'] = round(float(m.get('vote_average') or 0), 1)
        e['n'] = int(m.get('vote_count') or 0)
        e['rd'] = today.isoformat()

    for fid in (todo if key else [])[:1500]:
        f = films[fid]
        try:
            if fid in fix:
                e = dict(s='off', d=today.isoformat()) if not fix[fid] else entry(tm_get('/movie/%d' % int(fix[fid]), key, language='pt-PT'), f)
                e['fix'] = fix[fid]
                cache[fid] = e
                done += 1
                continue
            best, seen = None, []
            for q in f['titles'][:3]:
                res = tm_get('/search/movie', key, query=q, language='pt-PT', include_adult='false').get('results', [])
                exact = [m for m in res if slug(q) in (slug(m.get('title', '')), slug(m.get('original_title', '')))]
                if not exact:
                    # titulo sem traducao portuguesa no TMDB: compara com o titulo ingles
                    en = tm_get('/search/movie', key, query=q, language='en-US', include_adult='false').get('results', [])
                    ids = [m['id'] for m in en if slug(q) == slug(m.get('title', ''))]
                    exact = [m for m in res if m['id'] in ids]
                seen += [m for m in (exact or res[:3]) if m['id'] not in [x['id'] for x in seen]]
                if f['year']:
                    good = [m for m in exact if (m.get('release_date') or '')[:4].isdigit() and -2 <= f['year'] - int(m['release_date'][:4]) <= 1]
                else:
                    # sem data de estreia nos dados: so serve um filme deste ano ou do anterior
                    good = [m for m in exact if (m.get('release_date') or '')[:4] in (str(today.year), str(today.year - 1))]
                    if not good and len(exact) == 1:
                        good = exact
                if good:
                    best = max(good, key=lambda m: m.get('popularity', 0))
                    break
            if best:
                cache[fid] = entry(best, f)
            else:
                cache[fid] = dict(s='review' if seen else 'none', v=2, d=today.isoformat(), c=[dict(id=m['id'], t=m.get('title', ''), o=m.get('original_title', ''), y=(m.get('release_date') or '')[:4]) for m in seen[:4]])
            done += 1
            time.sleep(0.03)
        except Exception as e:
            say('TMDB parou:', str(e)[:160])
            break
    # ligacoes e notas: o codigo do IMDb so vem na ficha do filme; as notas refrescam de 14 em 14 dias
    stale = [fid for fid, c in cache.items() if fid in films and c.get('s') == 'ok' and c.get('id') and ('i' not in c or (today - datetime.date.fromisoformat(c.get('rd', '2000-01-01'))).days >= 14)]
    rated = 0
    for fid in (stale if key else [])[:1200]:
        try:
            rate(cache[fid], tm_get('/movie/%d' % int(cache[fid]['id']), key, language='pt-PT'))
            rated += 1
            time.sleep(0.03)
        except Exception as e:
            say('TMDB notas pararam:', str(e)[:160])
            break
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    out, review = {}, []
    for fid, f in films.items():
        c = cache.get(fid)
        if not c:
            continue
        if c.get('s') == 'ok':
            o = dict(t=c['t'])
            pt = f['pt'] or c.get('pt') or ''
            if pt and slug(pt) != slug(c['t']):
                o['pt'] = pt
            if c.get('p'):
                o['p'] = c['p']
            if c.get('id'):
                o['id'] = c['id']
            if c.get('i'):
                o['i'] = c['i']
            if c.get('r') and c.get('n', 0) >= 10:
                o['r'] = c['r']
            out[fid] = o
        elif c.get('s') == 'review':
            review.append(dict(film=fid, titulos=f['titles'], ano=f['year'], candidatos=c.get('c', [])))
    if '--dry' not in sys.argv:
        json.dump(cache, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
        json.dump(review, open(os.path.join(ROOT, 'data', 'tmdb_review.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        json.dump(out, open(os.path.join(ROOT, 'tmdb.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    say('TMDB:', done, 'procurados agora,', len(out), 'filmes ligados de', len(films), ',', len(review), 'duvidosos em data/tmdb_review.json,', sum(1 for o in out.values() if o.get('p')), 'com cartaz,', rated, 'notas atualizadas')


def upcoming(st):
    """Proximas estreias em Portugal segundo o TMDB (datas preenchidas pela comunidade): dois meses. Escreve estreias.json."""
    key = os.environ.get('TMDB_API_KEY', '').strip()
    if not key:
        say('Estreias: sem chave do TMDB, fica como esta')
        return
    t = datetime.date.today()
    m2 = t.month + 2
    y2, m2 = t.year + (m2 - 1) // 12, (m2 - 1) % 12 + 1
    end = datetime.date(y2, m2, min(t.day, calendar.monthrange(y2, m2)[1]))
    res, page = [], 1
    while page <= 12:
        r = tm_get('/discover/movie', key, region='PT', language='pt-PT', sort_by='primary_release_date.asc', with_release_type='2|3', page=page,
                   **{'release_date.gte': t.isoformat(), 'release_date.lte': end.isoformat()})
        res += r.get('results', [])
        if page >= int(r.get('total_pages') or 1):
            break
        page += 1
    out, seen = [], set()
    for m in res:
        d = (m.get('release_date') or '')[:10]
        if m.get('id') in seen or not d or not (t.isoformat() <= d <= end.isoformat()):
            continue
        seen.add(m['id'])
        orig = clean(m.get('original_title') or '')
        pt = clean(m.get('title') or '')
        o = dict(id=m['id'], t=orig if orig and latin(orig) else pt, d=d, pop=round(float(m.get('popularity') or 0), 1))
        if pt and slug(pt) != slug(o['t']):
            o['pt'] = pt
        if m.get('poster_path'):
            o['p'] = m['poster_path']
        out.append(o)
    out.sort(key=lambda o: (o['d'], -o['pop']))
    if '--dry' not in sys.argv:
        with open(os.path.join(ROOT, 'estreias.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(de=t.isoformat(), ate=end.isoformat(), filmes=out), f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
    say('Estreias:', len(out), 'filmes entre', t.isoformat(), 'e', end.isoformat())
    return out


def main():
    st = Store()
    before = (len(st.films), len(st.market))
    failed = []
    today = datetime.date.today()
    year = (today - datetime.timedelta(days=3)).year
    upto, ytot = today - datetime.timedelta(days=1), 0
    # nas primeiras semanas do ano as listas anuais tem poucos filmes: nao e uma falha
    need = 20 if (today - datetime.date(year, 1, 1)).days > 45 else 1
    # em janeiro fecha-se primeiro o ano anterior: ultimas semanas, totais finais e ficheiro do ICA desse ano
    if today.month == 1 and year == today.year:
        py, end = year - 1, datetime.date(year - 1, 12, 31)
        steps = []
        try:
            pupto, pytot = us(st, today, py)
            steps.append(('EUA ano', lambda: us_year(st, end, pytot, us_year_fetch(st, py))))
        except Exception as e:
            failed.append('Fecho de %d, EUA semanas: %s' % (py, repr(e)[:200]))
        steps += [('Mundo', lambda: world(st, end)), ('Portugal', lambda: portugal(st, -2))]
        for name, fn in steps:
            try:
                fn()
            except Exception as e:
                failed.append('Fecho de %d, %s: %s' % (py, name, repr(e)[:200]))
        say('Fecho de', py, 'feito')
    yrows = None
    try:
        yrows = us_year_fetch(st, year, need)
    except Exception as e:
        failed.append('EUA ano (leitura): ' + repr(e)[:200])
    try:
        upto, ytot = us(st, today, year)
    except Exception as e:
        failed.append('EUA semanas: ' + repr(e)[:200])
    for name, fn in (('EUA ano', lambda: us_year(st, upto, ytot, yrows)), ('Mundo', lambda: world(st, upto, need)), ('Portugal', lambda: portugal(st))):
        try:
            fn()
        except Exception as e:
            import traceback
            failed.append(name + ': ' + repr(e)[:200] + ' ' + traceback.format_exc()[-300:].replace('\n', ' | '))
    for f in failed:
        say('FALHOU', f)
    try:
        tmdb(st)
    except Exception as e:
        say('TMDB falhou:', str(e)[:160])
    try:
        upcoming(st)
    except Exception as e:
        say('Estreias falharam:', str(e)[:160])
    for r in st.films:
        for k in FH:
            r[k] = clean(r.get(k, ''))
    if '--dry' not in sys.argv:
        st.save()
    say('linhas:', before, '->', (len(st.films), len(st.market)))
    out = os.environ.get('GITHUB_STEP_SUMMARY')
    if out:
        open(out, 'a', encoding='utf-8').write('\n'.join('- ' + l for l in log) + '\n')
    flag = os.path.join(ROOT, '.update_failed')
    if os.path.exists(flag):
        os.remove(flag)
    if failed:
        open(flag, 'w', encoding='utf-8').write('\n'.join(failed) + '\n')
    if len([f for f in failed if not f.startswith('Fecho')]) == 4:
        sys.exit(1)


if __name__ == '__main__':
    main()
