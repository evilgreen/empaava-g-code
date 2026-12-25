"""Reproduce supplementary comparisons from measured clip summaries. Requires NumPy."""
from pathlib import Path
from collections import defaultdict
import csv
import numpy as np

def read(name):
    with (Path(__file__).resolve().parents[1]/'data'/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def check(value, target, tol=5e-3):
    np.testing.assert_allclose(value,target,atol=tol,rtol=0)
def by_text(vid_values):
    group=defaultdict(list)
    for key,val in vid_values.items():
        group[item[key]].append(val)
    return np.array([np.mean(group[j],0) for j in sorted(group)])
def ci(delta):
    rng=np.random.default_rng(42)
    bins=(delta[:20],delta[20:]) if len(delta)==30 else (delta,)
    means=sum(rng.choice(seg,(10000,len(seg)),replace=True).sum(axis=1) for seg in bins)/len(delta)
    return np.percentile(means,[2.5,97.5])

raw=read('metrics.csv')
item={r['no']:int(r['item']) for r in raw}
controls=read('development_lags.csv')
assert len(controls)==22 and np.median([int(q['k_star']) for q in controls])==-2
lags={(r['no'],r['method']):r for r in read('lag_profiles.csv')}
d=by_text({n:[float(lags[n,m][k]) for m,k in [('B0','lag0'),('B0','lag-1'),('B0','lag-2'),('G','lag0')]] for n in item})
check(d.mean(0),[14.71,12.85,11.69,11.63])
check(ci(d[:,3]-d[:,2]),[-.412,.270],.00051)
print('Table III | SyncNet distances',d.mean(0),'CI vs B80',ci(d[:,3]-d[:,2]))
geom=read('shape_controls.csv')
methods=['B0','B40','B80','G']
for cat,field,target,cases,nclips,ntxt,better in [
    ('all','gap_mae',[14.80,14.69,15.02,9.50],2522,60,30,30),
    ('bilabial','gap_mae',[11.44,10.79,13.09,6.80],149,49,25,25),
    ('rounded','width_mae',[11.95,11.79,12.45,9.22],69,41,23,17),
    ('open','center_gap',[33.22,35.42,36.08,23.66],515,60,30,None)]:
    q=defaultdict(dict)
    for r in geom:
        if r['category']==cat:q[r['no']][r['method']]=r
    assert len(q)==nclips and sum(int(a['G']['windows']) for a in q.values())==cases
    assert all(len({r['windows'] for r in a.values()})==1 for a in q.values())
    z=by_text({n:[float(a[m][field]) for m in methods] for n,a in q.items()})
    assert len(z)==ntxt
    check(z.mean(0),target)
    if better is not None:assert int(np.sum(z[:,3]<z[:,2]))==better
    if cat=='all':check(ci(z[:,3]-z[:,2]),[-6.26,-4.84])
    if cat=='open':check(by_text({n:float(a['G']['center_ref']) for n,a in q.items()}).mean(),30.68)
    print('Shape diagnostic',cat,field,z.mean(0))

for m,target in {'M':[4.008,4.137,.01378],'A':[3.509,3.658,.01569],'D':[3.625,3.661,.01396]}.items():
    a=[r for r in read('development_47.csv') if r['method']==m]
    assert len(a)==4 and sum(int(r['pair_n']) for r in a)==33 and sum(int(r['phone_n']) for r in a)==83
    values=np.mean([[float(r[f]) for f in ['phone_mae','pair_mae','J']] for r in a],0)
    check(values[:2],target[:2],.00051)
    check(values[2],target[2],.0000051)
    print('Table V | Exp 47',m,values)

dev={}
for m,target in {'B0':[41.05,15.62,7.00,8.79],'R':[28.95,22.04,4.96,7.65],'G':[34.09,19.55,4.80,10.16]}.items():
    a=[r for r in read('development_55.csv') if r['method']==m and int(r['AE_n'])]
    groups=defaultdict(list)
    for r in a:groups[int(r['item'])].append([float(r[f]) for f in ['AE_peak','AE_mae','AE_step','AE_speed']])
    assert len(groups)==7 and len(a)==13 and sum(int(r['AE_n']) for r in a)==40
    dev[m]=np.array([np.mean(groups[i],axis=0) for i in sorted(groups)])
    check(dev[m].mean(0),target)
    print('Table V | Exp 55',m,dev[m].mean(0))
assert np.all(dev['G'][:,1]<dev['R'][:,1])

times={}
for m,target in {'B0':[2.609,1.090,.418,0,.053,20.703,1.595,26.467],
                 'G':[2.609,1.090,.418,.311,.143,20.197,1.428,26.195]}.items():
    table={}
    for r in read('timing.csv'):
        if r['method']!=m:continue
        v=[float(r[k]) for k in ['tts','dt','merge','prepare','overhead','render']]
        v.append(float(r['export'])-v[-1])   # render is already included in export
        check(sum(v),float(r['full']),1e-7)
        table[r['no']]=v+[sum(v)]
    times[m]=by_text(table)
    check(times[m].mean(0),target,.000501)
    print('Table VI | Timing',m,times[m].mean(0))
cost=(times['G']-times['B0'])[:,3:5].sum(axis=1)
check(ci(cost),[.372,.433],.00051)
assert (times['G'][:,-1]>times['B0'][:,-1]).sum()==17
check([times[m][1:,-1].mean() for m in ['B0','G']],[25.50,25.36])
for a,target in {'306':[92,28,-80,-48],'2001':[88,60,-68,28],
                 '2002':[92,32,-72,-48],'2003':[124,28,-160,-56]}.items():
    group=defaultdict(dict)
    for r in raw:
        if r['avatar']==a and int(r['item'])>20:group[int(r['item'])][r['method']]=float(r['abs_ms'])
    assert len(group)==10
    off=np.array([[group[i][m] for m in ['B0','G']] for i in sorted(group)])
    values=[*off.mean(0),*ci(off[:,1]-off[:,0])]
    check(values,target)
    print('Table VII | Avatar',a, np.array(values))
