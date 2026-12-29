"""Sound effects, synthesized with numpy (no downloads, no licences to track).

usage: python -m vlogkit.sfx list | all | <name> ...
In an edit script: sfx("pop"), sfx("whoosh_short", dt=-0.2, lvl=-20).
A file <footage>/sfx/<name>.wav (or .mp3) overrides the synthesized sound of that name, so you can drop
in your own recordings.
"""
import os, sys, subprocess, zlib
import numpy as np

SR = 48000
GEN = {}
rng = np.random.default_rng(7)


def fx(name, peak, doc):
    def deco(fn):
        GEN[name] = (fn, peak, doc); return fn
    return deco


def T(d): return np.arange(int(d * SR)) / SR
def env(t, a, dcy): return np.minimum(t / a, 1.0) * np.exp(-np.maximum(t - a, 0) / dcy)
def noise(n): return rng.standard_normal(n)


def bp(d, f0, f1, q=2.5):
    """noise through a band-pass that glides from f0 to f1 Hz"""
    n = int(d * SR); x = rng.standard_normal(n); Wn = 1024; Hn = 256
    pad = np.pad(x, (Wn, Wn)); win = np.hanning(Wn); out = np.zeros(len(pad)); freqs = np.fft.rfftfreq(Wn, 1 / SR); nfr = (len(pad) - Wn) // Hn
    for i in range(nfr):
        seg = pad[i * Hn:i * Hn + Wn] * win; S = np.fft.rfft(seg); c = f0 * (f1 / f0) ** (i / max(1, nfr - 1))
        out[i * Hn:i * Hn + Wn] += np.fft.irfft(S * np.exp(-0.5 * ((np.log(np.maximum(freqs, 1) / c)) * q) ** 2), Wn) * win
    return out[Wn:Wn + n]


def lp(x, k):
    y = np.empty_like(x); a = 0.0
    for i in range(len(x)):
        a += k * (x[i] - a); y[i] = a
    return y


def stereo(x, pan0=0.0, pan1=0.0):
    p = np.linspace(pan0, pan1, len(x)); return np.stack([x * np.cos((p + 1) * np.pi / 4), x * np.sin((p + 1) * np.pi / 4)], 1) * 1.414


# ---------------- movement
@fx("whoosh_short", -8, "quick pass-by, for fast cuts and things flying in")
def _():
    t = T(0.42); return stereo(bp(0.42, 500, 5000, 2.2) * np.sin(np.pi * t / 0.42) ** 2, -0.7, 0.7)
@fx("whoosh_long", -8, "longer rising pass-by, for scene changes")
def _():
    t = T(0.8); return stereo(bp(0.8, 300, 6000, 1.8) * np.sin(np.pi * (t / 0.8) ** 1.5) ** 2, 0.8, -0.8)
@fx("whoosh_down", -9, "falling pass-by, for things dropping away")
def _():
    t = T(0.5); return stereo(bp(0.5, 6000, 400, 2.0) * np.sin(np.pi * (t / 0.5) ** 0.8) ** 2, -0.5, 0.5)
@fx("whoosh", -12, "soft puff of air, for paper or cards sliding in")
def _():
    t = T(0.5); return lp(noise(len(t)), 0.12) * np.sin(np.pi * t / 0.5) ** 2
@fx("riser", -8, "2-second build-up before a reveal")
def _():
    t = T(2.2); ph = 2 * np.pi * np.cumsum(200 * 8 ** (t / 2.2)) / SR; return stereo((0.35 * np.sin(ph) + bp(2.2, 400, 9000, 1.5)) * (t / 2.2) ** 2.2, -0.3, 0.3)
@fx("boom", -4, "deep impact, for titles landing")
def _():
    t = T(1.6); ph = 2 * np.pi * np.cumsum(90 * np.exp(-t / 0.25) + 38) / SR; return stereo(np.sin(ph) * np.exp(-t / 0.45) + 0.5 * bp(1.6, 2500, 150, 1.2) * np.exp(-t / 0.08))
@fx("swell", -14, "airy swell, for gentle reveals")
def _():
    t = T(1.8); return bp(1.8, 500, 2500, 1.1) * np.sin(np.pi * t / 1.8) ** 2
@fx("drum", -6, "soft low drum hit, for documentary chapter titles")
def _():
    t = T(1.4); return np.sin(2 * np.pi * (55 + 30 * np.exp(-t / 0.06)) * t) * np.exp(-t / 0.5) + 0.3 * bp(1.4, 900, 200, 1.2) * np.exp(-t / 0.05)


# ---------------- cute / comedy
@fx("pop", -8, "cute pop, for captions and stickers appearing")
def _():
    t = T(0.14); ph = 2 * np.pi * np.cumsum(900 * np.exp(-t / 0.05) + 350) / SR; return stereo(np.sin(ph) * env(t, 0.002, 0.03))
