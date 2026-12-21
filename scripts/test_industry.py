"""Offline checks using the last published industry file."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import industry


def test_snapshot():
    stored = industry.read_json(industry.OUTPUT)
    data = industry.read_json(industry.DOCS/'data.json')
    cat = industry.read_json(industry.CATALOG)
    assert stored['date']==data['meta']['tradeDate']==stored['dates'][-1]
    assert len(stored['dates'])==121 and len(stored['quotes'])==61
    assert stored['dates']==sorted(set(stored['dates']))
    assert stored['dates'][-121:]==industry.read_json(industry.DOCS/'series'/'0.json')['dates'][-121:]
    assert set(stored['rows'])==set(stored['points'])=={v['code'] for v in data['stocks']}
    assert len(cat['peers'])==len(set(cat['peers']))
    for c,r in stored['rows'].items():
        assert len(r['path'])==3 or r.get('auto')
        assert set(r['tags'].values())<={'A','B','C'}
        assert len(stored['points'][c])==121
    assert industry.infer('主要生產探針卡',cat['rows'])==cat['rows']['7815']['path']
    assert industry.infer('一般製造業',cat['rows'])==[]
    for day,items in stored['quotes'].items():
        for c,(name,price,market) in items.items():
            assert c in cat['peers'] and name and price>0 and market in stored['covered'][day]
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)/'industry.json'
        dest.write_bytes(industry.OUTPUT.read_bytes())
        with patch.object(industry,'OUTPUT',dest):
            result=industry.build(offline=True)
            assert result['points']==stored['points'] and result['quotes']==stored['quotes']
            assert result['rows']==stored['rows'] and result['changes']==stored['changes']
            assert result['alerts']==stored['alerts']
            print('Verified rolling dates, sample membership, coverage and idempotency.')


if __name__=='__main__':
    test_snapshot()
