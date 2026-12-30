"""Frozen whole-suite paired measurement, serial execution on the host."""
import ctypes as ct
import hashlib
import json
import platform
import random
import statistics
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(root/'measurement'))
from bench import confidence_rank, ordering

out = here/'evidence'
build = here/'build'
names = ['published', 'rival', 'indexed', 'prune']
lib = {name:build/('adapter.so' if name == 'published' else name+'.so')
       for name in ['angular','oracle',*names]}
ptr = ct.POINTER(ct.c_uint8)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify(path, digest):
    assert sha(path.read_bytes()) == digest, path

def call(name, pixels, colors):
    fn = getattr(ct.CDLL(str(lib[name])), name)
    fn.argtypes = [ct.c_size_t,ptr,ct.c_size_t,ptr,ptr]
    def buf(s):
        return (ct.c_uint8*len(s)).from_buffer_copy(s)
    a, b = buf(pixels), buf(colors)
    n = len(pixels)//3
    indices = (ct.c_uint8*n)()
    assert fn(n,a,len(colors)//3,b,indices) == 0
    assert bytes(a) == pixels and bytes(b) == colors
    return bytes(indices)

def save(name, value):
    (out/name).write_text(json.dumps(value,indent=2)+'\n')

def main():
    pins = json.loads((here/'freeze.json').read_text())
    for path,digest in pins['sha256'].items():
        verify(root/path,digest)
    data = root/'data'
    rows = json.loads((data/'manifest.json').read_text())['fixtures']
    jobs = [r for r in rows if r['split'] in ('heldout','stress')]
    primary = [r for r in jobs if r['split']=='heldout']
    checks = {}
    for r in jobs:
        inputs = []
        for key in ('image','palette'):
            path = data/r[key+'_rgb']
            verify(path,r[key+'_sha256'])
            inputs.append(path.read_bytes())
        ref = call('oracle', *inputs)
        (out/(r['id']+'.idx')).write_bytes(ref)
        checks[r['id']] = {'n':len(ref),'sha256':sha(ref),'mismatches':{}}
        for name in ['angular',*names]:
            first = call(name,*inputs)
            assert call(name,*inputs)==first
            checks[r['id']]['mismatches'][name]=sum(x!=y for x,y in zip(first,ref))
    save('accuracy.json',checks)
    assert not any(sum(x['mismatches'].values()) for x in checks.values())
    rng = random.Random(pins['seed'])
    orders = {name:list(ordering(rng)) for name in names}
    summary = {}
    measurements = {name:{k:[] for k in ['suite','photo','pixel-art',*[r['id'] for r in primary]]} for name in names}
    with (out/'blocks.jsonl').open('w') as journal:
        for block in range(41):
            roster = list(names)
            rng.shuffle(roster)
            for name in roster:
                times = {}
                for side in orders[name][block]:
                    method = 'angular' if side=='A' else name
                    times[method]={}
                    for r in primary:
                        cmd = [build/'paired',lib[method],method,data/r['image_rgb'],data/r['palette_rgb'],out/(r['id']+'.idx'),'2','1000000']
                        result = json.loads(subprocess.check_output(cmd))
                        times[method][r['id']]=result['wall_ns']/result['calls']
                        journal.write(json.dumps(dict(block=block,rival=name,method=method,image=r['id'],sample=result))+'\n')
                for group, ratios in measurements[name].items():
                    ids=[r['id'] for r in primary if group in ('suite',r['kind'],r['id'])]
                    ratios.append(sum(times[name][i] for i in ids)/sum(times['angular'][i] for i in ids))
                journal.flush()
    rank=confidence_rank(3*len(names))
    for name, groups in measurements.items():
        summary[name]={g:dict(median=statistics.median(x),lower=sorted(x)[rank-1]) for g,x in groups.items()}
    save('summary.json',dict(host=platform.platform(),rank=rank,results=summary))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    main()
