"""Official daily TWSE and TPEx traded value / shares for the peer watchlist."""
import json
import urllib.request
import time
import re
from pathlib import Path

URLS = {
    '上市': 'https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={compact}&type=ALLBUT0999&response=json',
    '上櫃': 'https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes?date={date}&response=json'
}

def fetch_day(market, day):
    compact = day.replace('-', '')
    url = URLS[market].format(compact=compact, date=day.replace('-', '/'))
    req = urllib.request.Request(url, headers={'User-Agent':'ESB-Radar/1.0 market research'})
    with urllib.request.urlopen(req, timeout=22) as stream:
        raw = json.load(stream)
    if raw['date'] != compact or raw['stat'].lower() != 'ok':
        raise ValueError('stale exchange response')
    tab = max(raw['tables'], key=lambda t:len(t.get('data', [])))
    header = tab['fields']
    vi = header.index('成交股數')
    ai = next(i for i,k in enumerate(header) if k.startswith('成交金額'))
    result = {}
    for row in tab['data']:
        code = row[0].strip()
        if not re.fullmatch('[1-9][0-9]{3}',code):
            continue
        try:
            v, a = [int(str(row[i]).replace(',', '')) for i in (vi, ai)]
        except ValueError:
            continue
        if v>0 and a>0:
            result[code] = [row[1].strip(), round(a/v,4)]
    if len(result)<400:
        raise ValueError('incomplete market')
    return result

# 60 sessions of rotation plus the 60-session return at the start, inclusive.
HISTORY_SIZE = 121
ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
CATALOG = ROOT / 'scripts' / 'industry_catalog.json'
OUTPUT = DOCS / 'industry.json'

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def infer(text, rows):
    # High-specificity product rules only. Never promote an issuer to a hot theme automatically.
    patterns = [
        ('探針卡', '7815'), ('液冷散熱|冷卻液分配', '7892'),
        ('矽光子.*(?:晶片|積體電路)', '7415'), ('光纖連接|光纖跳', '6820'),
        ('光收發模組|光通訊模組', '7917'), ('特殊應用積體電路|ASIC設計', '7913'),
        ('半導體製程用化學|半導體特用化學', '7858'), ('無塵室.*工程', '7849'),
        ('真空濺鍍|真空鍍膜', '3644'), ('資安託管|網路安全|資安整合','7974'),
        ('鋰電池模組','7854'), ('太陽能電廠','7877'),('連鎖餐飲','7797'),
        ('幹細胞新藥','7729'), ('新藥研發|新藥開發','6696'), ('基因檢測','7725'),
        ('體外診斷','7548'), ('精密直線傳動','7942'), ('印刷電路板','6407'),
        ('電子支付','6035'), ('工業電腦','7939'),('電動車充電','7967')
    ]
    return next((rows[c]['path'] for p,c in patterns if re.search(p,text,re.I)), [])

def build(cache=None,offline=False):
    feed = read_json(DOCS / 'data.json')
    cat = read_json(CATALOG)
    archive = read_json(DOCS / 'research-v5.json')
    asof = feed['meta']['tradeDate']
    prior = read_json(OUTPUT) if OUTPUT.exists() else {}
    dates = read_json(DOCS / 'series' / '0.json')['dates'][-HISTORY_SIZE:]
    if dates[-1] != asof or len(dates)<HISTORY_SIZE or prior.get('date','') > asof:
        raise ValueError('Inconsistent history date')
    rows, points, peers, alerts = {}, {}, {}, {}
    changes = prior.get('changes',[])
    signals = dict(prior.get('alerts',{}))
    signals.update(feed.get('research',{}).get('topicSignals',{}))
    from datetime import date, timedelta
    earliest=(date.fromisoformat(asof)-timedelta(days=30)).isoformat()
    for s in feed['stocks']:
        c = s['code']
        b = {**archive.get(c,{}).get('b',{}), **feed['research'].get('profiles',{}).get(c,{})}
        desc = b.get('intro','')
        item = cat['rows'].get(c,{})
        if item.get('name') != s['name'] and item.get('name','').strip('*')!=s['name'].strip('*'):
            item = {}
        if not item:
            item = {'name':s['name'],'path':infer(desc,cat['rows']),'tags':{},'auto':True}
        row = dict(item)
        row['review'] = b.get('introDate',asof) if row.get('auto') else cat['date']
        if not row.get('url'):
            row['url']=archive.get(c,{}).get('brief') or 'https://www.tpex.org.tw/zh-tw/esb/listed/company-detail.html?code='+c
        old = prior.get('rows',{}).get(c)
        if old and any(old.get(k)!=row.get(k) for k in ['path','tags','note','url']):
            changes.append([asof,c,old.get('path'),row['path'],old.get('tags'),row['tags']])
        if old and old.get('desc') and desc and old['desc']!=desc:
            row['changed']=asof
        elif old and old.get('changed') and old.get('review')==row['review']:
            row['changed']=old['changed']
        row['desc']=desc
        rows[c]=row
        if c in signals and signals[c][0]>=earliest:
            alerts[c]=signals[c]
    for folder in range(8):
        history = read_json(DOCS / 'series' / f'{folder}.json')
        assert history['dates'][-HISTORY_SIZE:]==dates
        offset=len(history['dates'])-HISTORY_SIZE
        for c,series in history['stocks'].items():
            if c not in rows:
                continue
            block=[None]*HISTORY_SIZE
            for i,p,v,t in series:
                if i>=offset:
                    block[i-offset]=[p,v,t]
            points[c]=block
    if set(points)!=set(rows):
        raise ValueError('missing ESB history')
    history=prior.get('quotes',{})
    covered=prior.get('covered',{})
    deadline=time.monotonic()+85
    for day in reversed(dates[-61:]):
        done=covered.setdefault(day,[])
        for market in URLS:
            if market in done or offline or (not cache and time.monotonic()>deadline):
                continue
            try:
                src=read_json(cache/(market+day+'.json')) if cache else fetch_day(market,day)
                part={c:src[c]+[market] for c in cat['peers'] if c in src}
                if len(part)<20:
                    raise ValueError('too few peers')
                history.setdefault(day,{}).update(part)
                done.append(market)
            except Exception as exc:
                print('::warning::Peer quote unavailable',market,day,type(exc).__name__)
            if not cache:
                time.sleep(1.5)
    for c in cat['peers']:
        peers[c]=cat['rows'][c]
    out={'date':asof,'dates':dates,'rows':rows,'points':points,'peers':peers,'review':cat['date'],
         'alerts':alerts,'changes':changes[-500:],
         'quotes':{d:history.get(d,{}) for d in dates[-61:]},
         'covered':{d:covered.get(d,[]) for d in dates[-61:]}}
    tmp=OUTPUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8')
    tmp.replace(OUTPUT)
    print(asof,'Industry rows',len(rows),'Peers',len(out['quotes'][asof]),'Signals',len(alerts))
    return out

if __name__=='__main__':
    build()
