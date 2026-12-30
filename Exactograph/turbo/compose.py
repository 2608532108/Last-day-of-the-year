"""Bake layers that share an affine transform. Preserve the live clock and radial marks."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from PIL import Image

BASE = Path('../packages/Exactograph-Smooth-Direct-0.11.1.apk')
FACE = Path('build/face')
ART = FACE / 'res/drawable-nodpi'
HOST = 'io.github.u2608532108.turbodial'


def plate(group, sprites):
    size = int(group.get('width')), int(group.get('height'))
    canvas = Image.new('RGBA', size)
    for section in group.findall('Group') or [group]:
        for part in section.iter('PartImage'):
            image = sprites[part.find('Image').get('resource')]
            assert image.size == (int(part.get('width')), int(part.get('height')))
            pos = tuple(int(part.get(axis)) + (0 if section is group else int(section.get(axis)))
                        for axis in ('x', 'y'))
            canvas.alpha_composite(image, pos)
    return canvas


def bake(group, sprites, key):
    canvas = plate(group, sprites)
    left, top, right, bottom = canvas.getbbox()
    # Symmetric padding keeps the layer pivot and subpixel phase stable.
    x = min(left, canvas.width - right) - 2
    y = min(top, canvas.height - bottom) - 2
    tile = canvas.crop((x, y, canvas.width-x, canvas.height-y))
    sprites[key] = tile
    for child in list(group):
        if child.tag in ('Group', 'PartImage'):
            group.remove(child)
    # The minute ink has an existing condition that skips the first tap.
    parent = group.find('Condition/Compare')
    if parent is None:
        parent = group
    for child in parent.findall('PartImage'):
        parent.remove(child)
    part = ET.SubElement(parent, 'PartImage', x=str(x), y=str(y),
                         width=str(tile.width), height=str(tile.height))
    ET.SubElement(part, 'Image', resource=key)
    assert plate(group, sprites).tobytes() == canvas.tobytes()


def build():
    assert sha256(BASE.read_bytes()).hexdigest() == 'aaec04e9d76d77dceb51c13dae12a7e1c48540b9b078e198c54d4eb76c4ecd7b'
    if FACE.exists():
        shutil.rmtree(FACE)
    ART.mkdir(parents=True)
    with ZipFile(BASE) as apk:
        root = ET.fromstring(apk.read('res/raw/watchface.xml').replace(b'smoothdial', b'turbodial'))
        sprites = {Path(p).stem: Image.open(BytesIO(apk.read(p))).convert('RGBA')
                   for p in apk.namelist() if p.endswith('.png')}
    for band in ('s', 'm'):
        for layer in ('fine', 'numbers', 'glide'):
            name = band + ' ' + layer
            bake(root.find(f".//Group[@name='{name}']"), sprites, band + '_' + layer + '_plate')
    # Reuse the minute plate in ambient mode.
    bake(root.find(".//Group[@name='m night']"), sprites, 'm_glide_plate')
    for key in {el.get('resource') for el in root.iter() if el.get('resource')} | {'preview'}:
        sprites[key].save(ART / (key + '.png'))
    for folder in ('raw', 'xml', 'values'):
        (FACE / 'res' / folder).mkdir()
    ET.indent(root)
    ET.ElementTree(root).write(FACE / 'res/raw/watchface.xml', encoding='utf-8', xml_declaration=True)
    info = ET.parse('../res/xml/watch_face_info.xml')
    ET.SubElement(info.getroot(), 'Editable', value='true')
    info.write(FACE / 'res/xml/watch_face_info.xml')
    values = ET.parse('../res/values/strings.xml')
    values.find("string[@name='app_name']").text = '精准时图 · 极速'
    ET.SubElement(values.getroot(), 'string', name='control').text = '刻度切换'
    values.write(FACE / 'res/values/strings.xml', encoding='utf-8')
    manifest = Path('../AndroidManifest.xml').read_text()
    manifest = manifest.replace('io.github.u2608532108.exactograph', HOST + '.watchfacepush.dial')
    (FACE / 'AndroidManifest.xml').write_text(manifest.replace('0.2.0','0.12.0').replace('versionCode="2"', 'versionCode="22"'))
    shared = Path('build/shared')
    shared.mkdir(exist_ok=True)
    for name in ('HubProvider', 'DialProvider', 'ModePump', 'WearUpdate'):
        source = Path('../focus/src', name + '.java').read_text()
        (shared / (name + '.java')).write_text(source.replace('smoothdial', 'turbodial'))


if __name__ == '__main__':
    build()
