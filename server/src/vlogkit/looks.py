"""Colour looks: small recipes turned into 3D LUT files that Resolve applies per clip.

usage: python -m vlogkit.looks presets                          list the built-in recipes
       python -m vlogkit.looks make <name>=<preset> ...          install looks for this project from presets
       python -m vlogkit.looks make '<name>={"contrast":0.1,...}'  ... or from your own recipe (JSON)

A recipe is applied in this order (all keys optional):
  wb        [r, g, b] multipliers (white balance; e.g. [1.05, 1, 0.94] warms)
  exposure  multiplier
  contrast  S-curve strength around `pivot` (0.05 gentle, 0.2 strong); lift (raises blacks, 0.03 = soft);
            gain; gamma (>1 brightens mid-tones); pivot (default 0.45)
  sat       saturation multiplier; vibrance (extra saturation for dull colours only)
  shadow / mid / high   [r, g, b] offsets added in the dark / middle / bright range (split toning)
  hues      list of [centre hue degrees, width, saturation x, brightness +, [r, g, b] shift]
            (hue 0 red, 30 skin/orange, 60 yellow, 120 green, 210 sky blue, 300 magenta)
  special   "sepia" | "nightvision" | "xray" | "mono"  (replaces the colour entirely)
Each look is written as <slug>_<name>.cube into Resolve's LUT folder "Vlogkit" and into the workspace.
Judge a look with `sheets look` on real frames before using it: skin first, then whites, then blacks.
"""
import os, sys, json
import numpy as np

N = 33
LUT_FOLDER = "Vlogkit"
RESOLVE_LUT_DIRS = ["/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT",
                    os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT")]


def grid():
    r = np.linspace(0, 1, N); B, G, R = np.meshgrid(r, r, r, indexing="ij")        # .cube order: red changes fastest
    return np.stack([R, G, B], -1).reshape(-1, 3)
def luma(x): return x @ np.array([0.2126, 0.7152, 0.0722])
def scurve(y, amt, pivot=0.45):
    a = 1 + amt; lo = pivot * np.power(np.clip(y / pivot, 0, None), a); hi = 1 - (1 - pivot) * np.power(np.clip((1 - y) / (1 - pivot), 0, None), a)
    return np.where(y < pivot, lo, hi)
def tone(x, contrast=0.0, lift=0.0, gain=1.0, gamma=1.0, pivot=0.45):
    y = luma(x); y2 = scurve(np.clip(y, 0, 1), contrast, pivot); y2 = np.power(np.clip(y2, 0, 1), 1 / gamma) * gain; y2 = lift + (1 - lift) * y2
    return x * np.where(y > 1e-5, y2 / np.maximum(y, 1e-5), 1.0)[:, None]
def sat(x, amt, vibrance=0.0):
    y = luma(x)[:, None]; c = x - y; chroma = np.sqrt((c ** 2).sum(1))[:, None]
    return y + c * (amt + vibrance * (1 - np.clip(chroma / 0.35, 0, 1)))
def split(x, shadow=(0, 0, 0), high=(0, 0, 0), mid=(0, 0, 0)):
    y = np.clip(luma(x), 0, 1)[:, None]
    return x + (1 - y) ** 2.2 * np.array(shadow) + y ** 2.2 * np.array(high) + 4 * y * (1 - y) * np.array(mid)
def hsv(x):
    mx = x.max(1); mn = x.min(1); d = mx - mn; h = np.zeros(len(x)); m = d > 1e-6; r, g, b = x[:, 0], x[:, 1], x[:, 2]
    i = m & (mx == r); h[i] = ((g[i] - b[i]) / d[i]) % 6
    i = m & (mx == g) & (mx != r); h[i] = (b[i] - r[i]) / d[i] + 2
    i = m & (mx == b) & (mx != r) & (mx != g); h[i] = (r[i] - g[i]) / d[i] + 4
    return h * 60, np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0), mx
def hue_adj(x, center, width, satmul=1.0, lum=0.0, shift=(0, 0, 0)):
    h, s, _v = hsv(np.clip(x, 0, 1)); dd = np.abs((h - center + 180) % 360 - 180)
    w = (np.clip(1 - dd / width, 0, 1) ** 1.5 * np.clip(s / 0.25, 0, 1))[:, None]; y = luma(x)[:, None]; c = x - y
    return y + c * (1 + (satmul - 1) * w) + w * lum + w * np.array(shift)


