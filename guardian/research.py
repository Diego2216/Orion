"""Frozen chronological candidate research, offline, fixed historical entries/exits."""
import argparse, json, csv, math, statistics as st, itertools, hashlib, datetime as dt
from pathlib import Path
from bisect import bisect_left, bisect_right
from collections import defaultdict
from guardian import simulate
BAR_MS=300_000
TZ=dt.timezone(dt.timedelta(hours=-3))
TRAIN_END='20261214'
MIN_RETENTION=0.5

def median(a): return st.median(a) if a else None

def features(t, bars, ticks, step, timestamps=None):
    # Entire completed candles and buckets must end strictly BEFORE signal entry.
    e=t['entry_ns']//1_000_000; direction=t['dir']
    past=[b for b in bars if b[0]+BAR_MS<e]
    # Only contiguous previous candles; never bridge session gaps or use future values.
    cont=[]
    for b in reversed(past):
        if cont and cont[-1][0]-b[0]!=BAR_MS: break
        cont.append(b)
        if len(cont)>=15: break
    cont.reverse()
    if cont and e-(cont[-1][0]+BAR_MS)>2*BAR_MS: cont=[]
    cl=[b[4] for b in cont]; last=cont[-1] if cont else None
    f={'hour':dt.datetime.fromtimestamp(e/1000,TZ).hour,'side':direction,
       'last_bar_ms':last[0] if last else None,'bar_count':len(cont)}
    f['trend3']=direction*(cl[-1]-cl[-3]) if len(cl)>=3 else None
    f['trend6']=direction*(cl[-1]-cl[-6]) if len(cl)>=6 else None
    f['sma6']=direction*(cl[-1]-sum(cl[-6:])/6) if len(cl)>=6 else None
    f['body']=direction*(last[4]-last[1]) if last else None
    path=sum(abs(b-a) for a,b in zip(cl[-6:],cl[-5:])) if len(cl)>=6 else None
    f['eff6']=abs(cl[-1]-cl[-6])/path if path else (0.0 if path==0 else None)
    tr=[max(b[2]-b[3],abs(b[2]-a[4]),abs(b[3]-a[4])) for a,b in zip(cont,cont[1:])]
    f['atr6']=sum(tr[-6:])/6 if len(tr)>=6 else None
    f['atr14']=sum(tr[-14:])/14 if len(tr)>=14 else None
    v=median([b[5] for b in cont[-7:-1]]) if len(cont)>=7 else None
    f['volratio']=last[5]/v if v and last else None
    ts=timestamps if timestamps is not None else [p[0] for p in ticks]
    lo=bisect_left(ts,e-300_000); hi=bisect_left(ts,e-step)
    window=ticks[lo:hi]; f['flow_count']=len(window);f['last_tick_ms']=window[-1][0] if window else None
    volume=sum(p[5] for p in window)
    f['flow5']=direction*sum(p[6] for p in window)/volume if volume>0 and len(window)>=20 and e-window[-1][0]<30_000 else None
    return f

def load_rows(path,tick_dir):
    source=json.loads(Path(path).read_text()); rows=[]
    for d,node in sorted(source['dates'].items()):
        raw=json.loads((Path(tick_dir)/f'ticks_{d}.json').read_text()); ticks=raw['points']; step=raw['step_ms']
        ts=[p[0] for p in ticks]
        assert all(a<=b for a,b in zip(ts,ts[1:])), d
        assert all(len(p)>=7 and abs(p[6])<=p[5] for p in ticks),d
        bars=sorted(node['bars'],key=lambda b:b[0])
        for i,t in enumerate(node['strategies']['PortsRobust']['trades']):
            assert t['exit_ns']>=t['entry_ns']
            assert abs(t['pnl']-((t['exit_px']-t['entry_px'])*t['dir']*.20-source['cost']))<1e-6
            rows.append({'date':d,'id':f'{d}-{i+1:02d}',**t,**features(t,bars,ticks,step,ts)})
    return sorted(rows,key=lambda r:(r['date'],r['entry_ns'],r['id']))

