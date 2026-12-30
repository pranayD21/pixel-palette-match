"""Independent reduction from worker records; replay accuracy against the exhaustive C reference."""
import json,statistics,math
from collections import defaultdict
from pathlib import Path
from run import call
base=Path(__file__).resolve().parent
out=base/'evidence'
rows=[json.loads(s) for s in (out/'blocks.jsonl').read_text().splitlines()]
reported=json.loads((out/'summary.json').read_text())
rank=max(k for k in range(1,42) if sum(math.comb(41,j) for j in range(k))/2**41 <= .05/12)
assert rank==reported['rank']
fixtures=json.loads((base.parent/'data/manifest.json').read_text())['fixtures']
classes={}
for f in fixtures:
    if f['split'] not in ('heldout','stress'):continue
    classes[f['id']]=f['kind']
    p,c=[(base.parent/'data'/f[k]).read_bytes() for k in ('image_rgb','palette_rgb')]
    assert call('angular',p,c)==call('oracle',p,c)==(out/(f['id']+'.idx')).read_bytes()
assert len(rows)==41*4*2*3
for rival,groups in reported['results'].items():
    for group,stored in groups.items():
        times=defaultdict(float)
        for r in rows:
            if r['rival']==rival and group in ('suite',r['image'],classes[r['image']]):
                s=r['sample']
                times[r['block'],r['method']]+=s['wall_ns']/s['calls']
        ratios=[times[i,rival]/times[i,'angular'] for i in range(41)]
        assert math.isclose(statistics.median(ratios),stored['median'])
        assert math.isclose(sorted(ratios)[rank-1],stored['lower'])
print('Verified five complete oracle arrays, 984 timings, 24 reported comparisons.')
