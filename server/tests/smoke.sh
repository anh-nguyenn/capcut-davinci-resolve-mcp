#!/bin/bash
# Smoke test: generate a few seconds of test footage and run the pipeline up to the storyboard
# (everything except transcription and DaVinci Resolve). Uses a temporary folder and a temporary
# vlogkit home and LUT folder, so it does not touch your library, history or Resolve.
#
#   bash server/tests/smoke.sh            run and clean up
#   bash server/tests/smoke.sh --keep     leave the folder for inspection (its path is printed)
set -euo pipefail          # a step that fails must fail the test, also when its output goes through a pipe
HERE=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d "${TMPDIR:-/tmp}/vlogkit-smoke.XXXXXX"); D="$TMP/smoke day"; mkdir -p "$D/edit assets"
export VLOGKIT_HOME="$TMP/home"; export VLOGKIT_LUT_DIR="$TMP/luts"
export VLOGKIT_CAPCUT_DRAFTS="$TMP/capcut drafts"; export VLOGKIT_CAPCUT_MEDIA="$TMP/capcut media"; mkdir -p "$VLOGKIT_CAPCUT_DRAFTS"   # never the real CapCut
ff() { ffmpeg -v error -y "$@"; }
enc="-c:v libx264 -preset ultrafast -crf 28 -pix_fmt yuv420p -c:a aac -ar 48000 -ac 2"
ff -f lavfi -i "testsrc2=s=1280x720:r=30000/1001:d=10" -f lavfi -i "sine=f=330:d=10" -af volume=0.2 $enc "$D/1 first.mp4"
ff -f lavfi -i "mandelbrot=s=1280x720:r=30000/1001" -f lavfi -i "anoisesrc=c=pink:a=0.05:d=10" $enc -t 10 "$D/2 second.mp4"
ff -f lavfi -i "testsrc2=s=720x1280:r=60000/1001:d=6" -f lavfi -i "sine=f=220:d=6" -af volume=0.1 $enc "$D/10 vertical fast.mp4"
ff -f lavfi -i "testsrc=s=1600x1200" -frames:v 1 -update 1 "$D/IMG_0001.jpg"
# two minutes would be nicer, but 30 s of clicks at 120 bpm is enough for the beat tracker
ff -f lavfi -i "aevalsrc='0.6*sin(2*PI*(60+90*exp(-mod(t,0.5)*30))*t)*exp(-mod(t,0.5)*12)':s=44100:d=30" -ac 2 "$TMP/click.wav"
V() { uv run -q --project "$HERE" vlogkit "$D" "$@"; }
V project --title "Smoke Day"
V prep | tail -1
V music add "$TMP/click.wav" click | sed -n '1,1p'
V looks make day=clean old=sepia | tail -1
cat > "$D/edit assets/edit.py" <<'PY'
from vlogkit.dsl import *
theme("vhs")
CH("one", music="click", m0=2.0, look="day")
C("blue", dur=1.5, lines=[["SMOKE DAY", 40]], mode="PLAY")
e = S("001", 1.0, 4.0); subs(e, [(1.2, 3.8, "testing, testing")], kind="cc"); on(e, "stamp", time="AM 9:00", date="TODAY", role="title")
B("002", 3, n=4, x=2.0); B("002", 8, n=2, x=-2.0)
e = B("010", 2, n=4, fill=True); LAY("001", 5, trk=2, **place((1180, 80, 640, 360)))
e = F("001", 6.0, n=2); sfx("tapeclick", at=e["r"] / FPS)
CH("two", music="click", m0="continue", look="old")       # same song, new chapter
P("p001", n=2)
ova("vhsframe", 0, now(), role="frame")
finish()
PY
V compile
V gfx render
V audio | tail -1
V sheets story | tail -1
V resolve plan | sed -n '1,2p'
V capcut build --text-subtitles | sed -n '1,6p'
python3 -c "import json,sys,glob; J=json.load(open(glob.glob(sys.argv[1]+'/*/draft_info.json')[0])); assert J['duration']>0 and any(t['type']=='text' for t in J['tracks']) and sum(t['type']=='audio' for t in J['tracks'])>=3, 'capcut project incomplete'; print('capcut project ok:', len(J['tracks']), 'tracks')" "$VLOGKIT_CAPCUT_DRAFTS"
# a folder with camera-style names and no photos, and a clip borrowed from it by another project
mkdir -p "$TMP/other day"; cp "$D/2 second.mp4" "$TMP/other day/DSC_0042.MP4"; cp "$D/1 first.mp4" "$TMP/other day/DSC_0007.MP4"
uv run -q --project "$HERE" vlogkit "$TMP/other day" project | tail -1
V project --title "Smoke Day" --source "other=$TMP/other day" > /dev/null
printf 'from vlogkit.dsl import *\nCH("x", look="day")\nB("other:002", 2, dur=2.0)\nfinish()\n' > "$TMP/borrow.py"
V compile "$TMP/borrow.py" | sed -n '1,1p'
# refreshing the project must keep what the builds recorded (here: the CapCut project written above)
python3 -c "import json,sys; assert 'capcut' in json.load(open(sys.argv[1])), 'project refresh dropped the build record'" "$D/.vlogkit/project.json"
# a voice-over that outlasts the video by half a second is cut at the end: the compile says so, and the audio step still finishes
printf 'from vlogkit.dsl import *\nCH("x", look="day")\nB("001", 2, dur=2.0)\nVO("001", 1.0, 3.3)\nB("002", 2, dur=2.0)\nfinish()\n' > "$TMP/overrun.py"
V compile "$TMP/overrun.py" | grep -c "past the end of the video" > /dev/null
V audio | tail -1
# a step of 0 between frames is refused (it used to loop for ever)
if V sheets strip "$TMP/strip.jpg" "001:1:3:0" > /dev/null 2>&1; then echo "a frame step of 0 was accepted"; exit 1; fi
# the beauty pass: an edit is pointed at a smoothed copy that covers a shot, says which shots are new, and
# beauty=False keeps a shot as filmed (a hand-written record and a stand-in copy: generated footage has no faces)
mkdir -p "$D/edit assets/beauty"; ff -i "$D/1 first.mp4" -t 6 -an -c:v libx264 -preset ultrafast "$D/edit assets/beauty/001 beauty test.mp4"
cat > "$D/.vlogkit/beauty.json" <<'JSON'
{"v": 1, "sig": "smoke", "who": "everyone", "strength": 1.0, "clear": {"002": [[0.0, 4.0]]},
 "segments": [{"id": "beauty:001.test", "cid": "001", "file": "edit assets/beauty/001 beauty test.mp4", "sig": "smoke", "m": 30,
               "t0": 1.001, "t1": 7.007, "frames": 180, "dur": 6.006, "w": 1280, "h": 720, "fps": "30000/1001", "smoothed": 180}]}
