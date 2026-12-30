"""Check removal of old visibility windows, plus resampling during expansion."""
import numpy as np
from PIL import Image, ImageChops
from simulate import check, draw_plate, read_face, DIRECT


def compare():
    root, sprites = read_face(DIRECT)
    for band in "sm":
        check.plane_info(band, False)
    original = check.scene, check.sprites

    def select(pair):
        check.scene, resources = pair
        check.sprites = resources.copy()
        check.orbit.cache_clear()
        check.patch.cache_clear()

    for band in 'sm':
        check.plane_info(band, False)
        for step in range(240):
            value = step / 4
            a = Image.new('RGBA', (480, 480))
            b = Image.new('RGBA', a.size)
            select(original)
            check.plane_draw(a, band, value)
            select((root.find('Scene'), sprites))
            draw_plate(b, band, value)
            diff = ImageChops.difference(a, b)
            assert not ImageChops.multiply(diff.getchannel('A'), check.mask).getbbox()
            assert not ImageChops.multiply(diff.convert('RGB'), check.mask.convert('RGB')).getbbox()
        select(original)
    print('480 stable positions match, including second and minute boundaries')

    rows = []
    for i in range(43):
        t = i / 60
        seconds = (59.8 + t) % 60
        args = (seconds, 10 + (t - 0.2) / 60, check.progress(t, [0], 0), 0)
        select(original)
        before = check.render(*args, scales_only=True)
        select((root.find('Scene'), sprites))
        after = check.render(*args, scales_only=True)
        delta = np.array(ImageChops.difference(before, after)).max(axis=2)
        rows.append((delta.mean(), (delta > 32).sum()))
    print('43 samples, largest frame mean and most pixels with delta >32:', np.max(rows, axis=0))
    assert rows[0][0] == rows[-1][0] == 0


if __name__ == '__main__':
    compare()
