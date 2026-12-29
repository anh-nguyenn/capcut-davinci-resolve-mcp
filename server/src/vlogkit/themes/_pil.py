"""Shared helpers for themes drawn with PIL."""
import os, textwrap
from PIL import Image, ImageDraw, ImageFont, ImageFilter

X, Y = 1920, 1080
SUP = "/System/Library/Fonts/Supplemental/"
FALLBACK = ["/System/Library/Fonts/Helvetica.ttc", SUP + "Arial Bold.ttf", SUP + "Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
_f = {}


def font(sz, path, idx=0):
    """Font at a size; falls back to a common system font when the wanted one is missing."""
    k = (sz, path, idx)
    if k not in _f:
        for p, i in [(path, idx)] + [(fb, 0) for fb in FALLBACK]:
            if os.path.exists(p):
                try:
                    _f[k] = ImageFont.truetype(p, sz, index=i); break
                except OSError:
                    continue
        else:
            _f[k] = ImageFont.load_default(sz)
    return _f[k]


def new():
    im = Image.new("RGBA", (X, Y), (0, 0, 0, 0)); return im, ImageDraw.Draw(im)


def wrap(t, n):
    out = []
    for para in str(t).split("\n"):
        out += textwrap.wrap(para, n, break_long_words=False) or [""]
    return out


def shadow(im, blur=14, off=(0, 8), alpha=0.55):
    a = im.split()[3].filter(ImageFilter.GaussianBlur(blur)); sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(a.point(lambda v: int(v * alpha)))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(sh, off); out.alpha_composite(im); return out


def paste_rot(base, layer, angle, center):
    base.alpha_composite(layer.rotate(angle, resample=Image.BICUBIC, center=center))