JSON
printf 'from vlogkit.dsl import *\nCH("x", look="day")\nB("001", 2, dur=2.0)\nB("001", 3, dur=2.0, beauty=False)\nB("002", 1, dur=2.0)\nB("002", 6, dur=2.0)\nfinish()\n' > "$TMP/beauty.py"
V compile "$TMP/beauty.py" > "$TMP/beauty.txt"
grep -q "beauty: 1 shots use smoothed copies (everyone, strength 1); 1 do not show them; 1 kept as filmed" "$TMP/beauty.txt"
grep -q "beauty: 1 shots are new or changed" "$TMP/beauty.txt"
python3 -c "import json,sys; V=json.load(open(sys.argv[1]))['v']; e=[x for x in V if x.get('ocid')]; assert len(e)==1 and e[0]['cid']=='beauty:001.test' and e[0]['s']==e[0]['os']-30, e; print('beauty swap ok')" "$D/.vlogkit/edl.json"
rm "$D/.vlogkit/beauty.json"
# and its filter, on a drawn face (OpenCV comes with the command, as for the tool; no face models needed)
uv run -q --project "$HERE" --with "opencv-python-headless>=4.9,<5" vlogkit "$D" beauty selftest | tail -1
uv run -q --project "$HERE" vlogkit check | tail -1
echo "SMOKE TEST PASSED"
if [ "${1:-}" = "--keep" ]; then echo "kept: $D"; else rm -rf "$TMP"; fi
