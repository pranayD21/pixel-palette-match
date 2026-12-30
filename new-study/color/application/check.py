"""Check palette ordering, duplicates and the pixels emitted by the actual encoder."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from PIL import Image
from remap import load, remap

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    palette = bytes([0,0,255,255,0,0,0,0,255])
    (root/'palette').write_bytes(palette)
    pixels = bytes([255,0,0,0,0,255]*3)
    Image.frombytes('RGB',(3,2),pixels).save(root/'source.png')
    remap(load(Path(sys.argv[1]),sys.argv[2]), root/'source.png', root/'palette', root/'out.png')
    with Image.open(root/'out.png') as output:
        assert output.mode == 'P'
        assert output.tobytes() == bytes([1,0]*3)
        assert output.convert('RGB').tobytes() == pixels
print('indexed PNG readback, pixel order and duplicate tie passed')
