"""Development-only serial timings over complete RGB buffers and their own palettes."""
import ctypes as ct
import csv
import hashlib
from pathlib import Path
import random
import sys
import time
root=Path(__file__).resolve().parents[1]
methods={}
ptr=ct.POINTER(ct.c_uint8)
for spec in sys.argv[1:]:
    name,path=spec.split('=',1)
    fn=getattr(ct.CDLL(str(Path(path).resolve())),name)
    fn.argtypes=[ct.c_size_t,ptr,ct.c_size_t,ptr,ptr]
    methods[name]=fn
rng=random.Random(79201)
writer=csv.writer(sys.stdout)
writer.writerow(['image','pixels','palette_size','pair','position','method','wall_ns','index_sha256'])
for path in sorted((root/'data/dev').glob('*.image.rgb')):
    raw=path.read_bytes()
    colors=path.with_suffix('').with_suffix('.palette.rgb').read_bytes()
    pixels=(ct.c_uint8*len(raw)).from_buffer_copy(raw)
    palette=(ct.c_uint8*len(colors)).from_buffer_copy(colors)
    n=len(raw)//3
    k=len(colors)//3
    output=(ct.c_uint8*n)()
    reference=None
    for block in range(3):
        names=list(methods)
        rng.shuffle(names)
        for pos,name in enumerate(names):
            start=time.perf_counter_ns()
            assert methods[name](n,pixels,k,palette,output)==0
            result=bytes(output)
            wall=time.perf_counter_ns()-start
            if reference is None:reference=result
            assert reference==result, (path,name,sum(a!=b for a,b in zip(reference,result)))
            writer.writerow([path.name,n,k,block,pos,name,wall,hashlib.sha256(result).hexdigest()])
