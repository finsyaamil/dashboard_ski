"""Update index.html in-place from the 'SKI Cash Management Report' workbook (xlsx).
Usage: python3 -I update_data.py <report.xlsx> <index.html>
Only data blocks derived from the Cash Management Report are replaced
(omzet, budget, saldo, cash, cash flow, schedule, P&L, neraca/LPK, CP). AR/AP, SO, Inventory,
Sales Contribution, theme and structure are left untouched."""
import sys, os, json, csv, datetime, subprocess, tempfile, re, html as hm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils import *
import openpyxl, datetime as dt

XLSX, INDEX = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
M = ['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des']
work = tempfile.mkdtemp(prefix='ski_'); csvd = work + '/csv'; os.makedirs(csvd); outd = work + '/out'; os.makedirs(outd)

# 1. export needed sheets to CSV
wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
for sh in ['data_omset','data_budget_omset','data_saldo','data_cash','data_schedule1','link_cash_flow26','data_lr','data_lpk']:
    rows = []; blank = 0
    for ri, r in enumerate(wb[sh].iter_rows(values_only=True)):
        out = []
        for ci, v in enumerate(r):
            if v is None: out.append('')
            elif isinstance(v, dt.datetime):
                if sh == 'data_lpk' and ri == 0: out.append(f"{M[v.month-1]} {v.strftime('%y')}")
                elif sh == 'data_lpk' and ci == 3: out.append(v.strftime('%d.%m.%Y'))
                else: out.append(v.strftime('%Y-%m-%d'))
            elif isinstance(v, float) and v == int(v) and abs(v) < 1e15: out.append(str(int(v)))
            else: out.append(str(v))
        while out and out[-1] == '': out.pop()
        rows.append(out); blank = blank + 1 if not out else 0
        if blank > 50: break
    while rows and not rows[-1]: rows.pop()
    w = max(len(r) for r in rows)
    csv.writer(open(f'{csvd}/SKI_Cash_Management_Report_-_{sh}.csv', 'w', newline='')).writerows([r + [''] * (w - len(r)) for r in rows])
    print('exported', sh, len(rows))

# 2. build JSONs
subprocess.run([sys.executable, '-I', HERE + '/build_cash.py', csvd, outd], check=True)
J = lambda n: json.load(open(f'{outd}/{n}.json'))

html = open(INDEX, encoding='utf-8').read()
DATA = get_value(html, 'window.__DATA__ =')
sched = J('SCHED')
sched_ok = sched['total_items'] > 0          # sheet can contain #ERROR! -> keep previous schedule
for k in ['omzetRaw','budgetRaw','saldoRaw','cashProjRaw','cfDetailRaw','pnlData','lastActualSaldo']:
    DATA[k] = J(k)
if sched_ok: DATA['sched'] = sched
else: print('WARNING: data_schedule1 kosong/#ERROR -> schedule lama dipertahankan')
html, *_ = replace_value(html, 'window.__DATA__ =', DATA)
CP = J('CP')
if not sched_ok: CP['scheduleItems'] = get_value(html, 'const CP =')['scheduleItems']
html, *_ = replace_value(html, 'const CP =', CP)
bs_s, bs_e = find_srcdoc_span(html, 0)
bs = hm.unescape(html[bs_s:bs_e]); vs, ve = find_value_span(bs, 'window.__DATA__.lpk =')
bs = bs[:vs] + json.dumps(J('LPK'), ensure_ascii=False) + bs[ve:]
html = html[:bs_s] + encode_srcdoc(bs) + html[bs_e:]

# 3. timestamp
n = dt.datetime.now(dt.timezone(dt.timedelta(hours=7)))
stamp = f"{n.day} {M[n.month-1]} {n.year}, {n:%H:%M} WIB"
html, c = re.subn(r'(Diperbarui <b>)[^<]*(</b>)', r'\g<1>' + stamp + r'\g<2>', html); assert c == 1
open(INDEX, 'w', encoding='utf-8').write(html)
print('OK', stamp, '| omzet', J('omzetRaw')[-1]['date'], '| saldo', J('lastActualSaldo'), '| LPK', J('LPK')['latestMonth'])
