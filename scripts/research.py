"""Incremental public research for ESB Radar. Only the rendered fields are retained."""
import html
import json
import math
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

TP = 'https://www.tpex.org.tw/openapi/v1/'
TW = 'https://www.twse.com.tw/'
DETAIL = 'https://www.tpex.org.tw/www/zh-tw/company/emergingDetail?code={}&response=json'
NEWS = 'https://mops.twse.com.tw/mops/api/t05st02'
ESB = 'https://mis.tpex.org.tw/ib150news.aspx'
APPLY = TW + 'rwd/zh/company/applylisting?response=json'
SALE = TW + 'announcement/publicForm?response=json&yy='
TZ = timezone(timedelta(hours=8))
WITHDRAW = r'撤件|自撤|撤回|退件|撤銷申請|不同意上市|不予上市|終止審查|不予核准'


def read_url(url, body=None, timeout=12):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
        headers={'User-Agent': 'Mozilla/5.0 (compatible; ESB-Radar/6.0)',
                 'Content-Type': 'application/json' if body else 'text/plain'})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return res.read().decode('utf-8-sig')


def get(url, body=None, timeout=12):
    return json.loads(read_url(url, body, timeout))


def clean(value):
    s = html.unescape(re.sub('<[^>]+>', ' ', str(value or '')))
    return ' '.join(s.replace('<', '＜').replace('>', '＞').split())


def iso(s):
    s = str(s or '').strip()
    m = re.fullmatch(r'(\d{3,4})[./-](\d{1,2})[./-](\d{1,2})|(\d{3,4})(\d\d)(\d\d)', s)
    if not m:
        return ''
    y, mo, d = map(int, m.groups()[:3] if m[1] else m.groups()[3:])
    try:
        return date(y+1911 if y < 1000 else y, mo, d).isoformat()
    except ValueError:
        return ''


def num(x, factor=1):
    try:
        v = float(str(x).replace(',', '')) / factor
        if math.isfinite(v):
            return round(v, 6)
    except (ValueError, TypeError):
        pass


def symbol(x):
    c = str(x or '').strip()
    return c if re.fullmatch('[0-9]{4,6}', c) else ''


def require(ok, why='missing data or changed schema'):
    if not ok:
        raise ValueError(why)


def offer_price(value):
    """A blank, zero or non-numeric field is not a published offer price."""
    raw = clean(value)
    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?', raw):
        return ''
    number = num(raw)
    return f'{number:,.6f}'.rstrip('0').rstrip('.') if number and number > 0 else ''


def twse(url, column, label, expected=()):
    j = get(url)
    require(j.get('stat','').lower() == 'ok' and label in j['fields'][column] and j['data'])
    for index, prefix in expected:
        require(clean(j['fields'][index]).startswith(prefix), 'Changed TWSE price column')
    return j['data']


def applications(today):
    rows = twse(APPLY, 3, '申請日期')
    result = {}
    for x in rows:
        c, ap, listed, note = symbol(x[1]), iso(x[3]), iso(x[9]), clean(x[12])
        if not c or not ap or ap < str(today.year-2) or (listed and listed < str(today.year-1)):
            continue
        if c not in result or ap > result[c][2]:
            result[c] = [c,clean(x[2]),ap,iso(x[6]),iso(x[7]),iso(x[8]),listed,
                         clean(x[10]),clean(x[11]),note,bool(re.search(WITHDRAW,note))]
    require(len(result) >= 8)
    return list(result.values())


def sales(yr):
    result = {}
    for x in twse(SALE+str(yr), 4, '發行市場', [(9,'承銷價'),(10,'實際承銷價'),(-1,'取消')]):
        if not symbol(x[3]) or not re.search(r'初上[市櫃]', x[4]) or clean(x[-1]):
            continue
        c = str(x[3])
        start, end, draw, day = map(iso, [x[5],x[6],x[1],x[11]])
        if not start or not end or not draw or start > end or end > draw:
            continue
        if c in result and result[c][4] > draw:
            continue
        provisional, confirmed = offer_price(x[9]), offer_price(x[10])
        # Index 6 is the legacy display value. Only index 10 proves confirmation.
        result[c] = [c,clean(x[2]),start,end,draw,day,confirmed or provisional,
                     provisional,clean(x[4]),clean(x[12]),confirmed]
    return list(result.values())


