#!/usr/bin/env python3
"""Tempo / beat / bar / energy analysis with numpy only.
Usage: python -m vlogkit.beats <audio file> [--json out.json]
Decodes with ffmpeg to mono 22050 Hz float32.
"""
import sys, subprocess, json
import numpy as np

SR = 22050
HOP = 256
NFFT = 1024


def decode(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(SR),
         "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def stft_mag(x):
    n = 1 + (len(x) - NFFT) // HOP
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    win = np.hanning(NFFT).astype(np.float32)
    return np.abs(np.fft.rfft(x[idx] * win, axis=1)).astype(np.float32)


def onset_env(mag, lo=None, hi=None):
    m = mag if lo is None else mag[:, lo:hi]
    lm = np.log1p(100.0 * m)
    d = np.diff(lm, axis=0)
    d[d < 0] = 0
    o = d.sum(axis=1)
    o = np.concatenate([[0], o])
    # local mean removal
    k = 43  # ~0.5 s
    pad = np.pad(o, (k, k), mode="edge")
    c = np.cumsum(pad)
    mean = (c[2 * k:] - c[:-2 * k]) / (2 * k)
    o = o - mean[:len(o)]
    o[o < 0] = 0
    s = o.std()
    return o / s if s > 0 else o


def tempo_est(o, fps, lo=70, hi=180):
    n = len(o)
    ac = np.correlate(o, o, mode="full")[n - 1:]
    ac = ac / (ac[0] + 1e-9)
    best = None
    cands = []
    for bpm in np.arange(lo, hi + 0.01, 0.05):
        lag = 60.0 * fps / bpm
        # sample autocorr at lag and its multiples (harmonic sum), interpolated
        sc = 0
        for mult, w in ((1, 1.0), (2, 0.8), (4, 0.6), (0.5, 0.3)):
            L = lag * mult
            i = int(np.floor(L))
            if i + 1 >= len(ac):
                continue
            f = L - i
            sc += w * ((1 - f) * ac[i] + f * ac[i + 1])
        prior = np.exp(-0.5 * (np.log2(bpm / 115.0) / 0.9) ** 2)
        cands.append((sc * prior, bpm))
    cands.sort(reverse=True)
    return cands[0][1], cands[:8]


def beat_track(o, fps, bpm, tight=100.0):
    period = 60.0 * fps / bpm
    n = len(o)
    score = o.copy()
    back = -np.ones(n, dtype=int)
    lo = int(round(period * 0.5))
    hi = int(round(period * 2.0))
    offs = np.arange(-hi, -lo + 1)
    pen = -tight * (np.log(-offs / period)) ** 2
    for t in range(hi, n):
        prev = score[t + offs] + pen
        j = int(np.argmax(prev))
        score[t] = o[t] + prev[j]
        back[t] = t + offs[j]
    # best ending in the last period
    t = int(np.argmax(score[-int(period):])) + n - int(period)
    beats = [t]
    while back[t] >= 0:
        t = back[t]
        beats.append(t)
    return np.array(beats[::-1])


def refine_grid(beat_frames, fps):
    """Least squares constant-tempo fit: t = a + b*k. Returns a, b, residual std."""
    k = np.arange(len(beat_frames))
    t = beat_frames / fps
    b, a = np.polyfit(k, t, 1)
    res = t - (a + b * k)
    return a, b, res.std(), res


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    x = decode(path)
    dur = len(x) / SR
    mag = stft_mag(x)
    fps = SR / HOP
    o = onset_env(mag)
    bpm, cands = tempo_est(o, fps)
    beats = beat_track(o, fps, bpm)
    a, b, rstd, res = refine_grid(beats, fps)
    bpm_fit = 60.0 / b
    # low band onset (kick) per beat to guess downbeat phase
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    lo_o = onset_env(mag, 0, int(np.searchsorted(freqs, 150)))
    # energy per beat
    rms_frames = np.sqrt((mag ** 2).mean(axis=1))
    bt = beats
    lowhit = np.array([lo_o[max(0, f - 3):f + 4].max() for f in bt])
    full = np.array([o[max(0, f - 3):f + 4].max() for f in bt])
    # chroma-ish change per beat: spectral difference between the beat before and after
    def seg_spec(f0, f1):
        if f1 <= f0:
            f1 = f0 + 1
        s = np.log1p(50 * mag[f0:f1, :400]).mean(axis=0)
        return s / (np.linalg.norm(s) + 1e-9)
    change = np.zeros(len(bt))
    for i in range(1, len(bt) - 1):
        p = seg_spec(bt[i - 1], bt[i]); q = seg_spec(bt[i], bt[i + 1])
        change[i] = 1 - float(p @ q)
    phase_scores = []
    for ph in range(4):
        sel = np.arange(ph, len(bt), 4)
        phase_scores.append((float(lowhit[sel].mean()), float(change[sel].mean()), float(full[sel].mean())))
    # energy per bar-ish (4 beats) in dB
    ebeat = []
    for i in range(len(bt) - 1):
        seg = rms_frames[bt[i]:bt[i + 1]]
        ebeat.append(float(seg.mean()) if len(seg) else 0.0)
    ebeat = np.array(ebeat + [ebeat[-1] if ebeat else 0])
    out = {
        "duration": dur, "bpm_ac": float(bpm), "bpm_fit": float(bpm_fit),
        "grid_a": float(a), "grid_b": float(b), "grid_resid_ms": float(rstd * 1000),
        "n_beats": int(len(bt)), "beats": [round(float(f / fps), 4) for f in bt],
        "phase_scores": phase_scores,
        "beat_energy_db": [round(float(20 * np.log10(e + 1e-6)), 1) for e in ebeat],
        "beat_onset": [round(float(v), 2) for v in full],
        "beat_low": [round(float(v), 2) for v in lowhit],
        "beat_change": [round(float(v), 3) for v in change],
        "tempo_cands": [(round(float(s), 3), round(float(b_), 2)) for s, b_ in cands],
    }
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w") as fh:
            json.dump(out, fh)
    print(f"{path.split('/')[-1]}: dur={dur:.1f}s bpm_ac={bpm:.2f} bpm_fit={bpm_fit:.2f} "
          f"first_beat={a:.3f}s resid={rstd*1000:.0f}ms beats={len(bt)} "
          f"mean_onset_at_beat={full.mean():.2f}")
    print("  tempo cands:", out["tempo_cands"][:5])
    print("  phase(low,change,full):", [tuple(round(v, 2) for v in p) for p in phase_scores])
    # coarse energy profile: every 4 beats
    e4 = [np.mean(out["beat_energy_db"][i:i + 4]) for i in range(0, len(bt) - 3, 4)]
    print("  energy/4beats dB:", " ".join(f"{v:.0f}" for v in e4))


if __name__ == "__main__":
    main()
