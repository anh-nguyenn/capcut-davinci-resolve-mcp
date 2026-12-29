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
R=sys.argv[1]; E=json.load(open(L.DD+"/edl.json")); FPS=E["fps"]
pr=json.loads(subprocess.run(["ffprobe","-v","error","-count_packets","-show_entries","stream=codec_name,width,height,r_frame_rate,nb_read_packets,sample_rate,channels,bit_rate:format=duration,size","-of","json",R],capture_output=True,text=True).stdout)
for s in pr["streams"][:2]: print({k:v for k,v in s.items()})
print("format",pr["format"],"| expected frames",E["total"],f"= {E['total']/FPS:.2f}s")
I,P=L.lufs(["-i",R]); print(f"render loudness {I} LUFS, true peak {P} dBFS")
a=L.load_audio(R,ch=1,sr=8000)[:,0]; b=L.load_audio(L.DD+"/sim_mix.wav",ch=1,sr=8000)[:,0]; n=min(len(a),len(b))
best=max(((np.corrcoef(a[2000+l:n-2000+l],b[2000:n-2000])[0,1],l) for l in range(-640,641,8)),key=lambda x:x[0])
print(f"audio vs intended mix: corr {best[0]:.4f} at lag {best[1]/8:.0f} ms; length diff {(len(a)-len(b))/8000:.3f}s")
l=best[1]; cc=[]
for c in E["chapters"]:
    i0=int(c["start"]/FPS*8000)+800; i1=int(c["end"]/FPS*8000)-800; cc.append(f"{c['name']} {np.corrcoef(a[i0+l:i1+l],b[i0:i1])[0,1]:.3f}")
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
    return Image.open(io.BytesIO(raw)).convert("RGB")
T=E["total"]; print("end fade brightness:",[round(float(np.asarray(frame(T-k).convert("L")).mean()),1) for k in (60,30,12,3)])
picks=[int(x) for x in sys.argv[2].split(",")] if len(sys.argv)>2 else [int(T*i/15) for i in range(15)]
ims=[]
for f in picks:
    im=frame(f); d=ImageDraw.Draw(im); d.rectangle([0,0,110,14],fill=(0,0,0)); d.text((3,2),f"{f} @{f/FPS:.1f}s",fill=(255,255,0)); ims.append(im)
cols=5; th=ims[0].size[1]; sheet=Image.new("RGB",(cols*480,((len(ims)+cols-1)//cols)*th))
for i,im in enumerate(ims): sheet.paste(im,((i%cols)*480,(i//cols)*th))
sheet.save(L.DD+"/render_check.jpg",quality=80); print("sheet",L.DD+"/render_check.jpg")