def table(s):
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', s, re.I|re.S):
        yield [clean(c) for c in re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.I|re.S)]


def emerging():
    page = read_url(ESB)
    require('市場公告' in page and '公告內容' in page)
    result, count = {}, 0
    for row in table(page):
        if len(row)!=4 or not iso(row[0]):
            continue
        count += 1
        if '開始交易' not in row[2] and '新掛牌' not in row[3]:
            continue
        m = re.search(r'(\d{3,4}[./-]\d{1,2}[./-]\d{1,2})\s*興櫃新掛牌股票[：:]\s*(.+?)\s*[(（](\d{4,6})[)）]',row[3])
        if m and iso(m[1]) and m[3] not in result:
            result[m[3]] = [m[3],clean(m[2]),iso(m[1]),'',iso(row[0])]
    require(count)
    return list(result.values())


def profiles():
    out = {}
    for r in get(TP+'mopsfin_t187ap03_R'):
        c = symbol(r.get('SecuritiesCompanyCode'))
        if not c or not r.get('CompanyName'):
            continue
        cap = num(r.get('Paidin.Capital.NTDollars'),1e8)
        web = clean(r.get('WebAddress'))
        if web and '://' not in web:
            web = 'https://'+web
        item = dict(name=clean(r['CompanyName']), chair=clean(r.get('Chairman')),
            since=iso(r.get('DateOfIncorporation')),listed=iso(r.get('DateOfListing')),
            capital=f'{cap:,.2f} 億元' if cap else '',asOf=iso(r.get('Date')))
        if re.fullmatch(r'https?://[\w.-]+\.[\w.-]+(?:/[^\s"<>]*)?',web,re.I):
            item['site'] = web
        out[c] = {k:v for k,v in item.items() if v}
    require(len(out)>200)
    return out


def period(y,q):
    if not str(y).isdigit() or str(q) not in ('1','2','3','4'):
        return ''
    y = int(y)
    if y < 1000:
        y += 1911
    return str(y) if int(q)==4 else f'{y%100:02}Q{q}'


def report(k, eps, rev, gross, op, profit):
    def rate(x):
        return round(100*x/rev,2) if rev and rev>0 and x is not None else None
    return [k,eps,rate(gross),rate(op),num(rev,100000),num(profit,100000)]


def statements(industry):
    out = {}
    rows = get(TP+'mopsfin_t187ap06_U_'+industry)
    require(isinstance(rows,list) and rows and '年度' in rows[0])
    for r in rows:
        c = symbol(r.get('SecuritiesCompanyCode') or r.get('公司代號'))
        k = period(r['年度'], r['季別'])
        if not c or not k:
            continue
        def field(*keys):
            return next((num(r[a]) for a in keys if num(r.get(a)) is not None),None)
        row = report(k,field('基本每股盈餘（元）','基本每股盈餘(元)'),field('營業收入','收益','收入','淨收益'),
            field('營業毛利（毛損）淨額','營業毛利（毛損）'),field('營業利益（損失）','營業利益'),
            field('本期淨利（淨損）','本期稅後淨利（淨損）'))
        if any(x is not None for x in row[1:]):
            out[c]=row
    require(industry!='ci' or out)
    return out


