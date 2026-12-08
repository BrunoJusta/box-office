import re, io, html, urllib.request
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
def txt(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()
for u in ['https://www.the-numbers.com/box-office-chart/weekend/2026/11/27',
          'https://www.the-numbers.com/box-office-chart/weekly/2026/11/27',
          'https://www.the-numbers.com/weekly-box-office-chart',
          'https://www.the-numbers.com/box-office-chart/monthly/2026/11',
          'https://www.the-numbers.com/box-office-chart/weekend/2026/01/02',
          'https://www.the-numbers.com/box-office-chart/weekly/2026/01/02']:
    try:
        h = get(u).decode('utf-8', 'replace')
    except Exception as e:
        print('=====', u, 'ERRO', repr(e)[:80]); continue
    print('=====', u)
    print('TITLE', txt(re.search(r'<title>(.*?)</title>', h, re.S).group(1)))
    print('LINKS', sorted(set(re.findall(r'href="(/box-office-chart/[^"]+|/[a-z-]*box-office-chart[^"]*)"', h)))[:14])
    for ti, t in enumerate(re.findall(r'<table.*?</table>', h, re.S)[:1]):
        rows = re.findall(r'<tr.*?</tr>', t, re.S)
        print('TABLE', ti, 'rows', len(rows))
        for r in rows[:3] + rows[-2:]:
            print('  ', [txt(c)[:34] for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)])
import openpyxl
page = get('https://www.ica-ip.pt/pt/downloads/box-office/').decode('utf-8', 'replace')
links = sorted(set(re.findall(r'[^"\']*rankings[^"\']*\.xlsx', page)))
wb = openpyxl.load_workbook(io.BytesIO(get('https://www.ica-ip.pt' + links[-1])), data_only=True)
for name in ['ACUMULADOS', 'FIM_DE_SEMANA_ACUMULADOS', 'RANKING_SEMANAL', 'FDS', 'EVOLUCAO SEMANAL']:
    rows = [list(r) for r in wb[name].iter_rows(values_only=True)]
    marks = [i for i, r in enumerate(rows) if any(isinstance(c, str) and 'RANKING' in c.upper() for c in r[:3])]
    print('SHEET', name, len(rows), 'blocos', len(marks), 'tamanhos', [b - a for a, b in zip(marks, marks[1:])][:12])
    for i in marks[:2] + marks[-2:]:
        print('  ', i + 1, [str(c)[:120] for c in rows[i][:3] if c])
    if marks:
        a = marks[1] if len(marks) > 1 else marks[0]
        for i in range(max(0, a - 4), min(len(rows), a + 6)):
            print('    ', i + 1, [(str(c)[:22] if c is not None else '') for c in rows[i][:12]])
    else:
        for i in list(range(0, 3)) + list(range(len(rows) - 6, len(rows))):
            print('    ', i + 1, [(str(c)[:30] if c is not None else '') for c in rows[i][:8]])
