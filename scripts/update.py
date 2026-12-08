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
import csv, datetime, difflib, html, io, json, os, re, sys, unicodedata, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
MON = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}
MONTHS = {m: i + 1 for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'])}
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
        self.films = list(csv.DictReader(open(os.path.join(ROOT, 'films.csv'), encoding='utf-8'), delimiter=';'))
        self.market = list(csv.DictReader(open(os.path.join(ROOT, 'market.csv'), encoding='utf-8'), delimiter=';'))
        self.n = max([int(r['id'][1:]) for r in self.films] + [0])
        self.m = max([int(re.sub(r'\D', '', r['id']) or 0) for r in self.market] + [0])
        tp = os.path.join(ROOT, 'titles.json')
        self.titles = json.load(open(tp, encoding='utf-8')) if os.path.exists(tp) else {}
        # o que ja se sabe de cada filme, pelo titulo mostrado
        self.known = {}
        for r in self.films:
            k = self.known.setdefault(r['title'], dict(film=r['film'], alt=r['alt'], release=r['release'], distributor=r['distributor']))
            for f in ('alt', 'release', 'distributor'):
                if not k[f] and r[f]:
                    k[f] = r[f]
        # correspondencias de titulos portugueses ja usadas na pagina
        for r in self.films:
            if r['country'] == 'PT':
                e = dict(title=r['title'], film=r['film'], pt=r['alt'] or r['title'])
                if not r['alt']:
                    e['auto'] = 'pt'
                self.titles.setdefault(slug(r['alt'] or r['title']), e)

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
        k = self.known.get(title, {})
        self.n += 1
        f = lambda v: '' if v is None or v == '' else str(int(round(v))) if isinstance(v, float) else str(v)
        row = dict(id='f%03d' % self.n, country=c, period=p, period_label=lab, title=title, gross=f(gross), admissions=f(adm), adm_est=str(est),
                   cum_gross=f(cg), cum_admissions=f(ca), change_pct='' if chg in ('', None) else str(chg), release=rel or k.get('release', ''),
                   distributor=dist or k.get('distributor', ''), film=film or k.get('film') or slug(title), alt=alt if alt else k.get('alt', ''), view=view(c, p, lab))
        if row['alt'] == row['title']:
            row['alt'] = ''
        self.films.append(row)
        self.known.setdefault(title, dict(film=row['film'], alt=row['alt'], release=row['release'], distributor=row['distributor']))
        return row

    def add_market(self, c, p, lab, gross, adm, est):
        v = view(c, p, lab)
        self.drop_market(lambda r: r['view'] == v)
        self.m += 1
        f = lambda x: '' if x is None else str(int(round(x)))
        self.market.append(dict(id='m%02d' % self.m, country=c, period=p, period_label=lab, gross=f(gross), admissions=f(adm), adm_est=str(est), view=v))

    def save(self):
        co = {'PT': 0, 'US': 1, 'WW': 2}
        po = {'week': 0, 'month': 1, 'year': 2}
        order = {}
        for i, r in enumerate(self.films):
            order.setdefault(r['view'], i)

        def k(r):
            y, m, d = when(r['period_label'])
            return (co.get(r['country'], 9), po.get(r['period'], 9), -y, -m, -d)
        self.films = [r for _, r in sorted(enumerate(self.films), key=lambda x: (k(x[1]), x[0]))]
        self.market = [r for _, r in sorted(enumerate(self.market), key=lambda x: (k(x[1]), x[0]))]
        for i, r in enumerate(self.films, 1):
            r['id'] = 'f%03d' % i
        for i, r in enumerate(self.market, 1):
            r['id'] = 'm%02d' % i
        for name, rows, head in (('films.csv', self.films, FH), ('market.csv', self.market, MH)):
            with open(os.path.join(ROOT, name), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=head, delimiter=';', quoting=csv.QUOTE_NONE, escapechar='\\')
                w.writeheader()
                w.writerows(rows)
        with open(os.path.join(ROOT, 'titles.json'), 'w', encoding='utf-8') as f:
            json.dump(self.titles, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')


# ---------------------------------------------------------------- EUA

def us_weekend(st):
    page = get('https://www.the-numbers.com/weekend-box-office-chart').decode('utf-8', 'replace')
    m = re.search(r'Weekend Domestic Box Office (?:Chart for )?([A-Z][a-z]+) (\d{1,2}), (\d{4})', txt(page))
    fri = datetime.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    sun = fri + datetime.timedelta(days=2)
    lab = span(fri, sun)
    t = [x for x in tables(page) if x and 'Title' in x[0] and 'Total Gross' in x[0]][0]
    h = t[0]
    rows = [r for r in t[1:] if len(r) == len(h) and num(r[h.index('Gross')])]
    if len(rows) < 5:
        raise ValueError('tabela de fim de semana com poucas linhas')
    price = ticket_price(st)
    v = view('US', 'week', lab)
    st.drop(lambda r: r['view'] == v)
    total = 0
    for r in rows:
        g = num(r[h.index('Gross')])
        cg = num(r[h.index('Total Gross')])
        ch = num(r[h.index('Weekly Change')])
        total += g
        st.add('US', 'week', lab, r[h.index('Title')], g, g / price, 1, cg, cg / price if cg else '', '' if ch is None else int(ch))
    rep = [num(c) for r in t for c in r if 'Reporting' in ' '.join(r)]
    rep = [x for x in rep if x and x > 100000]
    total = rep[0] if rep else total
    st.add_market('US', 'week', lab, total, total / price, 1)
    say('EUA fim de semana:', lab, len(rows), 'filmes, total', int(total))
    return sun


def ticket_price(st):
    for r in st.films:
        if r['country'] == 'US' and r['period'] == 'year' and r['gross'] and r['admissions']:
            return int(r['gross']) / int(r['admissions'])
    return 11.96


def us_year(st, upto):
    y = upto.year
    page = get('https://www.the-numbers.com/market/%d/top-grossing-movies' % y).decode('utf-8', 'replace')
    t = [x for x in tables(page) if x and 'Movie' in x[0] and 'Tickets Sold' in x[0]][0]
    h = t[0]
    gi = [i for i, c in enumerate(h) if 'Gross' in c][0]
    rows = [r for r in t[1:] if len(r) == len(h) and num(r[gi])]
    if len(rows) < 20:
        raise ValueError('tabela anual com poucas linhas')
    lab = '%d até %d %s' % (y, upto.day, MES[upto.month - 1])
    old = [r for r in st.market if r['country'] == 'US' and r['period'] == 'year' and str(y) in r['period_label']]
    st.drop(lambda r: r['country'] == 'US' and r['period'] == 'year' and str(y) in r['period_label'])
    for r in rows:
        rel = ''
        m = re.match(r'([A-Z][a-z]{2}) (\d{1,2}), (\d{4})', r[h.index('Release Date')])
        if m:
            rel = datetime.date(int(m.group(3)), MON[m.group(1)], int(m.group(2))).isoformat()
        dist = r[h.index('Distributor')]
        dist = '' if dist.endswith('…') or dist.endswith('...') else dist
        st.add('US', 'year', lab, r[h.index('Movie')], num(r[gi]), num(r[h.index('Tickets Sold')]), 1, rel=rel, dist=dist)
    # total do mercado: pagina de resumo anual; se nao der, mantem-se o valor anterior
    tot = None
    try:
        mp = get('https://www.the-numbers.com/market/').decode('utf-8', 'replace')
        for tb in tables(mp):
            if not tb or 'Year' not in tb[0]:
                continue
            hh = tb[0]
            for r in tb[1:]:
                if r and r[0] == str(y) and len(r) == len(hh):
                    gcol = [i for i, c in enumerate(hh) if 'Box Office' in c and 'Inflation' not in c]
                    tcol = [i for i, c in enumerate(hh) if 'Tickets' in c]
                    if gcol and tcol:
                        tot = (num(r[gcol[0]]), num(r[tcol[0]]))
                        say('EUA total anual (resumo):', dict(zip(hh, r)))
        if not tot:
            say('EUA total anual: tabelas vistas', [tb[0][:8] for tb in tables(mp) if tb][:6], [r[:8] for tb in tables(mp) for r in tb[1:3]][:6])
    except Exception as e:
        say('EUA total anual: resumo indisponivel,', repr(e)[:120])
    st.drop_market(lambda r: r['country'] == 'US' and r['period'] == 'year' and str(y) in r['period_label'])
    if tot and tot[0] and tot[0] > 1e9:
        st.add_market('US', 'year', lab, tot[0], tot[1], 1)
    elif old:
        st.add_market('US', 'year', lab, int(old[0]['gross']) if old[0]['gross'] else None, int(old[0]['admissions']) if old[0]['admissions'] else None, 1)
        say('EUA total anual: mantido o valor anterior')
    say('EUA ano:', lab, len(rows), 'filmes')


def world(st, upto):
    y = upto.year
    page = get('https://www.the-numbers.com/box-office-records/worldwide/all-movies/cumulative/released-in-%d' % y).decode('utf-8', 'replace')
    t = [x for x in tables(page) if x and 'Movie' in x[0] and 'Worldwide Box Office' in x[0]][0]
    h = t[0]
    rows = [r for r in t[1:] if len(r) == len(h) and num(r[h.index('Worldwide Box Office')])]
    if len(rows) < 20:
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


def portugal(st):
    import openpyxl
    page = get('https://www.ica-ip.pt/pt/downloads/box-office/').decode('utf-8', 'replace')
    links = sorted(set(re.findall(r'[^"\']*rankings_\d{4}[^"\']*\.xlsx', page)), key=lambda u: re.search(r'rankings_(\d{4})', u).group(1))
    if not links:
        raise ValueError('ficheiro de rankings do ICA nao encontrado')
    url = links[-1] if links[-1].startswith('http') else 'https://www.ica-ip.pt' + links[-1]
    say('ICA:', url)
    wb = openpyxl.load_workbook(io.BytesIO(get(url)), data_only=True)
    usix = st.us_index()

    # titulos originais e paises, da folha de detalhe
    det = sheet(wb, 'FDS DETALHE')
    hi = [i for i, r in enumerate(det) if any(slug(c or '') == 'titulo-original' for c in r)][0]
    dh = det[hi]
    ct, co_, ci = col(dh, 'titulo'), col(dh, 'titulo', 'original'), col(dh, 'iso')
    ct = [i for i, c in enumerate(dh) if slug(c or '') == 'titulo'][0]
    cd = [i for i, c in enumerate(dh) if slug(c or '') == 'distribuidor']
    extra = {}
    for r in det[hi + 1:]:
        if r[ct]:
            extra[slug(re.sub(r'\s*\((19|20)\d\d\)\s*$', '', clean(r[ct])))] = (r[co_], r[ci], clean(r[cd[0]]) if cd else '')

    # fim de semana mais recente
    fds = sheet(wb, 'FDS')
    hi = [i for i, r in enumerate(fds) if r and slug(r[0] or '') == 'n'][0]
    h = fds[hi]
    c_t, c_rel, c_days = 1, col(h, 'estreia'), col(h, 'dias')
    c_g = [i for i, c in enumerate(h) if 'receita' in slug(c or '')]
    c_a = [i for i, c in enumerate(h) if 'espectadores' in slug(c or '')]
    rows = [r for r in fds[hi + 1:] if r[c_t] and isinstance(r[c_g[0]], (int, float))]
    if len(rows) < 5:
        raise ValueError('folha FDS com poucas linhas')
    ends = {}
    for r in rows:
        d = day(r[c_rel])
        if d and isinstance(r[c_days], (int, float)):
            e = d + datetime.timedelta(days=int(r[c_days]) - 1)
            ends[e] = ends.get(e, 0) + 1
    sun = max(ends, key=ends.get)
    thu = sun - datetime.timedelta(days=3)
    lab = span(thu, sun)
    v = view('PT', 'week', lab)
    prev = [r for r in st.films if r['country'] == 'PT' and r['period'] == 'week' and r['view'] != v]
    prev_lab = max(set(r['period_label'] for r in prev), key=when) if prev else None
    gap = (datetime.date(*when(lab)) - datetime.date(*when(prev_lab))).days if prev_lab else 0
    before = {r['film']: int(r['admissions']) for r in prev if r['period_label'] == prev_lab and r['admissions']} if gap == 7 else {}
    st.drop(lambda r: r['view'] == v)
    sg = sa = 0
    for r in rows:
        pt = clean(r[c_t])
        o, iso, dist = extra.get(slug(re.sub(r'\s*\((19|20)\d\d\)\s*$', '', pt)), ('', '', ''))
        title, film, alt = pt_title(st, pt, o, iso, usix)
        g, a = r[c_g[0]], r[c_a[0]]
        sg += g or 0
        sa += a or 0
        d = day(r[c_rel])
        ch = round((a / before[film] - 1) * 100, 1) if a and before.get(film) else ''
        st.add('PT', 'week', lab, title, float(g), int(a) if a is not None else '', 0, float(r[c_g[1]]) if len(c_g) > 1 and r[c_g[1]] else '',
               int(r[c_a[1]]) if len(c_a) > 1 and r[c_a[1]] else '', ch, d.isoformat() if d else '', dist, film, alt)
    st.add_market('PT', 'week', lab, sg, sa, 0)
    say('Portugal fim de semana:', lab, len(rows), 'filmes,', int(sa), 'espectadores,', int(sg), 'euros')

    # total do ano e data de referencia, da evolucao semanal
    evo = sheet(wb, 'EVOLUCAO SEMANAL')
    yg = ya = 0
    last = None
    for r in evo:
        m = re.match(r'(\d{2})-(\d{2})-(\d{4}) a (\d{2})-(\d{2})-(\d{4})', str(r[2] or '')) if len(r) > 5 else None
        if m and isinstance(r[3], (int, float)) and isinstance(r[5], (int, float)):
            yg += r[3]
            ya += r[5]
            last = datetime.date(int(m.group(6)), int(m.group(5)), int(m.group(4)))
    if not last:
        raise ValueError('folha EVOLUCAO SEMANAL sem semanas')
    year = sun.year if last.year != sun.year else last.year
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
            title, film, alt = pt_title(st, r[1], usix=usix)
            st.add('PT', 'year', ylab, title, float(r[cg]), int(r[ca]), 0, dist=clean(r[cdist]), film=film, alt=alt)
        st.add_market('PT', 'year', ylab, yg, ya, 0)
        say('Portugal ano:', ylab, len(rows), 'filmes,', int(ya), 'espectadores,', int(yg), 'euros')


def main():
    st = Store()
    before = (len(st.films), len(st.market))
    failed = []
    upto = None
    try:
        upto = us_weekend(st)
    except Exception as e:
        failed.append('EUA fim de semana: ' + repr(e)[:200])
    upto = upto or (datetime.date.today() - datetime.timedelta(days=1))
    for name, fn in (('EUA ano', lambda: us_year(st, upto)), ('Mundo', lambda: world(st, upto)), ('Portugal', lambda: portugal(st))):
        try:
            fn()
        except Exception as e:
            failed.append(name + ': ' + repr(e)[:200])
    for f in failed:
        say('FALHOU', f)
    for r in st.films:
        for k in FH:
            r[k] = clean(r.get(k, ''))
    if '--dry' not in sys.argv:
        st.save()
    say('linhas:', before, '->', (len(st.films), len(st.market)))
    out = os.environ.get('GITHUB_STEP_SUMMARY')
    if out:
        open(out, 'a', encoding='utf-8').write('\n'.join('- ' + l for l in log) + '\n')
    if len(failed) == 4:
        sys.exit(1)


if __name__ == '__main__':
    main()
