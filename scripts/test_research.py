import unittest
from datetime import date
from unittest.mock import patch
import research as r


class TestResearch(unittest.TestCase):
    def test_decisions(self):
        for message, market in [
            ('公告本公司董事會決議通過申請股票上市案','上市'),
            ('董事會決議申請創新板上市','上市'),
            ('本公司董事會決議通過申請股票上櫃','上櫃'),
            ('董事會決議申請上市(櫃)案','上市或上櫃')]:
            self.assertEqual(r.decision(message)[0],market)
        for message in ['董事會決議通過私募股票補辦公開發行暨申請上櫃',
                        '董事會決議申請延長上櫃期限','董事會決議初次上市前現金增資',
                        '董事會決議撤回申請上櫃','董事會決議通過申請終止上櫃',
                        '本公司代子公司公告董事會決議申請上市','董事會決議不申請上櫃',
                        '因應本公司申請上市需求委託會計師出具內控專審報告']:
            self.assertIsNone(r.decision(message))
        self.assertEqual(r.decision('董事會重要決議事項','(1)通過申請股票上櫃。')[0],'上櫃')

    def test_dates(self):
        self.assertEqual(r.iso('115/12/4'),'2026-12-04')
        self.assertEqual(r.iso('20270105'),'2027-01-05')
        self.assertEqual(r.iso('1151232'),'')
        self.assertEqual(r.period('115',4),'2026')
        self.assertEqual(r.period('115',2),'26Q2')

    def test_finance(self):
        self.assertEqual(r.report('26Q3',-1,200000,50000,-10000,0),
                         ['26Q3',-1,25,-5,2,0])
        self.assertIsNone(r.report('26Q3',0,0,500,300,0)[2])

    def test_sales(self):
        row = ['1','115/12/29','A','1234','初上市','115/12/22','115/12/24',
               '100','100','192','未訂出','116/01/05','券商','1000','','','','']
        with patch.object(r,'twse',return_value=[row,row[:4]+['上市增資']+row[5:],row[:-1]+['取消申購']]):
            self.assertEqual(r.sales(2026)[0][5:7],['2027-01-05','192'])
        for raw,actual in [('未訂出',''),('0',''),('',''),('192','192'),('188.55','188.55'),('2,250.00','2,250')]:
            row[10]=raw
            with patch.object(r,'twse',return_value=[row]):
                sale=r.sales(2026)[0]
                self.assertEqual((sale[7],sale[10]),('192',actual))
        with patch.object(r,'twse',return_value=[row[:-1]+['取消申購']]):
            self.assertFalse(r.sales(2026))

    def test_feed_outage(self):
        old={'status':{'apps':{'date':'2026-12-16'}},'apps':[['1234']],
             'reports':{'1234':{'2024':['2024',1]}}}
        with patch.object(r,'read_url',side_effect=TimeoutError),patch.object(r.time,'sleep'):
            new=r.refresh(old,[],today=date(2026,12,17))
        self.assertEqual(old['apps'],new['apps'])
        self.assertEqual(old['reports'],new['reports'])
        self.assertEqual(new['status']['apps'],{'date':'2026-12-16','failed':'2026-12-17'})


if __name__=='__main__':
    unittest.main()