@fx("boing", -10, "cartoon spring, for silly moments")
def _():
    t = T(0.5); f = 260 + 220 * np.exp(-t / 0.12) * np.sin(2 * np.pi * 13 * t) + 180 * t; return stereo(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(t, 0.004, 0.2))
@fx("ding", -10, "small bell, for a point scored or a correct answer")
def _():
    t = T(1.2); d = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / dc) for f, a, dc in ((1760, 1.0, 0.35), (3520, 0.45, 0.2), (5280, 0.2, 0.12), (2637, 0.3, 0.3)))
    return stereo(d * np.minimum(t / 0.002, 1))
@fx("sparkle", -12, "twinkling high pings, for food close-ups and pretty reveals")
def _():
    n = int(1.4 * SR); sp = np.zeros(n)
    for _k in range(22):
        s0 = int(rng.uniform(0, 1.0) * SR); f = rng.choice([2093, 2637, 3136, 3951, 4186, 5274, 6272]); d = T(0.35)
        pg = np.sin(2 * np.pi * f * d) * np.exp(-d / 0.07) * rng.uniform(0.4, 1.0); e = min(n, s0 + len(pg)); sp[s0:e] += pg[:e - s0]
    pan = np.sin(np.linspace(0, 9, n)); return np.stack([sp * (0.6 + 0.4 * pan), sp * (0.6 - 0.4 * pan)], 1)
@fx("tick", -12, "soft tick, for counters and lists")
def _():
    t = T(0.05); return stereo(np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.006))
@fx("tape_stop", -8, "record slowing to a stop, for freeze frames")
def _():
    t = T(0.45); ph = 2 * np.pi * np.cumsum(700 * (1 - t / 0.45) ** 2 + 60) / SR
    return stereo((np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.25 * bp(0.45, 3000, 200, 1.5)) * np.exp(-t / 0.3))
@fx("camera_shutter", -6, "camera click, for photos and freeze frames")
def _():
    def click(d, f, dc): return bp(d, f, f * 0.8, 3.0) * np.exp(-T(d) / dc)
    sh = np.zeros(int(0.22 * SR)); a = click(0.05, 3500, 0.006); b = click(0.08, 2200, 0.012); sh[:len(a)] += a; o = int(0.075 * SR); sh[o:o + len(b)] += b * 0.9
    tt = T(0.22); return stereo(sh + 0.25 * np.sin(2 * np.pi * 180 * tt) * np.exp(-tt / 0.01))
@fx("gong", -5, "deep gong with a long tail, for arrivals and grand moments")
def _():
    t = T(4.5); g = sum(a * np.sin(2 * np.pi * f * t + p0) * np.exp(-t / dc) for f, a, dc, p0 in ((98, 1.0, 2.2, 0), (99.3, 0.7, 2.0, 1), (196.8, 0.55, 1.6, 2), (263.5, 0.4, 1.2, 0.5), (331, 0.3, 1.0, 1.2), (447, 0.22, 0.8, 2.2), (592, 0.15, 0.6, 0.3), (761, 0.1, 0.45, 1.7)))
    return stereo(g * np.minimum(t / 0.004, 1) + 0.15 * bp(4.5, 1800, 400, 1.3) * np.exp(-t / 0.06))
@fx("sleigh", -13, "sleigh bells, for festive moments")
def _():
    t = T(1.1); sb = np.zeros(len(t))
    for h in range(5):
        s0 = int(h * 0.16 * SR); d = T(0.5); j = sum(np.sin(2 * np.pi * f * d + ph) * np.exp(-d / 0.09) for f, ph in ((5200, 0), (6100, 1), (7300, 2), (8700, 0.5), (4100, 1.3))) * (0.6 + 0.4 * rng.random())
        e = min(len(sb), s0 + len(j)); sb[s0:e] += j[:e - s0]
    return sb


# ---------------- paper, typewriter
def _key(f, lo):
    t = T(0.09); return bp(0.09, f, f * 0.6, 3.0) * np.exp(-t / 0.008) + 0.5 * np.sin(2 * np.pi * lo * t) * np.exp(-t / 0.018) + 0.25 * bp(0.09, 900, 500, 2) * np.exp(-t / 0.02)
@fx("key1", -9, "typewriter key (variant 1)")
def _(): return _key(3200, 150)
@fx("key2", -9, "typewriter key (variant 2)")
def _(): return _key(2700, 170)
@fx("key3", -9, "typewriter key (variant 3)")
def _(): return _key(3600, 135)
@fx("carriage", -9, "typewriter carriage return with bell")
def _():
    t = T(0.9); z = np.zeros(len(t))
    for j in range(14):
        s0 = int((0.02 + j * 0.022) * SR); c = bp(0.03, 2500 + 60 * j, 2000, 3) * np.exp(-T(0.03) / 0.004); z[s0:s0 + len(c)] += c * 0.6
    bell = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / dc) for f, a, dc in ((2093, 1.0, 0.3), (4186, 0.4, 0.15), (6279, 0.15, 0.08)))
    return z + np.concatenate([np.zeros(int(0.36 * SR)), bell[:len(t) - int(0.36 * SR)]]) * 0.8