def metrics(rows, kept):
    chosen=[r for r in rows if r['id'] in kept]; dropped=[r for r in rows if r['id'] not in kept]
    g=sum(r['pnl'] for r in chosen if r['pnl']>0); l=-sum(r['pnl'] for r in chosen if r['pnl']<0)
    equity=peak=dd=0.0
    for r in sorted(chosen,key=lambda r:(r['exit_ns'],r['id'])):
        equity+=r['pnl'];peak=max(peak,equity);dd=max(dd,peak-equity)
    n=len(chosen); w=sum(r['pnl']>0 for r in chosen);loss=sum(r['pnl']<0 for r in chosen)
    return dict(n=n,wins=w,losses=loss,gain=g,loss=l,net=g-l,winrate=round(100*w/n,3) if n else None,pf=round(g/l,4) if l else None,dd=dd,blocked=len(dropped),blocked_wins=sum(r['pnl']>0 for r in dropped),blocked_losses=sum(r['pnl']<0 for r in dropped))

def base_rules(train):
    # Thresholds are fixed grid or quantiles computed ONLY from chronological training.
    rules=[]
    def add(family,field,op,value):
        rules.append((f'{field}{op}{value:g}',family,(field,op,value)))
    for field in ('trend3','trend6','sma6','body'):
        for val in (0,25,50):add('candle' if field=='body' else 'trend',field,'>=',val)
    for v in (.2,.4,.6):add('lateral','eff6','>=',v)
    for v in (-.1,0,.05,.1):add('flow','flow5','>=',v)
    for v in (.6,.8,1.0,1.25):add('volume','volratio','>=',v)
    for field in ('atr6','atr14'):
        vals=sorted(r[field] for r in train if r[field] is not None)
        if vals:
            for q in (.25,.5,.75):
                v=round(vals[int(q*(len(vals)-1))],4)
                add('volatility',field,'>=',v);add('volatility',field,'<=',v)
    for h in (9,10,11,12,13,14,15,16,17):
        add('time','hour','!=',h)
    add('side','side','==',1);add('side','side','==',-1)
    return rules

def accept(row,conditions):
    for field,op,value in conditions:
        x=row.get(field)
        if x is None:return False # explicit fail closed
        if not {'>=':lambda:x>=value,'<=':lambda:x<=value,'!=':lambda:x!=value,'==':lambda:x==value}[op]():return False
    return True
def select(rows,conditions):return {r['id'] for r in rows if accept(r,conditions)}
def rank(metrics):return (metrics['net'],-metrics['dd'],metrics['n'])
def eligible(m,baseline):return m['n']>=math.ceil(MIN_RETENTION*baseline['n']) and m['dd']<=baseline['dd']

def study(rows):
    train=[r for r in rows if r['date']<=TRAIN_END]; test=[r for r in rows if r['date']>TRAIN_END]
    assert train and test and max(r['date'] for r in train)<min(r['date'] for r in test)
    train_base=metrics(train,{r['id'] for r in train})
    all_candidates=[]; families=defaultdict(list); descriptive=defaultdict(list)
    for name,f,c in base_rules(train):
        conditions=(c,);m=metrics(train,select(train,conditions));item=dict(name=name,family=f,conditions=conditions,train=m)
        all_candidates.append(item);descriptive[f].append(item)
        if eligible(m,train_base):families[f].append(item)
    leaders=[]
    for f,items in sorted(families.items()):
        items.sort(key=lambda i:rank(i['train']),reverse=True);leaders.extend(items[:2])
    for a,b in itertools.combinations(leaders,2):
        if a['family']==b['family']:continue
        conditions=a['conditions']+b['conditions'];m=metrics(train,select(train,conditions))
        all_candidates.append(dict(name=a['name']+' & '+b['name'],family='combined',conditions=conditions,train=m))
    eligible_items=[x for x in all_candidates if eligible(x['train'],train_base)]
    eligible_items.sort(key=lambda i:rank(i['train']),reverse=True)
    # Champion is also permitted; don't force a negative improvement.
    selected=eligible_items[0] if eligible_items and eligible_items[0]['train']['net']>train_base['net'] else dict(name='Original',family='baseline',conditions=(),train=train_base)
    # Freeze selected rule and family representatives using train ONLY before looking at holdout.
    leaders_by_family={}
    for item in eligible_items:
        leaders_by_family.setdefault(item['family'],item)
    for f,items in sorted(descriptive.items()):
        if f not in leaders_by_family:
            best=max(items,key=lambda i:rank(i['train']));leaders_by_family[f]=best
    frozen=[dict(name='Original',family='baseline',conditions=(),train=train_base),*leaders_by_family.values()]
    if selected['name'] not in [x['name'] for x in frozen]:frozen.append(selected)
    comparisons=[]
    for item in frozen:
        comparisons.append(dict(name=item['name'],family=item['family'],conditions=item['conditions'],train_eligible=eligible(item['train'],train_base),train=item['train'],test=metrics(test,select(test,item['conditions'])),full=metrics(rows,select(rows,item['conditions']))))
    return selected,all_candidates,comparisons,train,test