def detail(c):
    tables = get(DETAIL.format(c),timeout=6)['tables']
    require(tables[0]['title'].split()[0]==c)
    info = dict(zip(tables[1]['fields'],tables[1]['data'][0]))
    intro = clean(re.split(r'<a\b',info.get('主要經營業務',''),flags=re.I)[0])
    statement = None
    for t in tables:
        if '綜合損益表' not in t['title']:
            continue
        m = re.search(r'(\d+)年第([1234])季', t['fields'][1])
        if not m:
            continue
        f = {clean(r[0]).replace(' ',''):num(r[1]) for r in t['data'] if len(r)>1}
        statement = report(period(*m.groups()),f.get('基本每股盈餘(元)'),f.get('營業收入'),
            f.get('營業毛利淨額'),f.get('營業利益'),f.get('本期淨利'))
    require(intro or statement)
    return intro,statement


def revenue(rows):
    out={}
    for r in rows:
        c = symbol(r.get('公司代號'))
        ym = str(r.get('資料年月',''))
        v = num(r.get('營業收入-當月營收'),100000)
        if c and re.fullmatch(r'\d{3}(0[1-9]|1[012])',ym) and v is not None:
            label = f'{(int(ym[:3])+1911)%100:02}/{ym[3:]}'
            out[c]=[label,v,num(r.get('營業收入-上月比較增減(%)')),num(r.get('營業收入-去年同月增減(%)')),
                    num(r.get('累計營業收入-當月累計營收'),100000),num(r.get('累計營業收入-前期比較增減(%)'))]
    require(out)
    return out

def daily(d):
    p = dict(year=str(d.year-1911),month=f'{d.month:02}',day=f'{d.day:02}')
    reply = get(NEWS,p,10)
    if d.weekday()>=5 and reply.get('code')==406 and '查無' in reply.get('message',''):
        return []
    require(reply.get('code')==200 and isinstance(reply['result']['data'],list))
    return reply['result']['data']


def key_for(x):
    return str(x[2])+'-'+iso(x[0])+'-'+str(x[5]['parameters']['serialNumber'])


def candidates(rows):
    result={}
    for x in rows:
        if len(x)<6 or not isinstance(x[5],dict) or x[5].get('apiName')!='t05st02_detail':
            continue
        p=x[5].get('parameters') or {}
        if p.get('marketKind') not in ('rotc','otc','pub') or not symbol(x[2]) or not iso(x[0]):
            continue
        title=re.sub(r'\s+','',x[4])
        if re.search('私募|補辦公開發行|子公司|代孫公司|境外上市|海外上市',title):
            continue
        if ('董事會' in title and re.search('上[市櫃]|重大決議|重要決議|決議事項',title)) or re.search('申請.{0,30}上[市櫃]|轉上市',title):
            if not re.search('現金增資|過額配售|承銷|內控專審|延長|展延|競價拍賣|上市櫃公司|登錄興櫃前|終止興櫃|買回股份',title):
                result[key_for(x)]=x
    return result


def decision(title,body=''):
    title=re.sub(r'\s+','',title)
    if '董事會' not in title or re.search('私募|補辦公開發行|子公司|現金增資|內控|承銷|海外|延長|撤銷|取消|撤回|暫緩|未通過|不通過|不申請|不予|暫停|終止|更正前',title):
        return None
    for line in [title]+re.split('[。；;]',re.sub(r'\s+','',body)):
        if not re.search('董事會.{0,18}(決議|通過|同意)|^.{0,10}(通過|決議|同意)',line):
            continue
        if re.search('私募|補辦公開發行|子公司|終止|申請撤|申請停止|未通過|不通過|暫緩|撤銷|不予|取消|撤回|停止|延長|展延|外國|海外|現金增資|承銷|內控|不申請|尚未|擬提報董事會|終止|上市櫃公司|非屬',line):
            continue
        m=re.search(r'(?:申請|轉申請|送件).{0,42}?(上市(?:或上櫃|（櫃）|\(櫃\)|櫃)?|上櫃(?:或上市)?|創新板|股票櫃檯買賣)|上櫃轉上市',line)
        if not m or re.search('召開|召集|討論事項|擬申請.{0,8}延期|銀行|授信|補充說明本公司已',line):
            continue
        target=m[1] or '上市'
        market='上市' if target in ('上市','創新板') else '上櫃' if target in ('上櫃','股票櫃檯買賣') else '上市或上櫃'
        return market,clean(line[max(0,m.start()-32):m.end()+36])
    return None


