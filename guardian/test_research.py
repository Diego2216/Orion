import unittest,copy
from research import features,metrics,accept,study,base_rules,BAR_MS
def b(i,close=100):
 t=i*BAR_MS
 return [t,close-2,close+2,close-3,close,100,t*1_000_000]
def t(e,d=1):return {'entry_ns':e*1_000_000,'dir':d}
class ResearchTests(unittest.TestCase):
 def test_equal_close_excluded(self):
  f=features(t(4*BAR_MS),[b(0),b(1),b(2),b(3,999)],[],250)
  self.assertEqual(f['last_bar_ms'],2*BAR_MS)
 def test_future_perturbation(self):
  bars=[b(i,100+i) for i in range(20)];e=16*BAR_MS
  baseline=features(t(e),bars,[],250)
  bars[15]=b(15,999999);bars[19]=b(19,-999999)
  self.assertEqual(baseline,features(t(e),bars,[],250))
 def test_flow_causal(self):
  e=1000000; ticks=[[e-10000+i*250,1,1,1,1,10,2] for i in range(30)]
  ticks.append([e-250,1,1,1,1,1000000,-1000000])
  f=features(t(e),[],ticks,250)
  self.assertEqual(f['flow_count'],30);self.assertAlmostEqual(f['flow5'],.2)
 def test_direction(self):
  e=8*BAR_MS;bars=[b(i,100+i) for i in range(8)]
  self.assertEqual(features(t(e,1),bars,[],250)['trend6'],-features(t(e,-1),bars,[],250)['trend6'])
 def test_session_gap(self):
  bars=[b(0),b(1),b(10),b(11),b(12)]
  self.assertIsNone(features(t(14*BAR_MS),bars,[],250)['trend6'])
 def test_missing_blocks(self):self.assertFalse(accept({'x':None},(('x','>=',0),)))
 def test_metrics(self):
  rows=[dict(id='a',pnl=10,exit_ns=1),dict(id='b',pnl=-20,exit_ns=2)]
  self.assertEqual(metrics(rows,{'a','b'})['dd'],20)
  self.assertEqual(metrics(rows,{'a'})['blocked_losses'],1)
 def test_training_selection_independent_of_test(self):
  def row(i,d):
   return dict(id=f'{d}-{i}',date=d,entry_ns=i,exit_ns=i+1,pnl=(10 if i%2 else -5),hour=12,side=(-1 if i%2 else 1),trend3=10,trend6=10,sma6=10,body=10,eff6=.5,atr6=20,atr14=30,volratio=1,flow5=.1)
  a=[row(i,d) for d in ('20261214','20261215') for i in range(12)]
  first=study(a)[0]['conditions']
  for r in a:
   if r['date']>'20261214':r['pnl']*=1000;r['atr6']=10000
  self.assertEqual(first,study(a)[0]['conditions'])
if __name__=='__main__':unittest.main()
