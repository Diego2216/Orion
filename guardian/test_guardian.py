import unittest
from guardian import simulate,metrics

def t(a,b,p):return dict(entry_ns=a,exit_ns=b,pnl=p)
class Tests(unittest.TestCase):
 def test_baseline(self):self.assertEqual(metrics(simulate({'d':[t(1,2,-5),t(3,4,10)]}))['net'],5)
 def test_no_future(self):self.assertEqual(metrics(simulate({'d':[t(1,5,-100),t(3,4,10)]},limit=50))['n'],2)
 def test_equal_timestamp(self):self.assertEqual(metrics(simulate({'d':[t(1,3,-100),t(3,4,10)]},limit=50))['n'],2)
 def test_limit(self):self.assertEqual(metrics(simulate({'d':[t(1,2,-100),t(3,4,10)]},limit=50))['n'],1)
 def test_reset(self):self.assertEqual(metrics(simulate({'a':[t(1,2,-100),t(3,4,10)],'b':[t(5,6,10)]},limit=50))['n'],2)
 def test_streak(self):self.assertEqual(metrics(simulate({'d':[t(1,2,-5),t(3,4,-5),t(5,6,10)]},streak=2))['n'],2)
if __name__=='__main__':unittest.main()