def notice(x):
    title=clean(x[4])
    hit=decision(title)
    if not hit:
        if '董事會' not in title and '申請' not in title:
            return None
        j=get(NEWS+'_detail',x[5]['parameters'],7)['result']
        require(str(j['companyId'])==str(x[2]) and j['data'])
        detail_row=next(r for r in j['data'] if str(r[0])==str(x[5]['parameters']['serialNumber']) and iso(r[1])==iso(x[0]))
        body = str(detail_row[9])
        if '董事會' not in title and '董事會' in body:
            title_for_match = '董事會事項'
        else:
            title_for_match = title
        hit = decision(title_for_match,body)
    if hit and not (x[5]['parameters']['marketKind']=='otc' and hit[0]=='上櫃'):
        return dict(code=str(x[2]),name=clean(x[3]),date=iso(x[0]),title=title,
                    market=hit[0],evidence=hit[1],kind=x[5]['parameters']['marketKind'])


def scan(out,today,days,clock):
    rows=[]
    success=[]
    missing=[]
    for d in days:
        try:
            rows.extend(daily(d))
            success.append(d.isoformat())
        except Exception as exc:
            print("::warning::MOPS",d,type(exc).__name__)
            missing.append(d.isoformat())
        time.sleep(.4)
    require(success and rows)
    require(any(len(x)>5 and iso(x[0]) and isinstance(x[5],dict) and x[5].get('apiName') for x in rows))
    # Surface issuer announcements as leads. A headline alone never assigns a theme.
    signals=out.setdefault('topicSignals',{})
    cutoff=(today-timedelta(days=30)).isoformat()
    for code in list(signals):
        if signals[code][0]<cutoff:
            del signals[code]
    for x in rows:
        if len(x)<5 or not symbol(x[2]) or not iso(x[0]):
            continue
        code=symbol(x[2])
        subject=clean(x[4])[:200]
        if (code in out.get('profiles',{}) and iso(x[0])>=cutoff
            and iso(x[0])>=signals.get(code,[''])[0]
            and re.search('新產品|量產|送樣|驗證|認證|獲准|策略合作|技術合作|授權合約|臨床試驗|藥證|擴產|新廠|重大訂單|CPO|矽光子|液冷|機器人|無人機',subject,re.I)):
            signals[code]=[iso(x[0]),subject]
    hits=out.setdefault('decisions',{})
    checked=out.setdefault('checked',{})
    backlog=out.setdefault('pending',{})
    for key,x in candidates(rows).items():
        if checked.get(key)!=clean(x[4]):
            backlog[key]=[x[0],x[1],x[2],clean(x[3]),clean(x[4]),x[5]]
    def priority(pair):
        key, x = pair
        return not decision(x[4]), iso(x[0]) < str(today-timedelta(6)), key
    for key,x in sorted(backlog.items(),key=priority)[:28]:
        if time.monotonic()>clock:
            break
        try:
            item=notice(x)
            if item:
                hits[key]=item
            else:
                hits.pop(key,None)
            checked[key]=clean(x[4])
            del backlog[key]
        except Exception as exc:
            print('::warning::MOPS detail',key,type(exc).__name__)
        time.sleep(.4)
    out['checked']={k:v for k,v in checked.items() if k.split('-',1)[1][:10]>=(today-timedelta(16)).isoformat()}
    out['decisions']={k:v for k,v in hits.items() if v['date']>=(today-timedelta(365)).isoformat()}
    out['missed']=missing
    out['lastNews']=max(success)
    out['newsStart']=min(out.get('newsStart',min(success)),min(success))
    return len(out['decisions'])


