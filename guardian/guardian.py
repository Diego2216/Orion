import json,sys,csv,datetime,collections

def simulate(days,limit=None,streak=None,cooldown=None):
 out=[]
 for day,ts in sorted(days.items()):
  accepted=[]; blocked=[]
  for t in sorted(ts,key=lambda x:x['entry_ns']):
   closed=sorted((x for x in accepted if x['exit_ns']<t['entry_ns']),key=lambda x:x['exit_ns'])
   balance=0; run=0; halt=False
   for x in closed:
    balance+=x['pnl']; run=run+1 if x['pnl']<0 else 0
    if (limit is not None and balance<=-limit) or (streak is not None and run>=streak): halt=True
   if cooldown and closed and closed[-1]['pnl']<0 and t['entry_ns']-closed[-1]['exit_ns']<cooldown*60*10**9: halt=True
   (blocked if halt else accepted).append(t)
  out.append((day,accepted,blocked))
 return out

def metrics(out):
 a=[t for _,ts,_ in out for t in ts]; b=[t for _,_,ts in out for t in ts]; g=sum(t['pnl'] for t in a if t['pnl']>0); l=-sum(t['pnl'] for t in a if t['pnl']<0); bal=peak=dd=0
 for t in sorted(a,key=lambda t:t['exit_ns']):
  bal+=t['pnl']; peak=max(peak,bal); dd=max(dd,peak-bal)
 return dict(n=len(a),gain=g,loss=l,net=g-l,pf=round(g/l,3) if l else None,dd=dd,blocked=len(b),blocked_gains=sum(t['pnl']>0 for t in b),blocked_losses=sum(t['pnl']<0 for t in b))

def main(path):
 d=json.load(open(path)); days={k:v['strategies']['PortsRobust']['trades'] for k,v in d['dates'].items()}; dates=sorted(days); configs={'Original':{},**{f'Limite {n}':{'limit':n} for n in [50,100,150]},**{f'Sequencia {n}':{'streak':n} for n in [2,3]},**{f'Cooldown {n}':{'cooldown':n} for n in [15,30]}}; rows=[]
 for name,c in configs.items():
  for split,subset in [('total',days),('inicio',{k:days[k] for k in dates[:12]}),('final',{k:days[k] for k in dates[12:]})]:
   rows.append(dict(rule=name,split=split,**metrics(simulate(subset,**c))))
 with open('results.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
 for r in rows: print(r)
if __name__=='__main__':main(sys.argv[1])
