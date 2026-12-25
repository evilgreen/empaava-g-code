"""Recompute the main estimates from the shipped per-clip measurements (NumPy)."""
from pathlib import Path
import csv
from collections import defaultdict
import numpy as np

data=Path(__file__).resolve().parents[1]/'data'
def rows(file):
    with (data/file).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

pairs=defaultdict(dict)
for r in rows("metrics.csv"):
    assert r["method"] not in pairs[int(r["no"])]
    pairs[int(r["no"])][r["method"]]=r
assert len(pairs)==60
groups=defaultdict(list)
for pid in sorted(pairs):
    p=pairs[pid]
    assert set(p)=={"B0","G"}
    assert all(p["B0"][k]==p["G"][k] for k in ("item","avatar","speaker","frames","windows"))
    assert int(p["B0"]["windows"])>=20
    groups[int(p["B0"]["item"])].append(pid)
assert [len(groups[i]) for i in range(1,31)]==[1]*20+[4]*10
summary={r['metric']:r for r in rows("summary.csv") if r['group']=='all'}
for metric in ["abs_ms","D0","step_mae","C0","full","direct"]:
    def mean_pair(ids):
        return np.mean([[float(pairs[j][k][metric]) for k in ("B0","G")] for j in ids],axis=0)
    values=np.array([mean_pair(groups[i]) for i in range(1,31)])
    diff=values[:,1]-values[:,0]
    rng=np.random.default_rng(42)
    bootstrap=sum(rng.choice(x,(10000,len(x)),replace=True).sum(axis=1)
                  for x in (diff[:20],diff[20:]))/30
    estimates=[*values.mean(axis=0),diff.mean(),*np.percentile(bootstrap,[2.5,97.5])]
    stored=[float(summary[metric][key]) for key in ("B0","G","delta","lo","hi")]
    np.testing.assert_allclose(estimates,stored,atol=1e-7,rtol=0)
    print(f"{metric:10} B0 {estimates[0]:7.3f} G {estimates[1]:7.3f} "
          f"change {estimates[2]:+7.3f} 95% CI [{estimates[3]:+.3f}, {estimates[4]:+.3f}]")
zero={int(r['no']): r for r in rows("zero_change.csv")}
assert set(zero)==set(pairs) and sum(int(v["valid_phones"]) for v in zero.values())==2571
for pid in pairs:
    for method in ["B0","G"]:
        assert abs(float(zero[pid][method])-float(pairs[pid][method]["step_mae"]))<1e-6
z=np.mean([np.mean([float(zero[n]["zero_change"]) for n in ids]) for ids in groups.values()])
assert round(z,2)==4.35
print("Analytical zero-increment MAE:",round(z,5))