def _xray(x):
    t = np.clip((np.clip(luma(x), 0, 1) - 0.06) / 0.80, 0, 1)
    stops = np.array([[0.05, 0.16, 0.55], [0.10, 0.55, 0.40], [0.95, 0.55, 0.10], [0.98, 0.86, 0.55], [0.97, 0.98, 0.96]]); pos = np.array([0.0, 0.28, 0.55, 0.80, 1.0])
    return np.stack([np.interp(t, pos, stops[:, c]) for c in range(3)], -1)
SPECIAL = {
    "sepia": lambda x: (lambda y: np.stack([y * 1.06 + 0.03, y * 0.98 + 0.02, y * 0.82 + 0.015], 1))(scurve(np.clip(luma(x) * 0.94 + 0.03, 0, 1), 0.12)),
    "nightvision": lambda x: (lambda y: np.stack([y * 0.16, y * 1.0 + 0.02, y * 0.22], 1))(scurve(np.clip(luma(x) ** 0.62 * 1.25, 0, 1), 0.25)),
    "mono": lambda x: (lambda y: np.stack([y, y, y], 1))(scurve(np.clip(luma(x), 0, 1), 0.10)),
    "xray": _xray,
}

PRESETS = {
    # everyday, natural
    "clean":        dict(doc="bright and clean with lively colour; indoor daylight, terminals, cafes", wb=[0.985, 1.0, 1.035], contrast=0.09, lift=0.004, gamma=1.03, pivot=0.42, sat=1.08, vibrance=0.14, shadow=[-0.004, 0.004, 0.012], high=[0.012, 0.005, -0.010]),
    "soft_cool":    dict(doc="soft and slightly cool; cabins, cars, quiet interiors at night", wb=[0.99, 1.0, 1.03], contrast=0.05, lift=0.016, gain=0.99, gamma=1.03, pivot=0.40, sat=0.98, vibrance=0.10, shadow=[-0.004, 0.004, 0.022], high=[0.014, 0.004, -0.006]),
    "night_city":   dict(doc="deeper contrast, teal shadows, warm lamps, neon kept; streets after dark", wb=[1.0, 0.995, 1.0], contrast=0.11, lift=0.010, gain=1.01, gamma=1.07, pivot=0.34, sat=1.10, vibrance=0.12, shadow=[-0.006, 0.006, 0.022], high=[0.022, 0.008, -0.016]),
    "green_fix":    dict(doc="pulls back the green-yellow cast of sodium/fluorescent street lamps", wb=[1.035, 0.945, 1.06], contrast=0.09, lift=0.008, gain=1.03, gamma=1.05, pivot=0.36, sat=0.90, vibrance=0.08, shadow=[-0.004, 0.002, 0.016], high=[0.016, 0.0, -0.006]),
    # storybook pastel
    "pastel_day":   dict(doc="storybook pastel for gardens and daylight: cream highlights, softened greens, lifted blacks", wb=[1.05, 1.0, 0.94], contrast=0.06, lift=0.045, gamma=1.04, sat=0.93, vibrance=0.12, shadow=[0.004, 0.012, 0.014], high=[0.03, 0.014, -0.02], mid=[0.01, 0.002, -0.006], hues=[[115, 45, 0.80, 0.015, [0.012, 0.0, -0.012]], [20, 28, 1.10, 0.01, [0.012, 0.002, -0.004]], [210, 40, 0.85, 0.02, [-0.01, 0.008, 0.004]]]),
    "amber_room":   dict(doc="wooden interiors and shops: amber and rose, gentle contrast", wb=[1.035, 1.0, 0.955], contrast=0.08, lift=0.035, sat=0.96, vibrance=0.10, shadow=[0.006, 0.004, 0.008], high=[0.028, 0.01, -0.018], hues=[[10, 30, 1.12, 0.008, [0.012, 0.0, 0.004]]]),
    "peach_street": dict(doc="late-afternoon street: peach sky, creamy whites", wb=[1.06, 1.0, 0.93], contrast=0.10, lift=0.035, gamma=1.03, sat=0.95, vibrance=0.14, shadow=[0.0, 0.008, 0.018], high=[0.036, 0.012, -0.024], hues=[[210, 45, 0.78, 0.03, [0.01, 0.012, -0.004]], [25, 30, 1.10, 0.008, [0.01, 0, 0]]]),
    "warm_night":   dict(doc="night markets and fairy lights: warm tungsten, rich reds and greens, soft blacks", wb=[1.03, 1.0, 0.97], contrast=0.12, lift=0.02, gamma=1.05, pivot=0.4, sat=1.0, vibrance=0.12, shadow=[0.004, 0.006, 0.012], high=[0.026, 0.008, -0.016], hues=[[5, 25, 1.15, 0.0, [0.012, 0, 0]], [140, 40, 1.08, 0.0, [0, 0, 0]]]),
    "neon":         dict(doc="LED and neon scenes: keeps the colour, adds a little rose", contrast=0.10, lift=0.015, gamma=1.04, pivot=0.4, sat=1.05, vibrance=0.05, shadow=[0.008, 0.0, 0.014], high=[0.016, 0.0, 0.006]),
    # documentary
    "doc_rich":     dict(doc="big nature-documentary look: deep contrast, rich colour, teal shadows, golden highlights", wb=[1.02, 1.0, 0.97], contrast=0.22, lift=-0.004, gamma=0.98, pivot=0.42, sat=1.10, vibrance=0.22, shadow=[-0.012, 0.006, 0.022], high=[0.03, 0.016, -0.02], hues=[[120, 50, 1.12, -0.01, [0, 0.006, 0]], [25, 30, 1.06, 0.006, [0.008, 0.002, 0]]]),
    "doc_soft":     dict(doc="the documentary look for harsh daylight: less contrast, highlights rolled off", wb=[1.02, 1.0, 0.97], exposure=0.93, contrast=0.13, gamma=0.96, pivot=0.40, sat=1.10, vibrance=0.22, shadow=[-0.010, 0.006, 0.020], high=[0.022, 0.012, -0.016], hues=[[120, 50, 1.12, -0.01, [0, 0.006, 0]], [25, 30, 1.06, 0.006, [0.008, 0.002, 0]]]),
    "dusk":         dict(doc="evening and blue hour: cool shadows, warm highlights", wb=[0.99, 1.0, 1.03], contrast=0.18, gamma=1.03, pivot=0.38, sat=1.06, vibrance=0.15, shadow=[-0.01, 0.004, 0.026], high=[0.03, 0.012, -0.014]),
    # home-video tape
    "tape":         dict(doc="home-video tape: milky blacks, soft highlights, faded colour with warm skin", wb=[1.03, 1.0, 0.95], exposure=0.93, contrast=0.04, lift=0.045, gain=0.95, gamma=0.96, pivot=0.42, sat=0.90, vibrance=0.12, shadow=[-0.004, 0.012, 0.030], high=[0.030, 0.006, -0.022]),
    "tape_gold":    dict(doc="the tape look at golden hour: warmer", wb=[1.06, 1.0, 0.91], exposure=0.93, contrast=0.05, lift=0.045, gain=0.95, gamma=0.96, pivot=0.42, sat=0.94, vibrance=0.12, shadow=[0.0, 0.010, 0.026], high=[0.040, 0.012, -0.030]),
    "tape_night":   dict(doc="the tape look at night: neon kept, lifted blue-black", wb=[1.0, 0.99, 1.02], contrast=0.08, lift=0.05, gain=0.96, gamma=1.04, pivot=0.36, sat=1.02, vibrance=0.10, shadow=[0.004, 0.004, 0.036], high=[0.024, -0.004, 0.016]),
    "faded_memory": dict(doc="flashbacks and memories: paler and cooler", wb=[0.99, 1.0, 1.02], exposure=0.94, contrast=0.02, lift=0.06, gain=0.93, gamma=0.97, pivot=0.42, sat=0.72, shadow=[-0.006, 0.010, 0.034], high=[0.016, 0.006, -0.006]),
    # effects
    "sepia":        dict(doc="old-photograph sepia, for history lessons and 'archive' gags", special="sepia"),
    "night_vision": dict(doc="green low-light camera, for wildlife-documentary gags", special="nightvision"),
    "xray":         dict(doc="baggage-scanner false colour, for 'inspection' gags", special="xray"),
    "mono":         dict(doc="black and white with a little contrast", special="mono"),
}


