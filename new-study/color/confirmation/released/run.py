"""Paired steady-state JS application replay with the released PNG pipeline."""
import json,shutil,subprocess,sys,tempfile
from pathlib import Path
from PIL import Image
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from application import imageq_library,root
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    lib=imageq_library(work)
    include=Path(shutil.which('node')).resolve().parents[1]/'include/node'
    addon=work/'angular.node'
    subprocess.run(['cc','-O3','-undefined','dynamic_lookup','-bundle','-I'+str(include),here/'bridge.c',lib,'-o',addon],check=True)
    jobs=[]
    for j in json.loads((root/'data/manifest.json').read_text())['fixtures']:
        if j['split']!='heldout':continue
        name=j['id']
        jobs.append(name)
        p,c=[(root/'data'/j[key]).read_bytes() for key in ('image_rgb','palette_rgb')]
        Image.frombytes('RGB',(j['width'],j['height']),p).save(work/(name+'.png'))
        (work/(name+'.json')).write_text(json.dumps([list(c[i:i+3]) for i in range(0,len(c),3)]))
    (work/'jobs.json').write_text(json.dumps(jobs))
    data=subprocess.check_output(['node',here/'compare.cjs',addon,work])
    (here.parent/'evidence/released.json').write_bytes(data)
