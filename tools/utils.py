import json, re
import pandas as pd
from datetime import datetime

def find_value_span(html, marker, start_from=0):
    idx = html.index(marker, start_from)
    i = idx + len(marker)
    while html[i] in ' \t\r\n':
        i += 1
    if html[i] not in '{[':
        raise ValueError(f"Expected {{ or [ after marker at pos {i}, got {html[i]!r}")
    open_ch = html[i]
    close_ch = '}' if open_ch == '{' else ']'
    depth = 0; in_str = False; esc = False
    start = i; j = i; n = len(html)
    while j < n:
        c = html[j]
        if in_str:
            if esc: esc = False
            elif c == '\\': esc = True
            elif c == '"': in_str = False
        else:
            if c == '"': in_str = True
            elif c == open_ch: depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return start, j + 1
        j += 1
    raise ValueError("Unbalanced braces")

def replace_value(html, marker, new_obj, start_from=0):
    s, e = find_value_span(html, marker, start_from)
    new_json = json.dumps(new_obj, ensure_ascii=False, allow_nan=False)
    return html[:s] + new_json + html[e:], s, s + len(new_json)

def get_value(html, marker, start_from=0):
    s, e = find_value_span(html, marker, start_from)
    return json.loads(html[s:e])

def find_srcdoc_span(content, start_search):
    idx = content.index('srcdoc="', start_search)
    q = idx + len('srcdoc="')
    j = q; n = len(content)
    while j < n:
        if content[j] == '"':
            if content[j-5:j] == '&quot;':
                j += 1; continue
            return q, j
        j += 1
    raise ValueError("no closing quote found")

def encode_srcdoc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')

def idn_num(x):
    if x is None: return 0.0
    if isinstance(x, float) and pd.isna(x): return 0.0
    if isinstance(x, (int, float)): return float(x)
    s = str(x).strip()
    if s == '' or s.lower() == 'nan': return 0.0
    s = s.replace('.', '').replace(',', '.')
    try: return float(s)
    except: return 0.0

def sval(v, default=''):
    if v is None or pd.isna(v): return default
    s = str(v).strip()
    return default if s.lower() == 'nan' else s

def to_iso(d):
    if d is None or pd.isna(d): return None
    s = str(d).strip()
    if s == '' or s.lower() == 'nan': return None
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y'):
        try: return datetime.strptime(s, fmt).strftime('%Y-%m-%d')
        except: pass
    try: return pd.to_datetime(s, dayfirst=True).strftime('%Y-%m-%d')
    except: return None
