"""Secondary warm-table, repeated-color, and multiprecision controls."""
from run import call, here, root, build, out, ptr
import ctypes as ct
import json
import statistics
import subprocess
import sys
import time
sys.path.insert(0,str(root/'oracle'))
from validate import CASES, packed, rgb_lab, distance, mp

def main():
    subprocess.run(['cc','-std=c11','-O3','-fno-fast-math','-ffp-contract=off','-shared',here/'controls.c','-o',build/'controls.so'],check=True)
    lib=ct.CDLL(str(build/'controls.so'))
    lib.closest_gap.argtypes=[ct.c_size_t,ptr,ct.c_size_t,ptr,ct.POINTER(ct.c_size_t)]
    lib.closest_gap.restype=ct.c_double
    lib.lookup.argtypes=[ct.c_size_t,ptr,ptr,ptr]
    lib.lookup.restype=None
    for name,pix,pal,expected in CASES:
        assert list(call('angular',packed(pix),packed(pal)))==expected, name
    results={}
    for j in json.loads((root/'data/manifest.json').read_text())['fixtures']:
        if j['split'] not in ('heldout','stress'): continue
        n=j['width']*j['height']
        p,c=[(root/'data'/j[key]).read_bytes() for key in ('image_rgb','palette_rgb')]
        idx=(out/(j['id']+'.idx')).read_bytes()
        arr=(ct.c_uint8*len(p)).from_buffer_copy(p)
        pal=(ct.c_uint8*len(c)).from_buffer_copy(c)
        table=(ct.c_uint8*(1<<24))()
        result=(ct.c_uint8*n)()
        for i,b in enumerate(idx):table[int.from_bytes(p[3*i:3*i+3],'big')]=b
        samples=[]
        for _ in range(41):
            t=time.perf_counter_ns()
            for _ in range(20):lib.lookup(n,arr,table,result)
            samples.append((time.perf_counter_ns()-t)/20)
        assert bytes(result)==idx
        r=results[j['id']]={'ready_table_ns':samples}
        if j['split']=='heldout':
            offset=ct.c_size_t()
            r['closest_distinct_score_gap']=lib.closest_gap(n,arr,len(c)//3,pal,ct.byref(offset))
            i=offset.value
            with mp.workdps(70):
                q=rgb_lab(p[3*i:3*i+3])
                scores=[distance(q,rgb_lab(c[a:a+3])) for a in range(0,len(c),3)]
                winner=min(range(len(scores)),key=scores.__getitem__)
                assert winner==idx[i]
                r.update(closest_pixel=i,mp_winner=winner,mp_score=str(scores[winner]))
        else:
            for method,file in [('angular','angular'),('published','adapter'),('prune','prune')]:
                cmd=[build/'paired',build/(file+'.so'),method,root/'data'/j['image_rgb'],root/'data'/j['palette_rgb'],out/(j['id']+'.idx'),'2','1000000']
                r[method]=[json.loads(subprocess.check_output(cmd)) for _ in range(5)]
    (out/'controls.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__': main()
