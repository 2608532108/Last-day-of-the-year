"""Check the published APK payload against the 0.11.1 signed input."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import json
import subprocess
import sys
from PIL import Image
from compose import BASE, plate

MAIN = Path('../packages/Exactograph-Turbo-0.12.0.apk')
DIRECT = Path('../packages/Exactograph-Turbo-Direct-0.12.0.apk')


def read_face(path):
    with ZipFile(path) as z:
        root = ET.fromstring(z.read('res/raw/watchface.xml').replace(b'smoothdial', b'turbodial'))
        art = {Path(p).stem: Image.open(BytesIO(z.read(p))).convert('RGBA')
               for p in z.namelist() if p.endswith('.png')}
    return root, art


def structure(node):
    return node.tag, node.attrib, (node.text or '').strip(), [structure(c) for c in node]


def verify():
    with ZipFile(MAIN) as host, ZipFile(DIRECT) as direct:
        with ZipFile(BytesIO(host.read('assets/default_watchface.apk'))) as inner:
            for p in inner.namelist():
                if p.endswith('.png') or p == 'res/raw/watchface.xml':
                    assert direct.read(p) == inner.read(p)
    old, images = read_face(BASE)
    new, sprites = read_face(DIRECT)
    for root in (old, new):
        print({tag: len(list(root.iter(tag))) for tag in ('PartImage','Group','Transform','Animation')})
    assert len(list(new.iter('Animation'))) == 150
    for name in ('s numbers','s fine','m numbers','m fine','s glide','m glide','m night'):
        a, b = [root.find(f".//Group[@name='{name}']") for root in (old, new)]
        assert len(list(b.iter('PartImage'))) == 1
        assert plate(a, images).tobytes() == plate(b, sprites).tobytes(), name
        for group in (a, b):
            for parent in list(group.iter()):
                for item in list(parent):
                    if item.tag in ('Group', 'PartImage'):
                        parent.remove(item)
    assert structure(old) == structure(new)
    for picture in new.iter('Image'):
        key = picture.get('resource')
        assert images[key].tobytes() == sprites[key].tobytes()
    usage = json.loads(Path('build/usage.json').read_text())
    assert usage['totalBytes'] < 500_000_000
    print('Seven source planes, motion paths, AOD, input and unchanged artwork verified')
    route = Path('../focus/test/route_test.py').read_text().replace('smoothdial','turbodial')
    test = Path('build/route_test.py')
    test.write_text(route.replace("'src/'+x", "'build/shared/'+x"))
    subprocess.run([sys.executable, str(test)], check=True)


if __name__ == '__main__':
    verify()
