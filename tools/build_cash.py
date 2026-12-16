import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, numpy as np, json, re
from datetime import datetime, date
from collections import defaultdict
from utils import *

import sys
UP = sys.argv[1].rstrip('/') + '/'
OUT = sys.argv[2].rstrip('/') + '/'
TODAY = date.today().isoformat()
P = 'SKI_Cash_Management_Report_-_'

def dump(name, obj):
    with open(OUT + name, 'w') as f:
        json.dump(obj, f, ensure_ascii=False)

def load_daily(fname):
    df = pd.read_csv(UP + P + fname, skiprows=1)
    df.columns = [c.strip() for c in df.columns]
    df = df[df['Tanggal'].notna()].copy()
    df['date'] = df['Tanggal'].apply(to_iso)
    return df[df['date'].notna()].copy()

# ---------- 1. omzetRaw ----------
om = load_daily('data_omset.csv')
omzetRaw = sorted([{'date': r['date'], 'bruto': idn_num(r.get('Pendapatan Bruto')), 'diskon': idn_num(r.get('Diskon')),
                    'netto': idn_num(r.get('Pendapatan Netto')), 'cost': idn_num(r.get('Cost')), 'gp': idn_num(r.get('GP'))}
                   for _, r in om.iterrows()], key=lambda x: x['date'])

# ---------- 2. budgetRaw (legacy: cost <- GP column, gp = 0.0) ----------
bd = load_daily('data_budget_omset.csv')
budgetRaw = sorted([{'date': r['date'], 'bruto': idn_num(r.get('Pendapatan Bruto')), 'diskon': idn_num(r.get('Diskon')),
                     'netto': idn_num(r.get('Pendapatan Netto')), 'cost': idn_num(r.get('GP')), 'gp': 0.0}
                    for _, r in bd.iterrows()], key=lambda x: x['date'])

# ---------- 3. saldoRaw ----------
sd = load_daily('data_saldo.csv')
saldoRaw = sorted([{'date': r['date'], 'saldoAwal': idn_num(r.get('Saldo Awal')), 'debit': idn_num(r.get('Debit')),
                    'kredit': idn_num(r.get('Kredit')), 'saldoAkhir': idn_num(r.get('Saldo Akhir')),
                    'saldoTersedia': idn_num(r.get('Saldo Tersedia'))} for _, r in sd.iterrows()], key=lambda x: x['date'])
cand = [s['date'] for s in saldoRaw if (s['debit'] or s['kredit'])]
lastActualSaldo = sorted(cand)[-1] if cand else saldoRaw[0]['date']

# ---------- 4. cashProjRaw (entitas SKI exact; realCashOut = next day's Budget1) ----------
ch = load_daily('data_cash.csv')
ch['ent'] = ch['Entitas'].apply(lambda v: sval(v))
ch = ch[ch['ent'] == 'SKI'].sort_values('date').reset_index(drop=True)
b1 = ch['Budget1'].apply(idn_num).tolist(); n = len(ch)
cashProjRaw = [{'date': ch['date'][i], 'budgetCashIn': idn_num(ch['Budget'][i]), 'realCashIn': idn_num(ch['Realisasi'][i]),
                'budgetCashOut': b1[i], 'realCashOut': b1[i+1] if i+1 < n else 0.0} for i in range(n)]

# ---------- 5. cfDetailRaw ----------
cf = pd.read_csv(UP + P + 'link_cash_flow26.csv', header=None)
cf = cf.where(pd.notna(cf), None)
def cc(v):
    if v is None: return None
    if isinstance(v, float) and pd.isna(v): return None
    if isinstance(v, np.floating): return float(v)
    if isinstance(v, np.integer): return int(v)
    return v
cfDetailRaw = [[cc(c) for c in row] for row in cf.values.tolist()]

for nm, ob in [('omzetRaw', omzetRaw), ('budgetRaw', budgetRaw), ('saldoRaw', saldoRaw), ('cashProjRaw', cashProjRaw),
               ('cfDetailRaw', cfDetailRaw), ('lastActualSaldo', lastActualSaldo)]:
    dump(nm + '.json', ob)
print("omzetRaw", len(omzetRaw), omzetRaw[0]['date'], '->', omzetRaw[-1]['date'])
print("budgetRaw", len(budgetRaw), "| saldoRaw", len(saldoRaw), "lastActualSaldo", lastActualSaldo)
print("cashProjRaw", len(cashProjRaw), "| cfDetailRaw", len(cfDetailRaw), "x", len(cfDetailRaw[0]))