@fx("page", -12, "soft page turn, for chapter cards")
def _():
    t = T(0.5); return bp(0.5, 1200, 4200, 1.4) * np.sin(np.pi * (t / 0.5) ** 0.7) ** 2
@fx("stamp", -4, "rubber stamp thud, for stamps and verdicts")
def _():
    t = T(0.35); return np.sin(2 * np.pi * (70 + 90 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.07) + 0.6 * lp(noise(len(t)), 0.25) * np.exp(-t / 0.02) + 0.15 * noise(len(t)) * np.exp(-t / 0.006)


# ---------------- signs, boards, announcements
def _flaptick(f=2400, d=0.03):
    t = T(d); return (noise(len(t)) * 0.7 + np.sin(2 * np.pi * f * t)) * np.exp(-t / 0.006) + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.012)
def _clatter(dur, rate0, rate1):
    n = int(dur * SR); x = np.zeros(n + 4000); t = 0.0
    while t < dur:
        k = _flaptick(f=rng.uniform(1800, 3400)); i = int(t * SR); x[i:i + len(k)] += k * rng.uniform(0.5, 1.0); t += rng.exponential(1.0 / (rate0 + (rate1 - rate0) * (t / dur)))
    return x[:n]
@fx("flaps", -10, "split-flap board row settling (1 s)")
def _(): return _clatter(0.95, 70, 14)
@fx("flapshort", -11, "short split-flap clatter")
def _(): return _clatter(0.45, 60, 18)
@fx("chime", -9, "three-note public-announcement chime")
def _():
    t = T(2.2); ch = np.zeros(len(t))
    for i, f in enumerate((659.25, 830.6, 987.77)):
        s0 = int(i * 0.36 * SR); tt = t[:len(t) - s0]; ch[s0:] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt) + 0.12 * np.sin(2 * np.pi * 3 * f * tt)) * np.exp(-tt / 0.55)
    return ch


# ---------------- video tape
@fx("static", -12, "burst of TV static")
def _():
    t = T(0.35); return bp(0.35, 3000, 5000, 0.9) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 60 * t)))
@fx("tapeclick", -7, "camcorder button / tape mechanism click")
def _():
    t = T(0.16); return np.sin(2 * np.pi * 95 * t) * np.exp(-t / 0.03) + 0.6 * bp(0.16, 1800, 900, 2.5) * np.exp(-t / 0.012)
@fx("rewind", -12, "tape rewinding whirr (1.6 s)")
def _():
    t = T(1.6); ph = 2 * np.pi * np.cumsum(300 + 900 * (t / 1.6) ** 0.6) / SR; return (0.15 * np.sign(np.sin(ph)) + bp(1.6, 1500, 4500, 1.2)) * (0.3 + 0.7 * (t / 1.6))
@fx("beep", -16, "1 kHz beep, for censoring or countdowns")
def _():
    t = T(0.6); return np.sin(2 * np.pi * 1000 * t) * (t < 0.5)


def make(name):
    global rng
    fn, peak, _doc = GEN[name]; rng = np.random.default_rng(zlib.crc32(name.encode()))     # same sound every time
    x = np.asarray(fn(), dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    x = x * (10 ** (peak / 20) / (np.abs(x).max() + 1e-12)); a = int(0.002 * SR); b = int(0.02 * SR)
    x[:a] *= np.linspace(0, 1, a)[:, None]; x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x


def ensure(name, out_dir=None):
    """Path of the sound `name`: the user's own file if present, else the synthesized one (made on first use)."""
    from . import lib as L
    for ext in ("", ".wav", ".mp3", ".m4a", ".flac"):         # "" = the script named the file with its extension (the compile accepts that)
        own = os.path.join(L.SRC, "sfx", name + ext)
        if os.path.isfile(own):
            return own
    if name not in GEN:
        raise SystemExit(f"unknown sound effect '{name}'. Available: {', '.join(sorted(GEN))}")
    out_dir = out_dir or os.path.join(L.DD, "sfx"); os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, name + ".wav")
    if not os.path.exists(p):
        x = make(name)
        pr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", p], stdin=subprocess.PIPE)
        pr.stdin.write(x.astype(np.float32).tobytes()); pr.stdin.close(); pr.wait()
    return p


def catalog():
    return "\n".join(f"{n:<15} {GEN[n][2]}" for n in GEN)


if __name__ == "__main__":
    a = sys.argv[1:] or ["list"]
    if a == ["list"]:
        print(catalog())
    else:
        for n in (list(GEN) if a == ["all"] else a):
            print(ensure(n))
