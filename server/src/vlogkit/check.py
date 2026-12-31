"""Report what vlogkit needs on this machine and what is missing. Needs no footage folder.

usage: python -m vlogkit.check          (also: vlogkit check, and the MCP tool setup_check)
Prints one line per item: "ok", "MISSING" (a route will not work) or "note" (optional, or good to know).
Changes nothing.
"""
import os, sys, glob, shutil, platform, subprocess

CHROMES = [os.environ.get("VLOGKIT_CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Chromium.app/Contents/MacOS/Chromium", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
           "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
LUT_DIRS = ["/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT",
            os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT")]
CAPCUT_APPS = ["/Applications/CapCut.app", os.path.expanduser("~/Applications/CapCut.app")]
RESOLVE_APPS = ["/Applications/DaVinci Resolve/DaVinci Resolve.app", "/Applications/DaVinci Resolve.app"]


def _out(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _plist_version(app):
    p = os.path.join(app, "Contents", "Info.plist")
    return _out(["/usr/libexec/PlistBuddy", "-c", "Print :CFBundleShortVersionString", p]).strip() if os.path.exists(p) else ""


def bridge_dir():
    """Where the DaVinci Resolve bridge package is, or '' (the same places vlogkit.resolve looks in)."""
    cands = [os.environ.get("VLOGKIT_DAVINCI_MCP", ""), os.path.expanduser("~/.local/share/davinci-resolve-mcp")]
    cands += glob.glob(os.path.expanduser("~/.claude/plugins/cache/*/davinci-resolve*/*"))
    cands += glob.glob(os.path.expanduser("~/.claude/plugins/marketplaces/*/davinci-resolve*")) + glob.glob(os.path.expanduser("~/.claude/plugins/marketplaces/*"))
    return next((c for c in cands if c and os.path.exists(os.path.join(c, "davinci_mcp", "transport.py"))), "")


def report():
    rows = []
    add = lambda state, what, detail="": rows.append((state, what, detail))
    mac = platform.system() == "Darwin"
    add("ok" if mac else "MISSING", "macOS", f"{platform.mac_ver()[0] or platform.system()} on {platform.machine()}" + ("" if mac else ": vlogkit is written for macOS"))
    add("ok", "Python", platform.python_version())
    add("ok" if shutil.which("uv") else "note", "uv", shutil.which("uv") or "not on this PATH (the server is started with it)")

    ff = shutil.which("ffmpeg"); fp = shutil.which("ffprobe")
    if not ff or not fp:
        add("MISSING", "ffmpeg and ffprobe", "not on the PATH: install them (brew install ffmpeg) and restart Claude Code")
    else:
        add("ok", "ffmpeg", (_out([ff, "-version"]).splitlines() or ["?"])[0][:60])
        enc, flt = _out([ff, "-hide_banner", "-encoders"]), _out([ff, "-hide_banner", "-filters"])
        need = [("libx264", enc), ("prores_ks", enc), ("lut3d", flt), ("ebur128", flt), ("loudnorm", flt)]
        lacking = [n for n, text in need if f" {n} " not in text]
        add("MISSING" if lacking else "ok", "ffmpeg parts", ("lacking " + ", ".join(lacking) + ": use a full build of ffmpeg") if lacking else "encoders and filters present")

    arm = mac and platform.machine() == "arm64"
    add("ok" if arm else "note", "speech transcription", "Apple Silicon: available (first use downloads about 2.5 GB)" if arm else "needs Apple Silicon: edits are made from the pictures alone")

    ch = next((c for c in CHROMES if c and os.path.exists(c)), "")
    add("ok" if ch else "note", "Chrome for the pop, storybook and documentary themes", ch or "not found: use signage or vhs, or set VLOGKIT_CHROME")

    hv = bool(ff) and " hevc_videotoolbox " in _out([ff, "-hide_banner", "-encoders"])
    got = os.path.exists(os.path.join(os.environ.get("VLOGKIT_MODELS") or os.path.join(os.environ.get("VLOGKIT_HOME") or os.path.expanduser("~/.vlogkit"), "models"),
                                      "face_recognition_sface_2021dec.onnx"))
    add("ok" if ff and shutil.which("uv") else "note", "beauty pass (skin smoothing)",
        ("needs ffmpeg and uv" if not (ff and shutil.which("uv")) else ("face models present" if got else "first use fetches OpenCV and two face models (about 80 MB)"))
        + ("" if hv or not ff else "; this ffmpeg has no hevc_videotoolbox encoder, so copies are written more slowly"))

    # DaVinci Resolve route
    rapp = next((a for a in RESOLVE_APPS if os.path.isdir(a)), ""); b = bridge_dir()
    add("ok" if rapp else "note", "DaVinci Resolve", (f"installed, version {_plist_version(rapp) or 'unknown'}") if rapp else "not found in /Applications")
    add("ok" if b else "note", "Resolve bridge (davinci-resolve-mcp)", b or "not found: install it as a Claude Code plugin, or set VLOGKIT_DAVINCI_MCP to its folder (see the README)")
    lut = os.environ.get("VLOGKIT_LUT_DIR") or next((d for d in LUT_DIRS if os.path.isdir(d) and os.access(d, os.W_OK)), "")
    add("ok" if lut else "note", "Resolve look folder", lut or "no writable LUT folder found: colour looks cannot be applied in Resolve")

    # CapCut route
    capp = next((a for a in CAPCUT_APPS if os.path.isdir(a)), "")
    drafts = os.environ.get("VLOGKIT_CAPCUT_DRAFTS") or os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
    add("ok" if capp else "note", "CapCut", (f"installed, version {_plist_version(capp) or 'unknown'} (tested with 9.5)") if capp else "not found in /Applications")
    add("ok" if os.path.isdir(drafts) else "note", "CapCut project folder", drafts if os.path.isdir(drafts) else "missing: open CapCut once, or set VLOGKIT_CAPCUT_DRAFTS")

    home = os.environ.get("VLOGKIT_HOME") or os.path.expanduser("~/.vlogkit")
    add("ok", "vlogkit home", home + ("" if os.path.isdir(home) else " (created on first use)"))
    free = shutil.disk_usage(os.path.expanduser("~")).free / 1e9
    add("ok" if free > 5 else "note", "free disk space", f"{free:.1f} GB" + ("" if free > 5 else ": a render takes about 90 MB per minute of video, plus working files"))

    routes = []
    if rapp and b and ff: routes.append("DaVinci Resolve")
    if capp and os.path.isdir(drafts) and ff: routes.append("CapCut")
    return rows, routes


def main():
    rows, routes = report()
    w = max(len(what) for _, what, _ in rows)
    for state, what, detail in rows:
        print(f"{state:<8}{what:<{w + 2}}{detail}")
    print("\nready to build in: " + (", ".join(routes) if routes else "nothing yet (see MISSING and note lines above)"))
    return 0 if not any(s == "MISSING" for s, _, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
