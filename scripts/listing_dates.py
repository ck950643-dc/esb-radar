"""Build the listing calendar from official exchange data. No external dependencies."""
import re
from datetime import date, timedelta
from statistics import median

import research as src

AUCTION = src.TW + 'announcement/auction?response=json&yy='
HOLIDAY = src.TW + 'rwd/zh/holidaySchedule/holidaySchedule?response=json&date='
OTC = 'https://www.tpex.org.tw/www/zh-tw/company/applicant?response=json&date='
MIN_CASES = 5


def auctions(year):
    j = src.get(AUCTION + str(year))
    f = j['fields']
    src.require(str(j['date'])==str(year),'Incorrect auction year')
    src.require(j['stat'].lower() == 'ok' and '撥券日期' in f[15] and '取消' in f[-1] and j['data'])
    # Do not substitute 最低投標價格 or 得標加權平均價格 for 實際承銷價格.
    actual = [i for i, field in enumerate(f) if src.clean(field).startswith('實際承銷價')]
    src.require(len(actual)==1 and '最低投標價' in f[10], 'Changed auction price fields')
    result = {}
    for x in j['data']:
        src.require(len(x)==len(f), 'Incomplete auction row')
        c = src.symbol(x[3])
        market = re.search('初(上市|上櫃)', x[5])
        if not c or not market or src.clean(x[-1]) or '增資' in x[5]:
            continue
        start, end, bid, day = map(src.iso,[x[7],x[8],x[1],x[15]])
        if not start or not end or not bid or not start <= end <= bid:
            continue
        if day and day < bid:
            continue
        key = market[1]+c
        if key not in result or start > result[key][1]:
            result[key] = [c,start,end,bid,day,market[1],src.clean(x[2]),src.clean(x[16]),
                           src.offer_price(x[10]),src.offer_price(x[actual[0]])]
    return list(result.values())


def exchange_holidays(year):
    entries = src.twse(HOLIDAY+str(year)+'0101',0,'日期')
    days = {src.iso(x[0]) for x in entries if not re.search('開始交易日|最後交易日|恢復交易日|補行交易',x[1])}
    days = sorted(d for d in days if d.startswith(str(year)+'-'))
    src.require(len(days)>=8, 'Wrong exchange calendar year')
    return days


def announcements():
    """The TPEx ESB termination bulletin explicitly names the destination and date."""
    page = src.read_url(src.ESB)
    src.require('市場公告' in page and '公告內容' in page)
    items = {}
    count = 0
    for row in src.table(page):
        if len(row)!=4 or not src.iso(row[0]):
            continue
        count += 1
        m = re.search(r'(\d{3,4}[./-]\d{1,2}[./-]\d{1,2})\s*興櫃公司.*?[（(](\d{4,6})[)）]\s*轉(上市|上櫃)掛牌',row[3])
        if m and src.iso(m[1]) and '終止交易' in row[2] and not re.search('取消|暫緩|延期',row[3]):
            items.setdefault(m[3]+m[2], [src.iso(m[1]),src.iso(row[0])])
    src.require(count)
    return items


def otc_records(year):
    t = src.get(OTC+str(year))['tables'][0]
    src.require('上櫃買賣日期' in t['fields'][9] and t['data'])
    records = []
    for x in t['data']:
        c, ap = src.symbol(x[1]), src.iso(x[3])
        if c and ap.startswith(str(year)+'-'):
            records.append([c,src.clean(x[2]),ap,*map(src.iso,x[6:10]),src.clean(x[10]),
                            src.clean(x[11]),src.clean(x[12]),bool(re.search(src.WITHDRAW,x[12]))])
    src.require(records)
    return records


def open_day(d, closures):
    return d.weekday()<5 and d.isoformat() not in closures.get(str(d.year),[])


def estimate(case, sample, stamp, closures):
    """Estimate from a matching milestone. Never advance a missed forecast to today."""
    for field in [5,4,3,2]:
        if not case[field]:
            continue
        start = date.fromisoformat(case[field])
        spans = [(date.fromisoformat(r[6])-date.fromisoformat(r[field])).days
                 for r in sample if r[field] and r[field] <= r[6] <= stamp and not r[10]]
        if len(spans)<MIN_CASES:
            continue
        wait = int(median(spans)+.5)
        target = start+timedelta(days=wait)
        while not open_day(target,closures):
            target += timedelta(days=1)
        return dict(day=target.isoformat(),tier='C',sample=len(spans),wait=wait,stage=field-2,
                    anchor=case[field],approx=str(target.year) not in closures)
    return {}


def resolve(market, row, sample, stamp, dates, issue, bid):
    code = row[0]
    if row[10]:
        return {}
    key = market+code
    bulletin = dates.get('notices',{}).get(key)
    values = {}
    if bulletin and bulletin[0] >= row[2] and (not row[6] or row[6]==bulletin[0]):
        values['mis'] = bulletin[0]
    if row[6]:
        values['register'] = row[6]
        if bulletin and bulletin[0] >= row[2]:
            values['mis'] = bulletin[0]
    if issue and issue[2]>=row[2] and issue[5]:
        values['sale'] = issue[5]
    if bid and bid[1]>=row[2] and bid[4]:
        values['auction'] = bid[4]
    if not values:
        return estimate(row,sample,stamp,dates['holidays']) if row[2] else {}
    origin = next(iter(values))
    # Where two provisional schedules differ use the newer round, with a visible warning.
    if origin=='sale' and 'auction' in values and bid[1]>issue[2]:
        origin='auction'
    return dict(day=values[origin],tier='A' if origin in ('mis','register') else 'B',
                origin=origin,sources=values,conflict=len(set(values.values()))>1)