def apply(recipe, x=None):
    x = grid() if x is None else x
    if recipe.get("special"):
        return SPECIAL[recipe["special"]](x)
    x = x * np.array(recipe.get("wb", [1, 1, 1])) * recipe.get("exposure", 1.0)
    x = tone(x, recipe.get("contrast", 0.0), recipe.get("lift", 0.0), recipe.get("gain", 1.0), recipe.get("gamma", 1.0), recipe.get("pivot", 0.45))
    x = sat(x, recipe.get("sat", 1.0), recipe.get("vibrance", 0.0))
    x = split(x, recipe.get("shadow", (0, 0, 0)), recipe.get("high", (0, 0, 0)), recipe.get("mid", (0, 0, 0)))
    for h in recipe.get("hues", []):
        x = hue_adj(x, h[0], h[1], h[2] if len(h) > 2 else 1.0, h[3] if len(h) > 3 else 0.0, h[4] if len(h) > 4 else (0, 0, 0))
    return x


def _dirs():
    from . import lib as L
    out = [os.path.join(L.DD, "looks")]
    if os.environ.get("VLOGKIT_LUT_DIR"):           # tests and unusual installs: write Resolve's copy here instead
        return out + [os.environ["VLOGKIT_LUT_DIR"]]
    for base in RESOLVE_LUT_DIRS:
        if os.path.isdir(base) and os.access(base, os.W_OK):
            out.append(os.path.join(base, LUT_FOLDER)); break
    return out