def refresh(previous, stocks, revenues=None, today=None, bootstrap=None, batch=26, pipeline=None):
    """Update each feed separately. The previous successful values survive outages."""
    today=today or datetime.now(TZ).date()
    stamp=today.isoformat()
    clock=time.monotonic()+325
    out=json.loads(json.dumps(previous))
    status=out.setdefault('status',{})
    def run(key, fn):
        prior=status.get(key,{})
        try:
            require(time.monotonic()<clock,'time budget')
            value=fn()
            status[key]={'date':stamp,'count':value if isinstance(value,int) else len(value)}
            print(key,status[key])
            return value
        except Exception as exc:
            status[key]={**prior,'failed':stamp}
            print(f'::warning::{key} kept last data ({type(exc).__name__})')
            return None

    apps=run('apps',lambda:applications(today))
    if apps:
        out['apps']=apps
    esb=run('esb',emerging)
    if esb is not None:
        em={r[0]:r for r in out.get('esb',[]) if r[2]>=str(today.year-1)}
        em.update({r[0]:r for r in esb})
        out['esb']=sorted(em.values(),key=lambda row:row[2])
    years=out.setdefault('sales',{})
    for yr in [today.year]+([today.year-1] if today.month==1 else []):
        rows=run('sale'+str(yr),lambda:sales(yr))
        if rows is not None:
            years[str(yr)]=rows
    out['sales']={k:v for k,v in years.items() if int(k)>=today.year-1}
    if pipeline is not None:
        import listing_dates
        result=run('listing',lambda:listing_dates.build(out,pipeline,today,run))
        if result is not None:
            out['listing']=result

    profiles_map=out.setdefault('profiles',{})
    fresh=run('profiles',profiles)
    if fresh:
        for c,v in fresh.items():
            obj=profiles_map.setdefault(c,{})
            if v.get('asOf','')>=obj.get('asOf',''):
                obj.update(v)
    reports=out.setdefault('reports',{})
    for industry in ('ci','basi','bd','fh','ins','mim'):
        rows=run('fin_'+industry,lambda:statements(industry))
        for c,row in (rows or {}).items():
            reports.setdefault(c,{})[row[0]]=row
    rev=run('rev',lambda:revenue(revenues or get(TP+'t187ap05_R')))
    for c,row in (rev or {}).items():
        history=out.setdefault('revenue',{}).setdefault(c,{})
        history[row[0]]=row
        for k in sorted(history)[:-12]:
            del history[k]

    if bootstrap is not None:
        days=bootstrap
    else:
        last=date.fromisoformat(out.get('lastNews',str(today-timedelta(5))))
        days=[today-timedelta(i) for i in range(min(12,max(4,(today-last).days+2)))]
        days+= [date.fromisoformat(d) for d in out.get('missed',[]) if d>=str(today-timedelta(14))]
        days=sorted(set(days),reverse=True)
    run('news',lambda:scan(out,today,days,clock))
    if out.get('pending') or out.get('missed'):
        status['news']['partial']=True

    # Stagger individual company calls. Prioritize new listings and oldest checks.
    def details():
        codes=[s['code'] for s in stocks if symbol(s['code'])]
        tried=out.setdefault('tried',{})
        volume={s['code']:s['turnoverWan'] for s in stocks}
        codes.sort(key=lambda c:(tried.get(c,''),-volume[c]))
        count=0
        for c in codes[:batch]:
            if time.monotonic()>clock or (count==0 and codes.index(c)>=4):
                break
            tried[c]=stamp
            try:
                intro,stmt=detail(c)
                if intro:
                    profiles_map.setdefault(c,{}).update(intro=intro,introDate=stamp)
                if stmt and stmt[0] and any(v is not None for v in stmt[1:]):
                    reports.setdefault(c,{}).setdefault(stmt[0],stmt)
                count+=1
            except Exception as exc:
                print('detail skipped',c,type(exc).__name__)
            time.sleep(.8)
        require(count)
        return count
    run('detail',details)
    out['date']=stamp
    return out