def changes(prior, current, today, withdrawn, complete):
    stamp=today.isoformat()
    history=[x for x in prior.get('changes',[]) if x['at']>=str(today-timedelta(30))]
    for key,old in prior.get('dates',{}).items():
        if not old or old.get('tier') not in ('A','B') or old['day']<str(today-timedelta(7)):
            continue
        new=current.get(key,{})
        if new.get('tier')=='C':
            new={}
        if not new and (not complete or (key not in current and key not in withdrawn)):
            continue
        if old['day']==new.get('day'):
            continue
        change=dict(key=key,at=stamp,before=old['day'],after=new.get('day',''),
                    name=old.get('name',''),cause='撤件' if key in withdrawn else '日期調整' if new else '原日期撤下')
        if change not in history:
            history.append(change)
    return history[-100:]


def build(feed,pipeline,today,run):
    stamp=today.isoformat()
    prev=feed.get('listing',{})
    dates={k:dict(prev.get(k,{})) for k in ('notices','holidays','auctions','otc')}
    years=[today.year]
    if today.month==1:
        years.append(today.year-1)
    complete=True
    for year in years:
        bids=run('auction'+str(year),lambda:auctions(year))
        if bids is not None:
            dates['auctions'][str(year)]=bids
        else:
            complete=False
    for year in [today.year,today.year+1]:
        if year>today.year and today.month<10 and str(year) not in dates['holidays']:
            continue
        days=run('holiday'+str(year),lambda:exchange_holidays(year))
        if days:
            dates['holidays'][str(year)]=days
    for year in [today.year,today.year-1]:
        if year<today.year and str(year) in dates['otc'] and today.month>6:
            continue
        records=run('otcHistory'+str(year),lambda:otc_records(year))
        if records:
            dates['otc'][str(year)]=records
        elif year==today.year:
            complete=False
    notices=run('transfer',announcements)
    if notices is not None:
        dates['notices'].update(notices)
    else:
        complete=False
    for k in ('otc','auctions','holidays'):
        dates[k]={y:v for y,v in dates[k].items() if int(y)>=today.year-1}
    dates['notices']={k:v for k,v in dates['notices'].items() if v[0]>=str(today.year-1)}
    bids={x[5]+x[0]:x for y in sorted(dates['auctions']) for x in dates['auctions'][y]}
    issues={('上櫃' if '初上櫃' in x[8] else '上市')+x[0]:x
            for y in sorted(feed.get('sales',{})) for x in feed['sales'][y]}
    if dates['auctions']:
        feed['auc']=list(bids.values())
        feed['status']['auc']=feed['status'].get('auction'+str(today.year),{})
    samples={'上市':feed.get('apps',[]),'上櫃':[x for v in dates['otc'].values() for x in v]}
    cases={}
    for market, rows in samples.items():
        for row in sorted(rows,key=lambda r:r[2]):
            cases[market+row[0]]=row
    for group,entries in pipeline.items():
        for item in entries:
            key='上櫃'+item['code']
            m=re.search(r'掛牌日：(\d{8})',item['note'])
            stages=item.get('dates') or ['']*4
            if key in cases and cases[key][2]>=stages[0] and not m and group!='closed':
                continue
            cases[key]=[item['code'],item['name'].split(' (')[0],*stages,src.iso(m[1]) if m else '',
                        '','',item['note'],group=='closed' and not m]
    for k in set(issues)|set(bids):
        if k not in cases:
            name=issues[k][1] if k in issues else bids[k][6]
            cases[k]=[k[2:],name,'','','','','','','','',False]
    current={}
    withdrawn=set()
    for k,row in sorted(cases.items()):
        if row[10]:
            withdrawn.add(k)
            continue
        market=k[:2]
        cohort=[r for r in samples[market] if r[6] and str(today-timedelta(730))<=r[6]<=stamp and r[0]!=row[0]]
        if market=='上市':
            def board(r):
                return '轉板' if '櫃轉市' in r[9] else '創新板' if '創新板' in r[9] else '一般板'
            cohort=[r for r in cohort if board(r)==board(row)]
        result=resolve(market,row,cohort,stamp,dates,issues.get(k),bids.get(k))
        if result:
            result['name']=row[1]
        current[k]=result
    for x in feed.get('esb',[]):
        current['興櫃'+x[0]]=dict(day=x[2],tier='A',origin='mis',name=x[1],sources={'mis':x[2]})
    complete=complete and not any(feed['status'].get(k,{}).get('failed') for k in ['apps','sale'+str(today.year)])
    dates['changes']=changes(prev,current,today,withdrawn,complete)
    dates['dates']=current
    dates['since']=prev.get('since',stamp)
    dates['asOf']=stamp
    return dates