def file_name(name):
    from . import lib as L
    return f"{L.SLUG}_{name}.cube"


def cube_path(name):
    from . import lib as L
    p = os.path.join(L.DD, "looks", file_name(name))
    if not os.path.exists(p):
        raise SystemExit(f"look '{name}' has not been made for this project; run looks make {name}=<preset or recipe>")
    return p


def make(name, recipe):
    """recipe: preset name or dict. Returns the paths written."""
    from . import lib as L
    if isinstance(recipe, str):
        if recipe not in PRESETS:
            raise SystemExit(f"unknown preset '{recipe}'. Presets: {', '.join(PRESETS)}")
        recipe = PRESETS[recipe]
    recipe = {k: v for k, v in recipe.items() if k != "doc"}
    if recipe.get("special") and recipe["special"] not in SPECIAL:
        raise SystemExit(f"look '{name}': unknown special {recipe['special']!r}. It can be: {', '.join(SPECIAL)}")
    try:
        with np.errstate(all="ignore"):
            x = apply(recipe)
    except (ArithmeticError, TypeError, ValueError, IndexError) as e:
        raise SystemExit(f"look '{name}': the recipe cannot be applied ({type(e).__name__}: {e}). Check the shape of each value against looks_presets.")
    if not np.isfinite(x).all():                    # gamma 0, pivot 0 or 1, a hue of width 0: the file would hold "nan" where numbers belong
        raise SystemExit(f"look '{name}': the recipe gives colours that are not numbers. gamma and every hue width must be above 0, pivot between 0 and 1.")
    x = np.clip(x, 0, 1); dirs = _dirs(); paths = []
    for d in dirs:
        os.makedirs(d, exist_ok=True); p = os.path.join(d, file_name(name))
        with open(p, "w") as f:
            f.write(f'TITLE "{L.SLUG}_{name}"\nLUT_3D_SIZE {N}\n'); f.write("\n".join("%.5f %.5f %.5f" % tuple(v) for v in x)); f.write("\n")
        paths.append(p)
    reg = os.path.join(L.DD, "looks", "recipes.json"); r = json.load(open(reg)) if os.path.exists(reg) else {}
    r[name] = recipe; json.dump(r, open(reg, "w"), indent=1)
    if len(dirs) < 2:
        print("WARNING: Resolve's LUT folder is not writable; the look exists only in the workspace and Resolve will not find it.")
    return paths


def main():
    a = sys.argv[1:]
    if not a or a[0] == "presets":
        for k, v in PRESETS.items():
            print(f"{k:<13} {v['doc']}\n{'':<13} recipe: {json.dumps({a: b for a, b in v.items() if a != 'doc'})}")
        return
    if a[0] == "make":
        for spec in a[1:]:
            name, val = spec.split("=", 1); val = val.strip()
            print(name, "->", make(name, json.loads(val) if val.startswith("{") else val)[-1])
        return
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
