"""Build the audio stems from the edit list: music (ducked under every voice), original audio (voices
and ambience), sound effects and, if used, narration; plus a simulated mix for checking the render.

usage: python -m vlogkit.audio [target LUFS, default -14] [flac|wav]

Each stem is a full-length file that starts at frame 0 of the timeline. Levels: music is normalised to
-17 LUFS per track and dips under speech; voices are levelled to their own target; the summed mix is
limited and brought to the target loudness. File names carry the build tag, because Resolve must never
be handed a changed file under a path it has already imported.
"""
import sys, os, json, subprocess
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from . import lib as L
from . import sfx as SFXLIB
_a=sys.argv[1:]; TARGET=float(_a[0]) if _a else -14.0; EXT=_a[1] if len(_a)>1 else "flac"; OUT=L.AUDIO_OUT; os.makedirs(OUT, exist_ok=True)
E=json.load(open(L.DD+"/edl.json")); FPS=E["fps"]; SR=L.SR; T=int(round(E["total"]/FPS*SR)); N=T+SR//2
MUSIC_LUFS=-17.0; SFX_TRIM=-3.0; DUCK_MERGE=0.8
db=lambda x: 10**(x/20.0)
def smooth(n): t=np.linspace(0,1,max(2,n)); return t*t*(3-2*t)
def loud(x):
    m=x.mean(axis=1); w=int(0.4*SR); h=w//4
    if len(m)<w: return 10*np.log10(np.mean(m**2)+1e-12)-0.69
    ms=np.array([np.mean(m[i:i+w]**2) for i in range(0,len(m)-w+1,h)])+1e-12
    ms=ms[ms>1e-7] if (ms>1e-7).any() else ms; g=ms[ms>ms.mean()*0.1]
    return 10*np.log10(g.mean())-0.69
def softclip(x,thr=0.35,ceil=0.5):
    a=np.abs(x); over=a>thr; y=x.copy(); y[over]=np.sign(x[over])*(thr+(ceil-thr)*np.tanh((a[over]-thr)/(ceil-thr))); return y
def fit(dst,a,x):
    """Where x, placed at index a of dst, lies inside it: (slice of dst, slice of x), both empty when it is outside.
    A voice-over, narration or sound that runs past the end of the video is cut there instead of stopping the mix."""
    a0=min(len(dst),max(0,a)); e=max(a0,min(len(dst),a+len(x))); return slice(a0,e),slice(a0-a,e-a)
CH=[]                                   # stretches of music: a chapter that continues the previous chapter's track (m0="continue") is part of its stretch
for c in E["chapters"]:
    if c.get("cont") and CH and CH[-1]["music"]==c["music"] and CH[-1]["end"]==c["start"]: CH[-1]["end"]=c["end"]
    else: CH.append(dict(c))
