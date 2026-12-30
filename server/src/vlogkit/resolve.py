"""Build the edit as a timeline in DaVinci Resolve, render it, and export review frames.

usage: python -m vlogkit.resolve plan [--project NAME]     write the Lua chunks to <workspace>/lua and list them
       python -m vlogkit.resolve build [--project NAME]    run them through the Resolve bridge
       python -m vlogkit.resolve built                      mark the build as done (after running the chunks by hand)
       python -m vlogkit.resolve frames <out.jpg> f,f,...   one review picture with those timeline frames
       python -m vlogkit.resolve render | status

Resolve (free edition) cannot be scripted from outside, so everything is sent as Lua 5.1 to the bridge of
the "davinci" MCP server, which runs inside Resolve. If that server's Python package is found on this
machine, vlogkit talks to the bridge itself ("direct"); otherwise it writes the chunks to files and the
agent passes each one to the davinci server's run_lua tool, in order.

The build only ever adds: a new timeline (never the same name twice), two bins, imported media, one render
job. It refuses to run in a project other than the one it was planned for.

Hard-won rule: Resolve keeps what it knows about a media file by path. Replace a file it has already
imported and it goes on using the old length. So every build writes its graphics and stems under new
names (the build tag), and the tag advances after each successful build.
"""
import os, re, sys, json, glob, shutil, time
from fractions import Fraction
from . import lib as L
from .project import next_tag

LUA_DIR = os.path.join(L.DD, "lua")
ROW_LIMIT = 16000        # characters of row data per chunk
VNAMES = {1: "Picture", 2: "Layer A", 3: "Layer B", 4: "Layer C", 5: "Frames", 6: "Effects", 7: "Captions", 8: "Titles", 9: "Extra A", 10: "Extra B"}
FPS_NAMES = {"24000/1001": "23.976", "24": "24", "25": "25", "30000/1001": "29.97", "30": "30", "48": "48", "50": "50", "60000/1001": "59.94", "60": "60"}


