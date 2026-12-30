"""Reuse the 0.11.1 geometry model, reading the new signed plates."""
from pathlib import Path
from math import sin, cos
import sys
import subprocess
from functools import lru_cache
from verify import read_face, DIRECT

sys.path.insert(0, str(Path('../focus').resolve()))
import check
import motion_test


def draw_plate(canvas, band, time, night=False, full=False):
    panel = check.group(band + (' night' if night else ' glide'))
    part = panel.find('PartImage')
    tile = check.sprites[part.find('Image').get('resource')]
    distance = 818 if band == 's' else 5 * 428 / 3 - 144
    angle = time * 0.10471975512
    x = round(int(panel.get('x')) - distance * sin(angle))
    y = round(int(panel.get('y')) + distance * cos(angle))
    canvas.alpha_composite(tile, (x + int(part.get('x')), y + int(part.get('y'))))


def simulate():
    (check.ROOT / "build").mkdir(parents=True, exist_ok=True)
    root, check.sprites = read_face(DIRECT)
    check.scene = root.find('Scene')
    check.plane_draw = draw_plate
    check.patch = lru_cache(12)(check.patch.__wrapped__)
    motion_test.verify()
    dest = Path('../docs/Exactograph-Turbo-0.12.0.mp4')
    dest.parent.mkdir(exist_ok=True)
    cmd = ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24',
           '-s','480x480','-r','60','-i','-','-c:v','libx264','-crf','17',
           '-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
    previous = None
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for i in range(780):
            raw, mint, violet, digest = motion_test.sweep(i)
            if 1.2 < i / 60 < 4.3:
                assert digest != previous
            previous = digest
            encoder.stdin.write(raw)
        encoder.stdin.close()
        assert encoder.wait() == 0
    print('780 frames with both scales, including rapid reversals and minute rollover')


if __name__ == '__main__':
    simulate()