# ---------------- music
music=np.zeros((N,2))
for i,c in enumerate(CH):
    if c["music"] is None: continue
    prev=i>0 and CH[i-1]["music"] is not None; nxt=i<len(CH)-1 and CH[i+1]["music"] is not None; last=i==len(CH)-1
    s0=c["start"]/FPS; s1=c["end"]/FPS; xf=c["xf"]; pre=min(xf/2,c["m0"]) if prev else 0.0; post=xf/2 if nxt else (0.3 if last else 0.6)
    path=L.music_path(c["music"]); dur=(s1-s0)+pre+post
    x=L.load_audio(path,ss=c["m0"]-pre,t=dur)
    I,_=L.lufs(["-ss",f"{c['m0']:.2f}","-t",f"{min(s1-s0,90):.2f}","-i",path])
    if I is None or I<=-69.0: I,_=L.lufs(["-i",path])      # under 0.4 s, or silence there: nothing was measured (-70 is the meter's floor), so take the whole track's level
    g=db(MUSIC_LUFS-I+c.get("mgain",0.0)) if I is not None and I>-69.0 else 1.0; I=-70.0 if I is None else I; x=x*g
    n_in=int((pre*2 if prev else 0.03)*SR); n_out=int((post*2 if nxt else (2.8 if last else 1.2))*SR); n_in=min(n_in,len(x)); n_out=min(n_out,len(x)//2)
    env=np.ones(len(x))
    if n_in: env[:n_in]=np.sin(0.5*np.pi*smooth(n_in)) if prev else smooth(n_in)
    if n_out: env[-n_out:]*=(np.cos(0.5*np.pi*smooth(n_out)) if nxt else 1-smooth(n_out))
    p,q=fit(music,int(round((s0-pre)*SR)),x); music[p]+=(x*env[:,None])[q]
    print(f"music {c['name']:<9} {c['music']} LUFS {I:.1f} gain {20*np.log10(g):+.1f} dB  len {len(x)/SR:.1f}s")
CR=200; nE=N*CR//SR+2; env_db=np.zeros(nE); merged=[]
for a,b,d in sorted(E["duck"]):
    if merged and a-merged[-1][1]<DUCK_MERGE: merged[-1][1]=max(merged[-1][1],b); merged[-1][2]=min(merged[-1][2],d)
    else: merged.append([a,b,d])
for a,b,d in merged:
    d=min(d,-10.0); att=0.20; rel=0.50; i0=max(0,int((a-0.10-att)*CR)); i1=max(i0+1,int((a-0.10)*CR)); i2=int((b+0.08)*CR); i3=int((b+0.08+rel)*CR)
    seg=np.zeros(nE); v=(d*smooth(i1-i0))[:i1-i0]; p,q=fit(seg,i0,v); seg[p]=v[q]; seg[i1:i2]=d
    v=(d*(1-smooth(i3-i2)))[:i3-i2]; p,q=fit(seg,i2,v); seg[p]=v[q]
    env_db=np.minimum(env_db,seg)
music*=db(np.interp(np.arange(N)/SR,np.arange(nE)/CR,env_db))[:,None]
# ---------------- original audio
voice=np.zeros((N,2)); rep=[]
def bite(b):
    af="highpass=f=90,acompressor=threshold=-24dB:ratio=3:attack=10:release=150" if b["kind"]=="voice" else "highpass=f=120"
    raw=subprocess.run(["ffmpeg","-v","error","-ss",f"{b['t0']:.4f}","-t",f"{b['dur']:.4f}","-i",L.FILES[b["cid"]],"-map","0:a:0","-af",af,"-f","f32le","-ac","2","-ar",str(SR),"-"],capture_output=True).stdout
    return np.frombuffer(raw,dtype=np.float32).reshape(-1,2).astype(np.float64)
with ThreadPoolExecutor(6) as ex: clips=list(ex.map(bite,E["bites"]))
for b,x in zip(E["bites"],clips):
    if len(x)<SR//20: continue
    l0=loud(x); gain=min(b["lvl"]-l0, 26.0 if b["kind"]=="voice" else 14.0); x=softclip(x*db(gain))
    nf=int((0.025 if b["kind"]=="voice" else 0.08)*SR); nf=min(nf,len(x)//3); x[:nf]*=smooth(nf)[:,None]; x[-nf:]*=(1-smooth(nf))[:,None]
    p,q=fit(voice,int(round(b["at"]*SR)),x); voice[p]+=x[q]
    if b["kind"]=="voice": rep.append((b["cid"],b["t0"],l0,gain))
if rep: print(f"voice bites {len(rep)}; gain range {min(r[3] for r in rep):+.0f}..{max(r[3] for r in rep):+.0f} dB; hit gain cap: {[(r[0],round(r[1])) for r in rep if r[3]>=25.9]}")
# ---------------- narration (synthesized voice) on its own stem
narr=np.zeros((N,2))
for nrow in E.get("narr",[]):
    x=L.load_audio(nrow["wav"]); x=softclip(x*db(nrow["lvl"]-loud(x))); p,q=fit(narr,int(round(nrow["at"]*SR)),x); narr[p]+=x[q]
# ---------------- sfx
sfx=np.zeros((N,2)); cache={}
for name,t,lvl in E["sfx"]:
    if name not in cache:
        x=L.load_audio(SFXLIB.ensure(name)); cache[name]=x/(np.abs(x).max()+1e-9)
    x=cache[name]*db(lvl+10+SFX_TRIM); p,q=fit(sfx,max(0,int(round(t*SR))),x); sfx[p]+=x[q]
stems=[music,voice,sfx]+([narr] if E.get("narr") else [])
def limit(stems,thr_db):
    mix=sum(stems); Bk=96; nb=N//Bk; pk=np.abs(mix[:nb*Bk]).max(axis=1).reshape(nb,Bk).max(axis=1); thr=db(thr_db)
    g=np.minimum(1.0,thr/np.maximum(pk,1e-9)); gm=g.copy()
    for k in range(1,13): gm[k:]=np.minimum(gm[k:],g[:-k]); gm[:-k]=np.minimum(gm[:-k],g[k:])
    gs=np.minimum(np.convolve(gm,np.ones(11)/11,mode="same"),1.0); gf=np.interp(np.arange(N),np.arange(nb)*Bk+Bk/2,gs)[:,None]
    for s in stems: s*=gf
    return 20*np.log10(gs.min()), 100*np.mean(gs<0.999)
tmp=L.DD+"/sim_mix.wav"
r1=limit(stems,-3.6); L.save_audio(tmp,sum(stems)[:T]); I,P=L.lufs(["-i",tmp]); gain=TARGET-I
for s in stems: s*=db(gain)
r2=limit(stems,-2.2)
print(f"limiter pass 1: max {r1[0]:.1f} dB, active {r1[1]:.1f}% | loudness {I} -> gain {gain:+.1f} dB | pass 2: max {r2[0]:.1f} dB, active {r2[1]:.1f}%")
def save(name,x):
    p=f"{OUT}/{name}.{EXT}"; pr=subprocess.Popen(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","2","-i","-"]+(["-c:a","flac","-sample_fmt","s16"] if EXT=="flac" else ["-c:a","pcm_s16le"])+[p],stdin=subprocess.PIPE)
    pr.stdin.write(x[:T].astype(np.float32).tobytes()); pr.stdin.close(); pr.wait(); return p
names=["music (ducked)","original audio","sound effects","narrator"]; keys=["music","voice","sfx","narr"]; made={}
for key,nm,x in zip(keys,names,stems):
    made[key]=save(f"{L.SAFE_TITLE} - {nm} {E.get('tag','a')}",x); print(made[key], "peak %.1f dBFS"%(20*np.log10(np.abs(x[:T]).max()+1e-9)))
json.dump(made,open(L.DD+"/stems.json","w"),ensure_ascii=False)
L.save_audio(tmp,sum(stems)[:T]); I,P=L.lufs(["-i",tmp]); print(f"simulated mix: {I} LUFS, true peak {P} dBFS, length {T/SR:.2f}s")
