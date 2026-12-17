"""TPEx emerging-market daily averages, shares and TWD turnover in eight small shards."""
import csv
import io
import json
import os
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

PARTS = 8
URL = 'https://www.tpex.org.tw/www/zh-tw/emerging/dailyDl?name=EMdes010.{}-C.csv'


def cutoff(last):
    d = date.fromisoformat(last)
    try:
        return d.replace(year=d.year - 2).isoformat()
    except ValueError:
        return d.replace(year=d.year - 2, day=28).isoformat()


def units(value, factor=1):
    v = str(value).strip().replace(',', '')
    if v in ('', '-', '--', '---'):
        return 0
    n = Decimal(v) * factor
    if n < 0 or n != int(n):
        raise ValueError('unexpected negative or fractional unit')
    return int(n)


def parse_day(raw, day):
    d = date.fromisoformat(day)
    rows = csv.reader(io.StringIO(raw.decode('cp950', errors='replace')))
    title, stamp, _, header = [next(rows) for _ in range(4)]
    digits = list(map(int, re.findall(r'\d+', stamp[1])))
    if digits != [d.year-1911,d.month,d.day] or '電腦議價點選成交' not in title[1]:
        raise ValueError(f'Wrong TPEx report for {day}')
    if header[5] != '日均價' or header[12:14] != ['成交量','成交金額']:
        raise ValueError('Changed TPEx format')
    data = {}
    for r in rows:
        if not r or r[0] != 'BODY':
            continue
        code = r[1].strip()
        if not re.fullmatch('[0-9]{4,6}',code):
            continue
        price, shares, amount = units(r[5],100), units(r[12]), units(r[13])
        if code in data or (shares and not price):
            raise ValueError(f'Check {code} on {day}')
        data[code] = [price if shares else None, shares, amount]
    if len(data) < 150:
        raise ValueError(f'Incomplete report {day}')
    return data


def partition(rows, folder, last):
    # Each listed stock has a dense array of offsets and exact integer amounts.
    first = cutoff(last)
    days = sorted(day for day in rows if first <= day <= last)
    if not days or days[-1]!=last:
        raise ValueError('Latest trading day absent')
    buckets = [{} for _ in range(PARTS)]
    for i,day in enumerate(days):
        for code,(price,shares,amount) in rows[day].items():
            buckets[int(code)%PARTS].setdefault(code,[]).append([i,price,shares,amount])
    folder.mkdir(parents=True,exist_ok=True)
    for n,values in enumerate(buckets):
        out = folder/f'{n}.json'
        tmp = out.with_suffix('.tmp')
        tmp.write_text(json.dumps({'dates':days,'stocks':values},separators=(',',':'),allow_nan=False),encoding='utf8')
        os.replace(tmp,out)
    return days


def load(folder):
    result = {}
    dates = None
    for i in range(PARTS):
        part = json.loads((folder/f'{i}.json').read_text(encoding='utf8'))
        if dates is not None and part['dates'] != dates:
            raise ValueError('Inconsistent market history dates')
        dates = part['dates']
        for c,items in part['stocks'].items():
            for index,p,v,t in items:
                result.setdefault(dates[index],{})[c]=[p,v,t]
    return result


def merge(rows,quotes):
    for s in quotes:
        for pt in s['history']:
            row=rows.setdefault(pt['d'],{})
            # Replace by date and code to allow revised daily quotes without duplicates.
            row[s['code']]=[units(pt['p'],100) if pt['p'] else None, units(pt['v'],1000),units(pt['t'],10000)]


def update(folder, payload):
    rows=load(folder)
    last=payload['meta']['tradeDate']
    if last < max(rows):
        raise ValueError('The stored history is newer than the incoming market data')
    merge(rows,payload['stocks'])
    days=partition(rows,folder,last)
    print('Rolling history:',days[0],days[-1],len(days))


def backfill(source, folder, last):
    rows={p.stem:parse_day(p.read_bytes(),p.stem) for p in sorted(source.glob('????-??-??.csv'))}
    return partition(rows,folder,last)


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('Usage: python scripts/price_history.py CSV_DIRECTORY OUTPUT_DIRECTORY YYYY-MM-DD')
    backfill(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
