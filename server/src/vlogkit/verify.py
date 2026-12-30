"""Check a finished render against the edit list.

usage: python -m vlogkit.verify <render file> [frame,frame,...]

Prints the container facts, loudness, how closely the render's sound matches the intended mix (overall and
per chapter; below about 0.98 something is missing or shifted), how far voices sit above the music, and
whether the end fades to black; writes a sheet of frames to <workspace>/render_check.jpg.
"""
import sys, os, json, subprocess, io
import numpy as np
from PIL import Image, ImageDraw
from . import lib as L
if len(sys.argv)<2: raise SystemExit(__doc__)
R=sys.argv[1]; E=json.load(open(L.DD+"/edl.json")); FPS=E["fps"]
pr=json.loads(subprocess.run(["ffprobe","-v","error","-count_packets","-show_entries","stream=codec_name,width,height,r_frame_rate,nb_read_packets,sample_rate,channels,bit_rate:format=duration,size","-of","json",R],capture_output=True,text=True).stdout)
if not pr.get("streams"): raise SystemExit(f"{R} cannot be read as a video file (not finished yet, or not a render?)")
for s in pr["streams"][:2]: print({k:v for k,v in s.items()})
print("format",pr["format"],"| expected frames",E["total"],f"= {E['total']/FPS:.2f}s")
SOUND=any("sample_rate" in s for s in pr["streams"])     # a render exported without sound is reported, not a reason to stop
if SOUND: I,P=L.lufs(["-i",R]); print(f"render loudness {I} LUFS, true peak {P} dBFS")
else: print("WARNING: the render has no sound track: export it again with audio")
a=L.load_audio(R,ch=1,sr=8000)[:,0] if SOUND else np.zeros(0); b=L.load_audio(L.DD+"/sim_mix.wav",ch=1,sr=8000)[:,0]; n=min(len(a),len(b))
if len(a)<len(b)-4000: print(f"WARNING: the render's sound ends {(len(b)-len(a))/8000:.1f}s before the edit does: it was cut short or trimmed, or its end is missing")
l=0; cc=[]
if n>=8000:
    best=max(((np.corrcoef(a[2000+l:n-2000+l],b[2000:n-2000])[0,1],l) for l in range(-640,641,8)),key=lambda x:x[0]); l=best[1]
    print(f"audio vs intended mix: corr {best[0]:.4f} at lag {best[1]/8:.0f} ms; length diff {(len(a)-len(b))/8000:.3f}s")
else: print(f"audio vs intended mix: too short to compare; length diff {(len(a)-len(b))/8000:.3f}s")
for c in E["chapters"]:         # only the part of a chapter that the render has can be compared
    i0=int(c["start"]/FPS*8000)+800; i1=min(int(c["end"]/FPS*8000)-800,len(a)-l,len(b))
    cc.append(f"{c['name']} "+(f"{np.corrcoef(a[i0+l:i1+l],b[i0:i1])[0,1]:.3f}" if i1-i0>=800 else "not compared (too short, or not in the render)"))
print("per chapter:"," | ".join(cc))
# voice-over-music margin for each spoken bite (stems)
try:
    ST=json.load(open(L.DD+"/stems.json")); mu=L.load_audio(ST["music"],ch=1,sr=8000)[:,0]; vo=L.load_audio(ST["voice"],ch=1,sr=8000)[:,0]; m=[]
    for bt in E["bites"]:
        if bt["kind"]!="voice": continue
        i0=int(bt["at"]*8000); i1=int((bt["at"]+bt["dur"])*8000); rv=np.sqrt(np.mean(vo[i0:i1]**2)+1e-12); rm=np.sqrt(np.mean(mu[i0:i1]**2)+1e-12); m.append(20*np.log10(rv/rm))
    if m: print(f"voice above music in {len(m)} spoken moments: min {min(m):+.1f} dB, median {np.median(m):+.1f} dB, max {max(m):+.1f} dB")
except Exception as e: print("stem check skipped",e)
def frame(f,w=480):
    raw=subprocess.run(["ffmpeg","-v","error","-ss",f"{f/FPS:.3f}","-i",R,"-frames:v","1","-vf",f"scale={w}:-1","-f","image2pipe","-vcodec","mjpeg","-pix_fmt","yuvj420p","-"],capture_output=True).stdout
    try: return Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception: return None            # no such frame: the render is shorter than the edit
T=E["total"]; print("end fade brightness:",[(lambda im: round(float(np.asarray(im.convert("L")).mean()),1) if im else "no frame")(frame(max(0,T-k))) for k in (60,30,12,3)])
picks=[int(x) for x in sys.argv[2].split(",")] if len(sys.argv)>2 else [int(T*i/15) for i in range(15)]
ims=[]
for f in picks:
    im=frame(f)
    if im is None: print(f"frame {f} is not in the render"); continue
    d=ImageDraw.Draw(im); d.rectangle([0,0,110,14],fill=(0,0,0)); d.text((3,2),f"{f} @{f/FPS:.1f}s",fill=(255,255,0)); ims.append(im)
if not ims: raise SystemExit("no frame could be read from the render")
cols=5; th=ims[0].size[1]; sheet=Image.new("RGB",(cols*480,((len(ims)+cols-1)//cols)*th))
for i,im in enumerate(ims): sheet.paste(im,((i%cols)*480,(i//cols)*th))
sheet.save(L.DD+"/render_check.jpg",quality=80); print("sheet",L.DD+"/render_check.jpg")