def write_csv(path,rows):
    if not rows:return
    with open(path,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def grouping(rows,kept):
    groups=defaultdict(list)
    for r in rows:
        d=r['date']; date=dt.datetime.strptime(d,'%Y%m%d').date(); iso=date.isocalendar()
        for typ,key in [('daily',d),('weekly',f'{iso.year}-W{iso.week:02}'),('monthly',d[:6])]:
            groups[(typ,key)].append(r)
    return [dict(period=typ,key=key,**metrics(a,kept)) for (typ,key),a in sorted(groups.items())]
def run(events,tick_dir,out):
    rows=load_rows(events,tick_dir);selected,candidates,comparisons,train,test=study(rows)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    write_csv(out/'candidate_training.csv',[dict(name=c['name'],family=c['family'],**c['train']) for c in candidates])
    write_csv(out/'frozen_rule_comparison.csv',[dict(rule=c['name'],family=c['family'],train_eligible=c['train_eligible'],split=s,**c[s]) for c in comparisons for s in ('train','test','full')])
    original={r['id'] for r in rows}; kept=select(rows,selected['conditions'])
    write_csv(out/'period_results.csv',[dict(rule=c['name'],**r) for c in comparisons for r in grouping(rows,select(rows,c['conditions']))])
    write_csv(out/'trade_features_audit.csv',[dict(**r,accepted=r['id'] in kept) for r in rows])
    by_hour=[]
    for h in sorted({r['hour'] for r in rows}):
        a=[r for r in rows if r['hour']==h];by_hour.append(dict(hour=h,**metrics(a,{r['id'] for r in a})))
    write_csv(out/'hourly_results.csv',by_hour)
    profile=[]
    for field in ('trend3','trend6','sma6','body','eff6','atr6','atr14','volratio','flow5'):
        for outcome in ('win','loss'):
            a=[r[field] for r in rows if (r['pnl']>0 if outcome=='win' else r['pnl']<0) and r[field] is not None]
            profile.append(dict(feature=field,outcome=outcome,n=len(a),median=median(a),mean=st.mean(a) if a else None))
    write_csv(out/'feature_profiles.csv',profile)
    summary=dict(source_sha256=hashlib.sha256(Path(events).read_bytes()).hexdigest(),count=len(rows),train_days=len({r['date'] for r in train}),test_days=len({r['date'] for r in test}),train_end=TRAIN_END,train_count=len(train),test_count=len(test),candidates=len(candidates),selected=selected,comparisons=comparisons,coverage={f:sum(r[f] is not None for r in rows) for f in ('trend3','trend6','sma6','body','eff6','atr6','atr14','volratio','flow5')},oos_note='Chronological holdout; previously seen in V1, not a pristine external validation.',model='Historical trade veto only. No re-generation of signals, no real orders.')
    (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    print(json.dumps(summary,indent=2,ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('events');p.add_argument('ticks');p.add_argument('--out',default='research_output');a=p.parse_args();run(a.events,a.ticks,a.out)
