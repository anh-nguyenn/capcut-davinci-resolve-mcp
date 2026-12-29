"""Prepare footage for review: 16 kHz speech audio, overview thumbnails and labelled contact sheets.

usage: python -m vlogkit.prep            (VLOGKIT_PROJECT set)
Safe to re-run: clips that are already prepared are skipped.
"""
import os, glob, subprocess
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
from . import lib as L

TW, TH = 192, 108


def step_for(d):
    return 3 if d < 30 else 5 if d < 90 else 8 if d < 240 else 12


def prep_clip(cid):
    f = L.FILES[cid]; d = L.clip_dur(cid); step = step_for(d)
    ov = os.path.join(L.DD, "ov", cid); wav = os.path.join(L.DD, "wav", cid + ".wav")
    if os.path.exists(os.path.join(ov, "meta.txt")) and (os.path.exists(wav) or not L.CLIPS[cid].get("audio")):
        return cid, False
    os.makedirs(ov, exist_ok=True); os.makedirs(os.path.dirname(wav), exist_ok=True)
    if L.CLIPS[cid].get("audio"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vn", "-ac", "1", "-ar", "16000", wav], stdin=subprocess.DEVNULL)
    vf = (f"fps=1/{step}:start_time={min(1.0, d/3):.2f}:round=down,scale={TW}:{TH}:force_original_aspect_ratio=decrease,"
          f"pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-an", "-vf", vf, "-q:v", "5", os.path.join(ov, "%03d.jpg")],
                   stdin=subprocess.DEVNULL)
    if not glob.glob(os.path.join(ov, "*.jpg")):            # nothing could be read: not prepared, so it is tried again and reported
        return cid, None
    open(os.path.join(ov, "meta.txt"), "w").write(f"{step} {d}")
    return cid, True


def sheets(cols=10, rows=11):
    out_dir = os.path.join(L.DD, "sheets"); os.makedirs(out_dir, exist_ok=True)
    for old in glob.glob(os.path.join(out_dir, "ov_*.jpg")):
        os.remove(old)
    cells = []
    for cid in L.PROJECT["clips"]:
        d = os.path.join(L.DD, "ov", cid)
        if not os.path.exists(os.path.join(d, "meta.txt")):
            continue
        step, dur = open(os.path.join(d, "meta.txt")).read().split(); step = float(step)
        for i, p in enumerate(sorted(glob.glob(os.path.join(d, "*.jpg")))):
            cells.append((cid, min(1.0, float(dur) / 3) + i * step, float(dur), p, i == 0))
    paths = []
    for s in range(0, len(cells), cols * rows):
        ch = cells[s:s + cols * rows]; sheet = Image.new("RGB", (cols * TW, ((len(ch) + cols - 1) // cols) * TH))
        for j, (cid, t, dur, p, first) in enumerate(ch):
            im = Image.open(p).convert("RGB").resize((TW, TH)); d = ImageDraw.Draw(im)
            lab = f"{cid} {t:.0f}s" + (f" /{dur:.0f}" if first else "")
            d.rectangle([0, 0, 6 * len(lab) + 6, 12], fill=(200, 0, 0) if first else (0, 0, 0)); d.text((3, 1), lab, fill=(255, 255, 0))
            sheet.paste(im, ((j % cols) * TW, (j // cols) * TH))
        out = os.path.join(out_dir, f"ov_{s // (cols * rows) + 1:02d}.jpg"); sheet.save(out, quality=74)
        paths.append(out); print(out, ch[0][0], "->", ch[-1][0], flush=True)
    return paths


def main():
    ids = list(L.PROJECT["clips"])
    with ThreadPoolExecutor(6) as ex:
        done = list(ex.map(prep_clip, ids))
    print(f"prepared {sum(1 for _, new in done if new)} new clips of {len(ids)}", flush=True)
    bad = [cid for cid, new in done if new is None]
    if bad:
        print("NO PICTURE COULD BE READ from these clips, so they are missing from the sheets (damaged file, unsupported format, full disk?): " + ", ".join(bad), flush=True)
    sheets()
    print("PREP DONE: each sheet cell is labelled 'clip-id seconds'; a red label marks the first frame of a clip (with its length).")


if __name__ == "__main__":
    main()