# ---------- 6. SCHED (port of dmBuildSched) ----------
sc = load_daily('data_schedule1.csv')
items = []
for _, r in sc.iterrows():
    rinc = sval(r.get('Rincian'))
    if not rinc: continue
    budget = idn_num(r.get('Budget')); rr = r.get('Realisasi')
    has_real = not (pd.isna(rr) or str(rr).strip() == '')
    real = idn_num(rr) if has_real else 0.0
    month = None
    try:
        mv = r.get('Month')
        if not pd.isna(mv): month = int(idn_num(mv))
    except: pass
    items.append({'date': r['date'], 'rincian': rinc, 'budget': budget, 'realisasi': real, 'has_realisasi': has_real,
                  'month': month, 'kelompok': sval(r.get('Kelompok')),
                  'budgetType': sval(r.get('Budget/Non Budget')) or 'Budget',
                  'variance': (real - budget) if has_real else None})
MN = ['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des']
cands = sorted([it['date'] for it in items if it['date'] <= TODAY and it['has_realisasi']])
last_actual_date = cands[-1] if cands else TODAY
lastDt = datetime.strptime(last_actual_date, '%Y-%m-%d')
mAgg = defaultdict(lambda: {'budget': 0.0, 'realisasi': 0.0, 'count': 0, 'countRealized': 0})
for it in items:
    if it['month'] is None: continue
    a = mAgg[it['month']]; a['budget'] += it['budget']; a['count'] += 1
    if it['has_realisasi']: a['realisasi'] += it['realisasi']; a['countRealized'] += 1
monthly = []
for m in range(1, 13):
    a = mAgg.get(m, {'budget': 0.0, 'realisasi': 0.0, 'count': 0, 'countRealized': 0})
    el = lastDt >= datetime(2026, m, 1)
    var = (a['realisasi'] - a['budget']) if a['countRealized'] > 0 else 0.0
    ach = (a['realisasi'] / a['budget'] * 100.0) if a['budget'] else 0.0
    monthly.append({'monthNum': m, 'month': MN[m-1], 'budget': a['budget'], 'realisasi': a['realisasi'],
                    'variance': var if el else 0.0, 'achievementPct': ach if el else 0.0,
                    'count': a['count'], 'countRealized': a['countRealized'], 'isElapsed': el})
kAgg = defaultdict(lambda: {'budget': 0.0, 'realisasi': 0.0, 'count': 0})
for it in items:
    if not it['kelompok']: continue
    a = kAgg[it['kelompok']]; a['budget'] += it['budget']; a['count'] += 1
    if it['has_realisasi']: a['realisasi'] += it['realisasi']
kelompok = sorted([{'kelompok': k, 'budget': a['budget'], 'realisasi': a['realisasi'], 'variance': a['realisasi'] - a['budget'],
                    'count': a['count'], 'achievementPct': (a['realisasi'] / a['budget'] * 100.0) if a['budget'] else 0.0}
                   for k, a in kAgg.items()], key=lambda x: -x['budget'])
ytd_b = sum(it['budget'] for it in items if it['date'] <= TODAY)
ytd_r = sum(it['realisasi'] for it in items if it['has_realisasi'] and it['date'] <= TODAY)
bfy = sum(it['budget'] for it in items)
SCHED = {'items': items, 'last_actual_date': last_actual_date, 'monthly': monthly, 'kelompok': kelompok,
         'ytd_budget': ytd_b, 'ytd_realisasi': ytd_r, 'budget_full_year': bfy, 'variance_full_year': ytd_r - bfy,
         'achievement_full_year': (ytd_r / bfy * 100.0) if bfy else 0.0,
         'total_items': len(items), 'total_realized': sum(1 for it in items if it['has_realisasi'])}
dump('SCHED.json', SCHED)
print("SCHED items", len(items), "realized", SCHED['total_realized'], "last_actual", last_actual_date, "ytd_budget", f"{ytd_b:,.0f}", "ytd_real", f"{ytd_r:,.0f}")


# ---------- 9. P&L ----------
lr = pd.read_csv(UP + P + 'data_lr.csv'); lr.columns = [c.strip() for c in lr.columns]
lr = lr[lr['Rincian'].notna()].copy()
def princ(r):
    m = re.match(r'^(\d+)_Actual_(.+)$', str(r).strip())
    return (int(m.group(1)), m.group(2).strip()) if m else (None, str(r).strip())
