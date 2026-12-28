"""Run with python scripts/test_listing_dates.py."""
import unittest
from datetime import date
from unittest.mock import patch
import listing_dates as ls


class Dates(unittest.TestCase):
    def setUp(self):
        self.today = date(2026,12,17)
        self.applied=['1234','測試','2026-09-01','','','','','','','',False]
        self.issue=['1234','測試','2026-12-22','2026-12-24','2026-12-29','2027-01-05']
        self.bid=['1234','2026-12-17','2026-12-21','2026-12-23','2027-01-05']
        self.feed={'holidays':{'2026':['2026-12-25'],'2027':['2027-01-01']}}

    def resolve(self,issue=None,bid=None,cohort=()):
        return ls.resolve('上市',self.applied,cohort,str(self.today),self.feed,issue,bid)

    def test_precedence(self):
        self.assertEqual(self.resolve(None,self.bid)['origin'],'auction')
        self.assertEqual(self.resolve(self.issue,self.bid)['tier'],'B')
        self.feed['notices']={'上市1234':['2027-01-06','2026-12-30']}
        decision=self.resolve(self.issue,self.bid)
        self.assertTrue(decision['conflict'])
        self.assertEqual((decision['tier'],decision['day']),('A','2027-01-06'))
        self.applied[10]=True
        self.assertFalse(self.resolve(self.issue,self.bid))

    def test_auction_scope(self):
        f=['']*26
        f[15],f[-1]='撥券日期','取消競價拍賣'
        f[10],f[23],f[24]='最低投標價格(元)','得標加權平均價格(元)','實際承銷價格(元)'
        entry=['1','2026/12/23','測試','1234','集中交易市場','初上市','美國標',
               '2026/12/17','2026/12/21','1000','150','1','5','50','400','2027/01/05','券商']+['']*9
        entry[23:25]=['196.88','188.5500']
        other=list(entry)
        other[3],other[5]='12345','有擔保轉換公司債'
        cancelled=list(entry)
        cancelled[3],cancelled[-1]='5555','Y'
        with patch.object(ls.src,'get',return_value={'date':2026,'stat':'OK','fields':f,'data':[entry,other,cancelled]}):
            rows=ls.auctions(2026)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0][:5],self.bid)
            self.assertEqual(rows[0][8:],['150','188.55'])
            entry[24]='0'
            self.assertEqual(ls.auctions(2026)[0][9],'')
            f[24]='未知欄位'
            with self.assertRaises(ValueError):
                ls.auctions(2026)

    def test_median_and_holidays(self):
        rows=[[str(n),'樣本','2026-01-01','','','','2026-01-09','','','',False] for n in range(5)]
        self.applied[2]='2026-12-17'
        self.assertFalse(self.resolve(cohort=rows[:-1]))
        guess=self.resolve(cohort=rows)
        self.assertEqual((guess['tier'],guess['day']),('C','2026-12-28'))
        self.applied[2]='2026-01-05'
        self.assertLess(self.resolve(cohort=rows)['day'],str(self.today))

    def test_changes(self):
        key='上市1234'
        old={'dates':{key:self.resolve(self.issue)}}
        self.assertFalse(ls.changes({},old['dates'],self.today,set(),True))
        self.assertFalse(ls.changes(old,{key:{}},self.today,set(),False))
        self.assertFalse(ls.changes(old,{key:dict(tier='A',day='2027-01-05')},self.today,set(),True))
        new={key:dict(tier='A',day='2027-01-07')}
        shift=ls.changes(old,new,self.today,set(),True)
        self.assertEqual((shift[0]['before'],shift[0]['after']),('2027-01-05','2027-01-07'))
        self.assertEqual(ls.changes(old,{},self.today,{key},True)[0]['cause'],'撤件')


if __name__=='__main__':
    unittest.main()