def lq(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def llist(items):
    return "{" + ", ".join(lq(i) for i in items) + "}"


def num(v):
    return "%g" % v


# ---------------------------------------------------------------- the bridge
def bridge():
    """The davinci MCP server's bridge client, or None when its package is not installed here."""
    cands = [os.environ.get("VLOGKIT_DAVINCI_MCP", ""), os.path.expanduser("~/.local/share/davinci-resolve-mcp")]
    cands += glob.glob(os.path.expanduser("~/.claude/plugins/cache/*/davinci-resolve*/*"))
    cands += glob.glob(os.path.expanduser("~/.claude/plugins/marketplaces/*/davinci-resolve*")) + glob.glob(os.path.expanduser("~/.claude/plugins/marketplaces/*"))
    for base in cands:
        if base and os.path.exists(os.path.join(base, "davinci_mcp", "transport.py")):
            if base not in sys.path:
                sys.path.insert(0, base)
            try:
                from davinci_mcp.transport import BridgeClient
                return BridgeClient(log=lambda line: None)
            except Exception:
                continue
    return None


def run_lua(code, timeout=120):
    b = bridge()
    if b is None:
        raise SystemExit("NO_BRIDGE: the davinci MCP server package was not found on this machine; use 'plan' and pass each chunk to its run_lua tool.")
    try:
        return b.run(code, timeout=timeout).get("result")
    except Exception as e:
        raise SystemExit(f"Resolve bridge: {e}")


# ---------------------------------------------------------------- rows
def photo_assets(E):
    """Photos go to the graphics folder under letters-only names (Resolve would merge IMG_0001, IMG_0002 into an
    image sequence) with the camera's rotation applied. Returns {photo id: asset name}. The name is made from the
    photo's id, which never changes: a name made from its place in the list would pass to another photo when one
    is added or removed, and the copy already there (and in Resolve) would be shown in its place."""
    from PIL import Image, ImageOps
    out = {}
    for e in E["v"]:
        if e["k"] == "p" and e["cid"] not in out:
            name = "still" + "".join(chr(97 + int(c)) if c.isdigit() else c for c in e["cid"][1:])      # p012 -> stillabc
            dst = os.path.join(L.GFX_OUT, name + ".jpg")
            if not os.path.exists(dst):
                os.makedirs(L.GFX_OUT, exist_ok=True); ImageOps.exif_transpose(Image.open(L.PHOTOS[e["cid"]])).convert("RGB").save(dst, quality=95)
            out[e["cid"]] = name
    return out


def make_rows(E, photos):
    looks = sorted({e["look"] for e in E["v"] if e.get("look")}); code = {l: chr(65 + i) if i < 26 else "L" + str(i) for i, l in enumerate(looks)}
    fps = E["fps"]; base = []; lay = []
    for e in sorted(E["v"], key=lambda e: (e["trk"] != 1, e["r"], e["trk"])):
        cid = photos[e["cid"]] if e["k"] == "p" else e["cid"]; s, n = e["s"], e["n"]; f = [str(e["trk"]), e["k"] + cid, str(s), str(n), str(e["r"])]
        if e["k"] in "vf":
            cf = L.clip_fps(e["cid"])
            if abs(cf - fps) > 0.01:                       # source frames are counted at the clip's own rate
                f[2] = str(int(round(s / fps * cf))); f.append("sn=" + str(max(1, int(round(n / fps * cf)))))
        if e.get("x", 1.0) != 1.0: f.append("x=" + num(e["x"]))
        if e.get("look"): f.append("L=" + code[e["look"]])
        for k, a in (("zoom", "z"), ("pan", "p"), ("tilt", "t"), ("rot", "ro"), ("op", "o"), ("cm", "cm")):
            if k in e: f.append(a + "=" + num(e[k]))
        if "crop" in e and any(abs(c) > 0.6 for c in e["crop"]): f.append("c=" + ":".join(num(round(c)) for c in e["crop"]))
        if e.get("flipx"): f.append("fx=1")
        if e.get("dz"): f.append("dz=1")
        if e.get("tr"): f.append("tr=" + e["tr"])
        if e.get("fade"): f.append("fd=%d:%d" % tuple(e["fade"]))
        (base if e["trk"] == 1 else lay).append(",".join(f))
    ovs = []
    for o in sorted(E["ov"], key=lambda o: (o["trk"], o["r"])):
        f = [o["png"], str(o["r"]), str(o["n"]), str(o["trk"]), str(o["fi"]), str(o["fo"])]
        if "op" in o: f.append("o=" + num(o["op"]))
        if "cm" in o: f.append("cm=" + num(o["cm"]))
        if o.get("s"): f.append("s=" + str(o["s"]))
        if o.get("ext") == "mov": f.append("e=mov")
        ovs.append(",".join(f))
    return base, lay, ovs, code


def chunks(rows, lim=ROW_LIMIT):
    out = [[]]; n = 0
    for r in rows:
        if n + len(r) + 1 > lim and out[-1]:
            out.append([]); n = 0
        out[-1].append(r); n += len(r) + 1
    return [c for c in out if c]


# ---------------------------------------------------------------- Lua
def prelude(pname, tlname):
    return f"""local PNAME, TLNAME = {lq(pname)}, {lq(tlname)}
if not project then return {{error="no project is open in Resolve"}} end
if project:GetName() ~= PNAME then return {{error="wrong project open: " .. tostring(project:GetName()) .. " (expected " .. PNAME .. ")"}} end
local root = mediaPool:GetRootFolder()
local function bin(name) for _, sf in ipairs(root:GetSubFolderList()) do if sf:GetName() == name then return sf end end end
local function gettl() for i = 1, project:GetTimelineCount() do local t = project:GetTimelineByIndex(i); if t:GetName() == TLNAME then return t end end end
-- transitions are listed as track items too: count only items that come from the media pool
local function count(tl, t) local c = 0; for _, it in ipairs(tl:GetItemListInTrack("video", t)) do if it:GetMediaPoolItem() then c = c + 1 end end return c end
local function walk(f, fn) for _, c in ipairs(f:GetClipList()) do fn(c) end for _, sf in ipairs(f:GetSubFolderList()) do walk(sf, fn) end end
"""


ROW_LUA = r"""
local tl = gettl(); if not tl then return {error="timeline missing"} end
project:SetCurrentTimeline(tl)
local s = tl:GetStartFrame()
for t, n in pairs(EXP) do local have = count(tl, t); if have ~= n then return {error="track V" .. t .. " has " .. have .. " items, expected " .. n .. " (was this chunk already run?)"} end end
local foot, gfx = {}, {}
walk(root, function(c) local p = c:GetClipProperty("File Path"); local id = p and FILES[p]; if id then foot[id] = c end end)
local gb = bin(GBIN); if gb then for _, c in ipairs(gb:GetClipList()) do local nm = string.gsub(c:GetName(), "%.%w+$", ""); gfx[nm] = c end end
local cnt, errs = 0, {}
for row in string.gmatch(DATA, "[^;]+") do
  local f = {}; for v in string.gmatch(row .. ",", "([^,]*),") do f[#f+1] = v end
  local trk, k, cid, s0, n, r = tonumber(f[1]), string.sub(f[2],1,1), string.sub(f[2],2), tonumber(f[3]), tonumber(f[4]), tonumber(f[5])
  local o = {}; for i = 6, #f do local a, b = string.match(f[i], "^(%w+)=(.+)$"); if a then o[a] = b end end
  local clip = (k == "p" or k == "c" or k == "m") and gfx[cid] or foot[cid]; local it
  if not clip then return {error="clip not in the media pool: " .. f[2], cnt=cnt} end
  if k == "p" or k == "c" then
    local res = mediaPool:AppendToTimeline({{mediaPoolItem=clip, mediaType=1, trackIndex=trk, recordFrame=s+r}}); it = res and res[1]
    if it then it:SetEnd(s+r+n) end
  else
    local res = mediaPool:AppendToTimeline({{mediaPoolItem=clip, startFrame=s0, endFrame=s0+(tonumber(o.sn) or n), mediaType=1, trackIndex=trk, recordFrame=s+r}}); it = res and res[1]
    if it then
      if k == "f" then it:SetSpeed({Percentage=1.0}) elseif o.x then it:SetSpeed({Percentage=tonumber(o.x)*100}) end
      if o.sn and it:GetDuration() ~= n then it:SetEnd(s+r+n) end
    end
  end
  if not it then return {error="could not place " .. row, cnt=cnt} end
  if it:GetStart() ~= s+r or it:GetDuration() ~= n then errs[#errs+1] = "position " .. row .. " got " .. (it:GetStart()-s) .. "+" .. it:GetDuration() end
  if o.z then it:SetProperty("ZoomX", tonumber(o.z)); it:SetProperty("ZoomY", tonumber(o.z)) end
  if o.p then it:SetProperty("Pan", tonumber(o.p)) end
  if o.t then it:SetProperty("Tilt", tonumber(o.t)) end
  if o.ro then it:SetProperty("RotationAngle", tonumber(o.ro)) end
  if o.c then local a, b, c2, d = string.match(o.c, "([%d%.]+):([%d%.]+):([%d%.]+):([%d%.]+)"); it:SetProperty("CropLeft", tonumber(a)); it:SetProperty("CropRight", tonumber(b)); it:SetProperty("CropTop", tonumber(c2)); it:SetProperty("CropBottom", tonumber(d)) end
  if o.fx then it:SetProperty("FlipX", true) end
  if o.o then it:SetProperty("Opacity", tonumber(o.o)) end
  if o.cm then it:SetProperty("CompositeMode", tonumber(o.cm)) end
  if o.dz then it:SetProperty("DynamicZoomEnabled", true); it:SetProperty("DynamicZoomEase", 3) end
  if o.L then if not it:GetNodeGraph():SetLUT(1, LK[o.L]) then errs[#errs+1] = "look " .. row end end
  if o.tr == "dis" then if not it:AddTransition({type="Cross Dissolve", category="simple", position="start", alignment="center", duration=12}) then errs[#errs+1] = "transition " .. row end
  elseif o.tr == "dip" then if not it:AddTransition({type="Dip To Color Dissolve", category="simple", position="start", alignment="center", duration=16}) then errs[#errs+1] = "transition " .. row end end
  if o.fd then local a, b = string.match(o.fd, "(%d+):(%d+)"); it:SetFades({FadeIn=tonumber(a), FadeOut=tonumber(b)}) end
  cnt = cnt + 1
end
return {placed=cnt, errs=errs, endFrame=tl:GetEndFrame() - s}
"""

OV_LUA = r"""
local tl = gettl(); if not tl then return {error="timeline missing"} end
project:SetCurrentTimeline(tl)
local s = tl:GetStartFrame()
for t, n in pairs(EXP) do local have = count(tl, t); if have ~= n then return {error="track V" .. t .. " has " .. have .. " items, expected " .. n .. " (was this chunk already run?)"} end end
local gfx = {}
local gb = bin(GBIN); if gb then for _, c in ipairs(gb:GetClipList()) do local nm = string.gsub(c:GetName(), "%.%w+$", ""); gfx[nm] = c end end
local oc, errs = 0, {}
for row in string.gmatch(DATA, "[^;]+") do
  local f = {}; for v in string.gmatch(row .. ",", "([^,]*),") do f[#f+1] = v end
  local clip = gfx[f[1]]; local r, n, trk = tonumber(f[2]), tonumber(f[3]), tonumber(f[4])
  local o = {}; for i = 7, #f do local a, b = string.match(f[i], "^(%w+)=(.+)$"); if a then o[a] = b end end
  if not clip then return {error="overlay not in the graphics bin: " .. f[1], placed=oc} end
  local it
  if o.e == "mov" then local s0 = tonumber(o.s) or 0; local res = mediaPool:AppendToTimeline({{mediaPoolItem=clip, startFrame=s0, endFrame=s0+n, mediaType=1, trackIndex=trk, recordFrame=s+r}}); it = res and res[1]
  else local res = mediaPool:AppendToTimeline({{mediaPoolItem=clip, mediaType=1, trackIndex=trk, recordFrame=s+r}}); it = res and res[1]; if it then it:SetEnd(s+r+n) end end
  if not it then return {error="could not place " .. row, placed=oc} end
  if it:GetStart() ~= s+r or it:GetDuration() ~= n then errs[#errs+1] = "position " .. row .. " got " .. (it:GetStart()-s) .. "+" .. it:GetDuration() end
  local fi, fo = tonumber(f[5]) or 0, tonumber(f[6]) or 0
  if fi > 0 or fo > 0 then it:SetFades({FadeIn=fi, FadeOut=fo}) end
  if o.cm then it:SetProperty("CompositeMode", tonumber(o.cm)) end
  if o.o then it:SetProperty("Opacity", tonumber(o.o)) end
  oc = oc + 1
end
return {placed=oc, errs=errs}
"""


def state():
    return json.load(open(os.path.join(L.DD, "project.json")))


def save_state(**kw):
    p = os.path.join(L.DD, "project.json"); j = json.load(open(p)); j.update(kw); json.dump(j, open(p, "w"), ensure_ascii=False, indent=1)


def survey(want):
    """What is open in Resolve, and whether it already holds this folder's footage."""
    probe = llist(list(L.FILES[c] for c in list(L.PROJECT["clips"])[:6]))
    code = f"""local out = {{projects = projectManager:GetProjectListInCurrentFolder(), open = project and project:GetName() or nil}}
if project then
  out.fps = project:GetSetting("timelineFrameRate"); out.w = project:GetSetting("timelineResolutionWidth"); out.h = project:GetSetting("timelineResolutionHeight")
  out.timelines = {{}}; for i = 1, project:GetTimelineCount() do out.timelines[#out.timelines+1] = project:GetTimelineByIndex(i):GetName() end
  local want = {{}}; for _, p in ipairs({probe}) do want[p] = true end; local hit = 0
  local function walk(f) for _, c in ipairs(f:GetClipList()) do if want[c:GetClipProperty("File Path")] then hit = hit + 1 end end for _, sf in ipairs(f:GetSubFolderList()) do walk(sf) end end
  walk(mediaPool:GetRootFolder()); out.hit = hit
end
return out"""
    return run_lua(code, 60)


def choose_project(want=None):
    """Use the named Resolve project; else the one built before; else the open project if it already holds this
    footage; else a project named after the video (opened or created). The open project is saved before leaving it."""
    sv = survey(want); st = state(); target = want or st.get("resolve_project")
    if not target:
        target = sv.get("open") if (sv.get("open") and (sv.get("hit") or 0) > 0) else L.TITLE
    fps_name = FPS_NAMES.get(L.FPS_STR, "%g" % L.FPS)
    if sv.get("open") != target:
        exists = target in (sv.get("projects") or [])
        code = f"""if project then projectManager:SaveProject() end
local p = {'projectManager:LoadProject(' + lq(target) + ')' if exists else 'projectManager:CreateProject(' + lq(target) + ')'}
if not p then return {{error="could not {'open' if exists else 'create'} project"}} end
return {{name=p:GetName(), timelines=p:GetTimelineCount(), fps=p:GetSetting("timelineFrameRate")}}"""
        r = run_lua(code, 120)
        if not r or r.get("error"):
            raise SystemExit(f"Resolve: {r and r.get('error')} '{target}'")
        sv = survey(want)
    try:
        cur = float(str(sv.get("fps")).split()[0])
    except (TypeError, ValueError):
        cur = 0.0
    if abs(cur - L.FPS) > 0.02 or int(sv.get("w") or 0) != L.W or int(sv.get("h") or 0) != L.H:
        if sv.get("timelines"):
            if abs(cur - L.FPS) > 0.02:
                raise SystemExit(f"Resolve project '{target}' runs at {sv.get('fps')} fps and already has timelines, so its frame rate cannot change; "
                                 f"this edit is {fps_name} fps. Build into another project (--project NAME) or re-init the vlogkit project with --fps.")
        else:
            r = run_lua(f"""local o = {{}}
o.fps = project:SetSetting("timelineFrameRate", {lq(fps_name)}); o.pb = project:SetSetting("timelinePlaybackFrameRate", {lq(fps_name)})
o.w = project:SetSetting("timelineResolutionWidth", {lq(L.W)}); o.h = project:SetSetting("timelineResolutionHeight", {lq(L.H)})
return o""", 60)
            if not (r and r.get("fps")):
                raise SystemExit(f"Resolve refused frame rate {fps_name} for project '{target}': {r}")
    name = L.TITLE; k = 1
    while name in (sv.get("timelines") or []):
        k += 1; name = f"{L.TITLE} v{k}"
    return target, name


def plan(pname, tlname):
    L.check_built()
    E = json.load(open(L.DD + "/edl.json")); stems = json.load(open(L.DD + "/stems.json"))
    photos = photo_assets(E); base, lay, ovs, code = make_rows(E, photos)
    gbin, abin = f"{tlname} - Graphics", f"{tlname} - Audio"; pre = prelude(pname, tlname)
    # media
    used = sorted({e["cid"] for e in E["v"] if e["k"] in "vf"})
    foot = [L.FILES[c] for c in used]
    gnames = sorted({e["cid"] for e in E["v"] if e["k"] == "c"} | {o["png"] for o in E["ov"] if o.get("ext", "png") == "png"})
    gfiles = [os.path.join(L.GFX_OUT, n + ".png") for n in gnames] + [os.path.join(L.GFX_OUT, n + ".jpg") for n in sorted(set(photos.values()))]
    gfiles += [os.path.join(L.GFX_OUT, e["cid"] + ".mp4") for e in E["v"] if e["k"] == "m"] + [os.path.join(L.GFX_OUT, o["png"] + ".mov") for o in E["ov"] if o.get("ext") == "mov"]
    gfiles = sorted(set(gfiles)); afiles = [stems[k] for k in ("music", "voice", "sfx", "narr") if k in stems]
    missing = [p for p in foot + gfiles + afiles if not os.path.exists(p)]
    if missing:
        raise SystemExit("files missing on disk (render graphics / build audio first): " + ", ".join(missing[:8]))
    out = []
    imp = pre + f"""local GBIN, ABIN = {lq(gbin)}, {lq(abin)}
local GB = bin(GBIN) or mediaPool:AddSubFolder(root, GBIN); local AB = bin(ABIN) or mediaPool:AddSubFolder(root, ABIN)
if not GB or not AB then return {{error="could not create bins"}} end
local res = {{}}
local function imp(folder, list) local names = {{}}; for _, c in ipairs(folder:GetClipList()) do names[c:GetName()] = true end
  local todo = {{}}; for _, p in ipairs(list) do if not names[string.match(p, "([^/]+)$")] then todo[#todo+1] = p end end
  if #todo == 0 then return 0 end; mediaPool:SetCurrentFolder(folder); local r = mediaPool:ImportMedia(todo); return r and #r or 0 end
"""
    groups = [gfiles[i:i + 120] for i in range(0, len(gfiles), 120)] or [[]]
    for gi, g in enumerate(groups):
        c = imp
        if gi == 0:
            c += f"""local have = {{}}; walk(root, function(c) local p = c:GetClipProperty("File Path"); if p and p ~= "" then have[p] = true end end)
local miss = {{}}; for _, p in ipairs({llist(foot)}) do if not have[p] then miss[#miss+1] = p end end
if #miss > 0 then local fb = bin("Footage") or mediaPool:AddSubFolder(root, "Footage"); mediaPool:SetCurrentFolder(fb); local r = mediaPool:ImportMedia(miss); res.footage_imported = r and #r or 0; res.footage_wanted = #miss end
res.audio_imported = imp(AB, {llist(afiles)}); res.audio_in_bin = #AB:GetClipList()
"""
        c += f"res.graphics_imported = imp(GB, {llist(g)}); res.graphics_in_bin = #GB:GetClipList()\nmediaPool:SetCurrentFolder(root)\nreturn res"
        out.append((f"import_{gi + 1}", c, 300))
    tracks = sorted({e["trk"] for e in E["v"]} | {o["trk"] for o in E["ov"]}); nv = max(tracks + [8]); na = 4 if "narr" in stems else 3
    anames = ["Music", "Original audio", "Sound effects"] + (["Narrator"] if na == 4 else [])
    out.append(("timeline", pre + f"""if gettl() then return {{error="a timeline named " .. TLNAME .. " already exists"}} end
mediaPool:SetCurrentFolder(root)
local tl = mediaPool:CreateEmptyTimeline(TLNAME); if not tl then return {{error="could not create the timeline"}} end
project:SetCurrentTimeline(tl)
for i = 2, {nv} do tl:AddTrack("video") end
for i = 2, {na} do tl:AddTrack("audio", "stereo") end
for i, n in ipairs({llist(VNAMES.get(i, "Extra " + chr(56 + i)) for i in range(1, nv + 1))}) do tl:SetTrackName("video", i, n) end
for i, n in ipairs({llist(anames)}) do tl:SetTrackName("audio", i, n) end
project:RefreshLUTList()
return {{start=tl:GetStartFrame(), video_tracks=tl:GetTrackCount("video"), audio_tracks=tl:GetTrackCount("audio")}}""", 120))
    from . import looks as LOOKS
    lk = "{" + ", ".join(f'{c}={lq(LOOKS.LUT_FOLDER + "/" + LOOKS.file_name(l))}' for l, c in code.items()) + "}"
    for l in code:
        LOOKS.cube_path(l)       # fails with a clear message when a look used in the edit was never made
    counts = {}

    def row_chunks(label, rows, lua):
        for i, ch in enumerate(chunks(rows)):
            ids = {r.split(",")[1][1:] for r in ch if r.split(",")[1][0] in "vf"} if lua is ROW_LUA else set()
            files = "{" + ", ".join(f"[{lq(L.FILES[c])}]={lq(c)}" for c in sorted(ids)) + "}"
            trk = sorted({int(r.split(",")[0 if lua is ROW_LUA else 3]) for r in ch})
            exp = "{" + ", ".join(f"[{t}]={counts.get(t, 0)}" for t in trk) + "}"
            for r in ch:
                t = int(r.split(",")[0 if lua is ROW_LUA else 3]); counts[t] = counts.get(t, 0) + 1
            out.append((f"{label}_{i + 1}", pre + f"local GBIN = {lq(gbin)}\nlocal FILES = {files}\nlocal LK = {lk}\nlocal EXP = {exp}\nlocal DATA = {lq(';'.join(ch))}\n" + lua, 600))
    row_chunks("picture", base, ROW_LUA); row_chunks("layers", lay, ROW_LUA); row_chunks("overlays", ovs, OV_LUA)
    stem_names = [os.path.basename(p) for p in afiles]
    out.append(("audio", pre + f"""local tl = gettl(); if not tl then return {{error="timeline missing"}} end
project:SetCurrentTimeline(tl)
local s = tl:GetStartFrame(); local ab = bin({lq(abin)}); local res = {{}}
for i, name in ipairs({llist(stem_names)}) do
  if #tl:GetItemListInTrack("audio", i) == 0 then
    local clip; for _, c in ipairs(ab:GetClipList()) do if c:GetName() == name then clip = c end end
    if not clip then return {{error="stem not in the audio bin: " .. name}} end
    local r = mediaPool:AppendToTimeline({{{{mediaPoolItem=clip, mediaType=2, trackIndex=i, recordFrame=s}}}}); local it = r and r[1]
    if not it then return {{error="could not place stem " .. name}} end
    res[#res+1] = {{name, it:GetStart() - s, it:GetDuration()}}
  end
end
local tracks = {{}}; for t = 1, tl:GetTrackCount("video") do tracks[t] = count(tl, t) end
projectManager:SaveProject()
return {{stems=res, video_items=tracks, endFrame=tl:GetEndFrame() - s, expected={E["total"]}}}""", 300))
    os.makedirs(LUA_DIR, exist_ok=True)
    for f in glob.glob(os.path.join(LUA_DIR, "*.lua")):
        os.remove(f)
    files = []
    for i, (label, code_, to) in enumerate(out):
        p = os.path.join(LUA_DIR, f"{i + 1:02d}_{label}.lua"); open(p, "w").write(code_); files.append((p, to, len(code_)))
    info = {"project": pname, "timeline": tlname, "tag": E.get("tag", "a"), "total": E["total"], "picture": len(base), "layers": len(lay), "overlays": len(ovs),
            "graphics": len(gfiles), "stems": len(afiles), "chunks": [f[0] for f in files]}
    json.dump(info, open(os.path.join(LUA_DIR, "plan.json"), "w"), ensure_ascii=False, indent=1)
    return info, files


def planned_name(built):
    """Timeline name for a build planned without the bridge (the timelines in Resolve cannot be listed from here):
    the title, or the version after the timeline built last, so a rebuild does not ask for a name that is taken."""
    if built == L.TITLE:
        return f"{L.TITLE} v2"
    m = re.fullmatch(re.escape(L.TITLE) + r" v(\d+)", built or "")
    return f"{L.TITLE} v{int(m.group(1)) + 1}" if m else L.TITLE


def mark_built():
    info = json.load(open(os.path.join(LUA_DIR, "plan.json"))); st = state().get("state", {"tag": "a", "imported": []})
    if info["tag"] not in st["imported"]:
        st["imported"].append(info["tag"])
    st["tag"] = next_tag(max(st["imported"], key=lambda t: (len(t), t)))
    save_state(state=st, resolve_project=info["project"], timeline=info["timeline"])
    return st["tag"]


def build(want=None):
    pname, tlname = choose_project(want); info, files = plan(pname, tlname)
    print(f"building timeline '{tlname}' in Resolve project '{pname}': {info['picture']} pictures, {info['layers']} layers, {info['overlays']} overlays, "
          f"{info['graphics']} graphics, {info['stems']} stems, {len(files)} steps", flush=True)
    problems = []
    for p, to, _n in files:
        r = run_lua(open(p).read(), to); label = os.path.basename(p)[:-4]
        if not isinstance(r, dict) or r.get("error"):
            raise SystemExit(f"BUILD STOPPED at step {label}: {r.get('error') if isinstance(r, dict) else r}. Nothing was deleted; the partial timeline "
                             f"'{tlname}' is in Resolve. Fix the cause and build again (a new timeline name will be used).")
        errs = r.get("errs") or []
        problems += [f"{label}: {e}" for e in (errs if isinstance(errs, list) else list(errs.values()))]
        print(f"  {label}: " + ", ".join(f"{k}={v}" for k, v in r.items() if k != "errs" and not isinstance(v, (dict, list))), flush=True)
        if label.endswith("_audio"):
            ok = r.get("endFrame") == info["total"]
            print(f"  timeline length {r.get('endFrame')} frames, edit list {info['total']} -> {'MATCH' if ok else 'MISMATCH'}; items per video track {r.get('video_items')}")
            if not ok:
                problems.append("timeline length differs from the edit list")
    tag = mark_built()
    print(f"BUILD DONE with {len(problems)} problems" + ("" if not problems else ":\n  " + "\n  ".join(problems[:30])))
    print(f"next build tag: {tag} (the next compile writes its graphics and stems under new names)")
    return problems


def frames(out, flist):
    st = state(); tl = st.get("timeline")
    if not tl:
        raise SystemExit("no timeline has been built yet")
    # a picture of this name left by an earlier call must not pass as this one's when Resolve writes nothing
    # (wrong project open, timeline gone): it would be reviewed as the current state of the timeline
    before = os.stat(out).st_mtime_ns if os.path.exists(out) else None
    r = run_lua(prelude(st["resolve_project"], tl) + f"""local tl = gettl(); if not tl then return {{error="timeline missing"}} end
project:SetCurrentTimeline(tl)
local r = tl:ExportThumbnails({{{", ".join(str(int(f)) for f in flist)}}}, {{outputType="file", filePath={lq(out)}, maxDimension=1920, quality=82}})
return {{result=r}}""", 300)
    if isinstance(r, dict) and r.get("error"):
        raise SystemExit(f"no picture written: {r['error']}")
    if not os.path.exists(out) or os.stat(out).st_mtime_ns == before:
        raise SystemExit(f"no picture written: {r}")
    print(out)


def render(name=None):
    st = state(); tl = st.get("timeline")
    if not tl:
        raise SystemExit("no timeline has been built yet")
    os.makedirs(L.EXPORT, exist_ok=True); base = name or tl; k = 1; safe = "".join(c if c not in '\\/:*?"<>|' else " " for c in base); cand = safe
    while os.path.exists(os.path.join(L.EXPORT, cand + ".mp4")):
        k += 1; cand = f"{safe} ({k})"
    r = run_lua(prelude(st["resolve_project"], tl) + f"""local tl = gettl(); if not tl then return {{error="timeline missing"}} end
if project:IsRenderingInProgress() then return {{error="Resolve is already rendering"}} end
project:SetCurrentTimeline(tl)
local fmt = project:SetCurrentRenderFormatAndCodec("mp4", "H264")
local ok = project:SetRenderSettings({{SelectAllFrames=true, TargetDir={lq(L.EXPORT)}, CustomName={lq(cand)}, VideoQuality=12000, AudioCodec="aac", AudioBitDepth=16, AudioSampleRate=48000, ExportVideo=true, ExportAudio=true}})
local id = project:AddRenderJob(); if not id or id == "" then return {{error="could not add the render job", fmt=fmt, settings=ok}} end
local started = project:StartRendering(id)
return {{job=id, started=started, fmt=fmt, settings=ok}}""", 120)
    if not isinstance(r, dict) or r.get("error"):
        raise SystemExit(f"render not started: {r}")
    path = os.path.join(L.EXPORT, cand + ".mp4"); save_state(render={"job": r["job"], "path": path})
    print(f"rendering to {path} (job {r['job']}); poll with status")
    return path


def status():
    st = state(); rd = st.get("render")
    if not rd:
        raise SystemExit("no render has been started")
    r = run_lua(f"""if not project then return {{error="no project"}} end
local s = project:GetRenderJobStatus({lq(rd['job'])}); return {{status=s and s.JobStatus, percent=s and s.CompletionPercentage, rendering=project:IsRenderingInProgress(), error=s and s.Error}}""", 60)
    size = os.path.getsize(rd["path"]) if os.path.exists(rd["path"]) else 0
    print(f"render {r.get('status')} {r.get('percent')}% rendering={r.get('rendering')} file={rd['path']} ({size / 1e6:.0f} MB)" + (f" error={r.get('error')}" if r.get("error") else ""))
    return r


def main():
    a = sys.argv[1:]; want = None
    if "--project" in a:
        i = a.index("--project"); want = a[i + 1]; del a[i:i + 2]
    cmd = a[0] if a else "plan"
    if cmd == "plan":
        st = state(); pname = want or st.get("resolve_project") or L.TITLE
        info, files = plan(pname, a[1] if len(a) > 1 else planned_name(st.get("timeline")))
        print(f"planned for Resolve project '{info['project']}', timeline '{info['timeline']}'. Run each file's contents with the davinci run_lua tool, in this order, "
              f"stopping at the first result that has an 'error' field; then run: resolve built")
        for p, to, n in files:
            print(f"  {p}  ({n} chars, timeout {to}s)")
    elif cmd == "build": sys.exit(1 if build(want) else 0)
    elif cmd == "built": print("marked as built; next build tag:", mark_built())
    elif cmd == "frames": frames(a[1], [int(x) for x in a[2].split(",")])
    elif cmd == "render": render(a[1] if len(a) > 1 else None)
    elif cmd == "status": status()
    else: raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
