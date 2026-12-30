"""Read transcripts.

usage: python -m vlogkit.transcript dump <max chars per clip> [clip ids ...|all] [--dir asr_en]
       python -m vlogkit.transcript words <clip>:<t0>:<t1> ...
"""
import sys, os, json
from . import lib as L

# lines speech models invent over music or silence
JUNK = ("subscribe", "đăng ký", "thanks for watching", "thank you for watching", "amara.org", "ghiền mì gõ", "la la school")


# a clip whose whole "transcript" is one of these is almost always noise, wind or music, not speech
LONE = ("thank you", "thanks", "you", "bye", "okay", "ok", "cảm ơn", "hẹn gặp lại", "ขอบคุณ")


def clean(segs):
    out = []; last = None
    for s in segs:
        t = s["text"].strip(); low = t.lower()
        junk = (not t or not any(c.isalnum() for c in t) or t == last or any(j in low for j in JUNK) or (len(set(t.split())) <= 1 and len(t.split()) > 3))
        last = t
        if not junk:
            out.append(s)
    if len(out) == 1 and out[0]["text"].strip().lower().strip(" .!?") in LONE:
        return []
    return out


def dump(mx, cids, sub="asr"):
    if cids in ([], ["all"]):
        cids = list(L.PROJECT["clips"])
    for cid in cids:
        p = L.asr_path(cid) if sub == "asr" else os.path.join(L.DD, sub, cid + ".json")
        if not os.path.exists(p):
            print(f"[{cid}] " + ("(no sound)" if not L.CLIPS[cid].get("audio") else "(not transcribed yet)")); continue
        line = " | ".join(f'{s["start"]:.0f}-{s["end"]:.0f} {s["text"].strip()}' for s in clean(json.load(open(p)).get("segments", [])))
        print(f"[{cid} {L.clip_dur(cid):.0f}s] {line[:mx] if line else '(no speech)'}")


def words(specs):
    for spec in specs:
        cid, t0, t1 = spec.rsplit(":", 2); t0, t1 = float(t0), float(t1)
        ws = [w for w in L.words(cid) if w[1] >= t0 and w[0] <= t1]; out = []; last = lastp = None
        for a, b, w in ws:
            if last is not None and a - last > 0.45:
                out.append(f"‖{a:.1f}")              # a pause: a natural cut point
            elif last is None or int(a) != int(lastp):
                out.append(f"[{a:.1f}]")
            out.append(w); last = b; lastp = a
        print(f"{cid} {t0:g}-{t1:g}:", " ".join(out), f"[end {ws[-1][1]:.1f}]" if ws else "(none)")


def main():
    a = sys.argv[1:]; sub = "asr"
    if "--dir" in a:
        i = a.index("--dir"); sub = a[i + 1]; del a[i:i + 2]
    if len(a) < 2:                              # no command, or a command with nothing to work on
        raise SystemExit(__doc__)
    if a[0] == "dump":
        dump(int(a[1]), a[2:], sub)
    elif a[0] == "words":
        words(a[1:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