lr['code'], lr['label'] = zip(*lr['Rincian'].apply(princ))
lr = lr[lr['code'].notna()].copy(); lr['code'] = lr['code'].astype(int)
lr['month'] = lr['Tanggal'].apply(lambda t: (lambda iso: int(iso[5:7]) if iso else None)(to_iso(t)))
lr['year'] = lr['tahun'].astype(int)
lr['val'] = lr['Total'].apply(idn_num) * 1e6
HL = {3, 5, 13, 14, 16, 20, 21, 24}
aorder, seen = [], set()
for _, r in lr.sort_values('code').iterrows():
    if r['code'] not in seen:
        seen.add(r['code']); aorder.append({'code': int(r['code']), 'label': r['label'], 'highlight': int(r['code']) in HL})
pdata = {}
for (y, m), g in lr.groupby(['year', 'month']):
    if m is None or pd.isna(m): continue
    pdata[f"{int(y)}-{int(m)}"] = {r['label']: float(r['val']) for _, r in g.iterrows()}
dump('pnlData.json', {'accountOrder': aorder, 'years': sorted(lr['year'].unique().tolist()), 'data': pdata})
print("PNL accounts", len(aorder), "periods", len(pdata))

# ---------- 10. LPK ----------
lp = pd.read_csv(UP + P + 'data_lpk.csv'); lp.columns = [c.strip() for c in lp.columns]
meta = ['Laporan bulanan', 'Account1', 'Account2', 'No Akun', 'Nama Akun']
mcols = [c for c in lp.columns if c not in meta]
lp = lp[lp['Nama Akun'].notna()]
SUB = {'Aset Lancar', 'Aset Tetap', 'Total Aset', 'Liabilitas Lancar', 'Liabilitas Tidak Lancar', 'Total Liabilitas', 'Ekuitas', 'Total Liabilitas & Ekuitas'}
subrows, detail = {}, []
for _, r in lp.iterrows():
    vals = {c: idn_num(r[c]) for c in mcols}
    lap, a1, nm = sval(r.get('Laporan bulanan')), sval(r.get('Account1')), sval(r['Nama Akun'])
    if lap != 'Prive' and a1 == '' and lap == '' and nm in SUB:
        subrows[nm] = vals
    else:
        if lap == 'Prive' and a1 == '': a1 = 'Equities'
        detail.append({'laporanBulanan': lap, 'account1': a1, 'account2': sval(r.get('Account2')),
                       'noAkun': sval(r.get('No Akun')), 'namaAkun': nm, 'values': vals})
tle = subrows.get('Total Liabilitas & Ekuitas', {})
pop = [c for c in mcols if tle.get(c, 0.0) != 0.0]
latestMonth = pop[-1] if pop else mcols[0]; li = mcols.index(latestMonth)
yy = int(latestMonth.split(' ')[1]); dcol = f"Des {yy-1:02d}"
si_ = mcols.index(dcol) if dcol in mcols else max(0, li - 6)
mw = mcols[si_:li+1]; mfull = mcols[:li+1]
for d in detail: d['latest'] = d['values'].get(latestMonth, 0.0)
LPK = {'months': mw, 'monthsFull': mfull, 'latestMonth': latestMonth, 'detail': detail,
       'subtotals': {k: {m: subrows.get(k, {}).get(m, 0.0) for m in mw} for k in SUB},
       'subtotalsFull': {k: {m: subrows.get(k, {}).get(m, 0.0) for m in mfull} for k in SUB}}
dump('LPK.json', LPK)
print("LPK latestMonth", latestMonth, "window", mw[0], '->', mw[-1], "detail", len(detail),
      "Total Aset", f"{LPK['subtotals']['Total Aset'][latestMonth]:,.0f}", "TL&E", f"{LPK['subtotals']['Total Liabilitas & Ekuitas'][latestMonth]:,.0f}")

# ---------- 11. CP literal ----------
stv = {s['date']: s['saldoTersedia'] for s in saldoRaw}
cashDaily = [{**r, 'saldoTersedia': stv.get(r['date'], 0.0)} for r in sorted(cashProjRaw, key=lambda x: x['date'])]
cc_ = sorted([r['date'] for r in cashDaily if r['date'] <= TODAY and (r['budgetCashIn'] or r['realCashIn'] or r['budgetCashOut'] or r['realCashOut'])])
onet = {r['date']: r['netto'] for r in omzetRaw}
oc_ = sorted([d for d, v in onet.items() if d <= TODAY and v != 0])
CP = {'cashDaily': cashDaily, 'saldoDaily': saldoRaw, 'scheduleItems': items, 'omzetNettoDaily': onet,
      'lastActualCash': cc_[-1] if cc_ else None, 'lastActualOmzet': oc_[-1] if oc_ else None, 'lastActualSaldo': lastActualSaldo}
dump('CP.json', CP)
print("CP lastActualCash", CP['lastActualCash'], "lastActualOmzet", CP['lastActualOmzet'], "lastActualSaldo", lastActualSaldo)
