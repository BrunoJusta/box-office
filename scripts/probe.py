import re, sys, io, html, urllib.request
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
def txt(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()
for u in ['https://www.the-numbers.com/weekend-box-office-chart',
          'https://www.the-numbers.com/market/2026/top-grossing-movies',
          'https://www.the-numbers.com/box-office-records/worldwide/all-movies/cumulative/released-in-2026']:
    h = get(u).decode('utf-8', 'replace')
    print('=====', u)
    print('TITLE', txt(re.search(r'<title>(.*?)</title>', h, re.S).group(1)))
    for m in re.findall(r'<h[12][^>]*>(.*?)</h[12]>', h, re.S)[:4]: print('H', txt(m)[:160])
    for ti, t in enumerate(re.findall(r'<table.*?</table>', h, re.S)):
        rows = re.findall(r'<tr.*?</tr>', t, re.S)
        print('TABLE', ti, 'rows', len(rows))
        for r in rows[:4] + rows[-3:]:
            print('  ', [txt(c)[:40] for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)])
import openpyxl
page = get('https://www.ica-ip.pt/pt/downloads/box-office/').decode('utf-8', 'replace')
links = sorted(set(re.findall(r'[^"\']*rankings[^"\']*\.xlsx', page)))
print('===== ICA links', links)
wb = openpyxl.load_workbook(io.BytesIO(get('https://www.ica-ip.pt' + links[0])), data_only=True, read_only=True)
for ws in wb.worksheets:
    print('SHEET', repr(ws.title), ws.max_row, ws.max_column)
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i >= 14: break
        cells = [(str(c)[:26] if c is not None else '') for c in row[:14]]
        if any(cells): print('  ', i + 1, cells)
