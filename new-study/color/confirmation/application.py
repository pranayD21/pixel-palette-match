"""Secondary, warm process PNG replay. Setup and file I/O inside each remap."""
import ctypes
import json
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image

here=Path(__file__).resolve().parent
root=here.parent
sys.path.insert(0,str(root/'application'))
from remap import load,remap

def imageq_library(scratch):
    # Isolate the deployed conversion constants. The primary build remains pinned.
    source=(root/'solver/prune.c').read_text().replace('"prune.h"',f'"{root}/solver/prune.h"')
    for a,b in zip('4124564 3575761 1804375 2126729 7151522 0721750 0193339 1191920 9503041'.split(),
                   '4124 3576 1805 2126 7152 0722 0193 1192 9505'.split()):
        source=source.replace('.'+a,'.'+b)
    source=source.replace('d * d * d','0.008856').replace('x / (3 * d * d) + 4.0 / 29.0','7.787 * x + 16.0 / 116.0')
    (scratch/'lab.c').write_text(source)
    angular=(root/'angular/angular.c').read_text().replace('../solver/prune.c','lab.c').replace('rotation.inc',str(root/'angular/rotation.inc'))
    (scratch/'native.c').write_text(angular)
    lib=scratch/'imageq.so'
    subprocess.run(['cc','-O3','-ffp-contract=off','-fno-fast-math','-std=c11','-shared',scratch/'native.c','-o',lib],check=True)
    return lib

def main(scratch):
    mods={n:load(here/'build'/f'{f}.so',n) for n,f in [('angular','angular'),('published','adapter'),('rival','rival'),('indexed','indexed'),('prune','prune')]}
    mods['imageq-conversion']=load(imageq_library(scratch),'angular')
    output={}
    for job in json.loads((root/'data/manifest.json').read_text())['fixtures']:
        if job['split']!='heldout':continue
        name=job['id']
        size=(job['width'],job['height'])
        pixels=root/'data'/job['image_rgb']
        palette=root/'data'/job['palette_rgb']
        rgb=palette.read_bytes()
        src=scratch/'input.png'
        Image.frombytes('RGB',size,pixels.read_bytes()).save(src)
        (scratch/'palette.json').write_text(json.dumps([list(rgb[i:i+3]) for i in range(0,len(rgb),3)]))
        ref=(here/'evidence'/f'{name}.idx').read_bytes()
        times={m:[] for m in mods}
        rng=random.Random(2912)
        for repeat in range(12):
            roster=list(mods)
            rng.shuffle(roster)
            for m in roster:
                target=scratch/(m+'.png')
                start=time.perf_counter_ns()
                remap(mods[m],src,palette,target)
                elapsed=time.perf_counter_ns()-start
                if repeat:times[m].append(elapsed)
                if m!='imageq-conversion':
                    with Image.open(target) as im: assert im.tobytes()==ref
        js=scratch/'released.png'
        start=time.perf_counter_ns()
        subprocess.run(['node',root/'workflow/remap.cjs',src,scratch/'palette.json',js],check=True)
        js_cold=time.perf_counter_ns()-start
        with Image.open(js) as im: wanted=list(im.convert('RGB').getdata())
        def mismatch(m):
            with Image.open(scratch/(m+'.png')) as im: return sum(a!=b for a,b in zip(wanted,im.convert('RGB').getdata()))
        output[name]=dict(times_ns=times,imageq_cold_cli_ns=js_cold,released_rgb_differences={m:mismatch(m) for m in ('angular','imageq-conversion')})
    (here/'evidence/application.json').write_text(json.dumps(output,indent=2)+'\n')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:main(Path(tmp))
