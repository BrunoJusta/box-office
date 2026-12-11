import io, json, os, re, sys
sys.path.insert(0, 'scripts')
import update as u
import openpyxl
st = u.Store()
page = u.get('https://www.ica-ip.pt/pt/downloads/box-office/').decode('utf-8', 'replace')
links = sorted(set(re.findall(r'[^"\']*rankings_\d{4}[^"\']*\.xlsx', page)), key=lambda x: re.search(r'rankings_(\d{4})', x).group(1))
url = links[-1] if links[-1].startswith('http') else 'https://www.ica-ip.pt' + links[-1]
wb = openpyxl.load_workbook(io.BytesIO(u.get(url)), data_only=True)
for name, fn in (('nacionais', lambda: u.nationals(st, wb)), ('historico', lambda: u.history(st, wb)), ('estreias', lambda: u.upcoming(st))):
    try:
        fn()
        print('@@' + name + '@@' + open(name + '.json', encoding='utf-8').read().strip())
    except Exception as e:
        import traceback
        print('FALHOU', name, traceback.format_exc()[-900:])
for l in u.log:
    print('LOG', l)
