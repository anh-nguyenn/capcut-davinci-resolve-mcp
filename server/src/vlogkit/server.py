"""The vlogkit MCP server: every step of the edit as a tool.

Each tool takes the footage folder and runs one pipeline module in a separate process with that folder as
its project, so a crash in one step cannot take the server down. Long steps (preparing footage,
transcription) run as background jobs with a log; poll them with job_status.
Pictures are returned as file paths: open them with your image-reading tool.
"""
import os, sys, json, glob, time, shutil, functools, subprocess, datetime
try:                                                    # mcp 2.x renamed FastMCP to MCPServer; the parts used here are the same
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

HOME = os.environ.get("VLOGKIT_HOME") or os.path.expanduser("~/.vlogkit")
MAXOUT = 14000
OPENCV = "opencv-python-headless>=4.9,<5"              # what the beauty pass needs on top of the server's own packages

mcp = FastMCP("vlogkit", instructions=(
    "Tools for editing a vlog from a folder of clips into a finished video with DaVinci Resolve or CapCut: review footage "
    "(contact sheets, transcripts), register music (beat analysis), compile an edit script, render graphics, mix "
    "audio stems, optionally smooth the main person's skin (the beauty pass), build the timeline in Resolve (then render) or write a CapCut project, and verify the finished file. Start with project_init on the footage folder. "
    "Tools return text; pictures are returned as file paths to open with an image-reading tool. Work through the "
    "vlog-editor skill, which explains the order of steps and the edit-script language."))


def tool(fn):
    """Register fn as an MCP tool. What a tool has to tell the caller about a wrong argument (no such folder, no project
    yet, a script outside the footage folder) is raised as ValueError; it is returned as text here, because an
    exception reaches the client as a bare "Error executing tool" without its message."""
    @functools.wraps(fn)
    def run(*a, **kw):
        try:
            return fn(*a, **kw)
        except ValueError as e:
            return f"ERROR: {e}"
    return mcp.tool()(run)


def _folder(folder):
    f = os.path.abspath(os.path.expanduser(folder))
    if not os.path.isdir(f):
        raise ValueError(f"not a folder: {f}")
    return f


def _ws(folder):
    d = os.path.join(_folder(folder), ".vlogkit")
    if not os.path.exists(os.path.join(d, "project.json")):
        raise ValueError("this folder has no vlogkit project yet: call project_init first")
    return d


def _env(folder):
    e = dict(os.environ); e["VLOGKIT_PROJECT"] = _folder(folder); e["PYTHONUNBUFFERED"] = "1"; return e


def _inside(folder, path, what):
    """The absolute path of a Python file the tools are asked to run, which must be inside the footage folder: the
    tools run it with the user's rights, so they do not take one from anywhere else on the disk."""
    f = os.path.realpath(_folder(folder)); p = os.path.realpath(path if os.path.isabs(path) else os.path.join(f, os.path.expanduser(path)))
    if os.path.commonpath([f, p]) != f:
        raise ValueError(f"{what} must be a file inside the footage folder ({f}); copy it there first")
    return p


def _leaf(name, what):
    """A name the tools make a file or folder path from, inside the workspace or CapCut's project folder: it must
    be a plain name, so that it cannot point anywhere else on the disk."""
    if not name or name in (".", "..") or "/" in name or os.sep in name or "\x00" in name:
        raise ValueError(f"{what} must be a plain name without folders, not {name!r}")
    return name


def _clip(text):
    text = text.strip()
    return text if len(text) <= MAXOUT else text[:MAXOUT // 2] + "\n...[output shortened]...\n" + text[-MAXOUT // 2:]


def _run(folder, module, args=(), timeout=900):
    """run `python -m vlogkit.<module> args` for the project; returns its output"""
    _ws(folder)
    try:
        r = subprocess.run([sys.executable, "-m", "vlogkit." + module] + [str(a) for a in args], capture_output=True, text=True,
                           env=_env(folder), cwd=_folder(folder), timeout=timeout)
    except subprocess.TimeoutExpired:
        return f"TIMEOUT after {timeout}s in {module}"
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr.strip() else "")
    return _clip(("" if r.returncode == 0 else f"FAILED (exit {r.returncode})\n") + out) or "(no output)"


def _theme(folder, theme):
    """A bundled theme's name as it is; a custom theme file only from inside the footage folder."""
    return theme if "/" not in theme and not theme.endswith(".py") else _inside(folder, theme, "a custom theme")


def _job_paths(folder, name):
    _leaf(name, "the job name"); d = os.path.join(_ws(folder), "logs"); os.makedirs(d, exist_ok=True)
    return os.path.join(d, name + ".log"), os.path.join(d, name + ".pid")


def _alive(pid):
    """Is this pid one of our jobs, still running? A pid file outlives its job, and the number may by then belong to
    another program (or to a job that has ended but was not collected)."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return "vlogkit" in subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout
    except OSError:
        return False


def _job_state(folder, name):
    log, pidf = _job_paths(folder, name)
    if not os.path.exists(pidf):
        return "never started", ""
    pid = int(open(pidf).read().strip() or 0); tail = ""
    if os.path.exists(log):
        with open(log, "rb") as f:
            f.seek(max(0, os.path.getsize(log) - 3000)); tail = f.read().decode("utf-8", "replace")
    try:
        done = pid <= 0 or os.waitpid(pid, os.WNOHANG)[0] != 0
    except ChildProcessError:
        done = False
    return ("finished" if done or not _alive(pid) else "running"), tail


def _job_start(folder, name, argv, wait=45, extra_env=None):
    log, pidf = _job_paths(folder, name)
    if _job_state(folder, name)[0] == "running":
        return f"job '{name}' is already running; poll job_status"
    env = _env(folder); env.update(extra_env or {})
    with open(log, "w") as lf:
        p = subprocess.Popen(argv, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=_folder(folder), start_new_session=True)
    open(pidf, "w").write(str(p.pid)); t0 = time.time()
    while time.time() - t0 < wait:
        if p.poll() is not None:
            return f"job '{name}' finished (exit {p.returncode}):\n" + _clip(open(log).read())
        time.sleep(0.5)
    return f"job '{name}' is running in the background (log: {log}). Poll job_status(folder, '{name}') until it says finished."


# ------------------------------------------------------------------ project and footage
@tool
def setup_check() -> str:
    """Report what vlogkit needs on this computer and what is missing: ffmpeg and its parts, Apple Silicon for speech
    transcription, Chrome for the HTML themes, DaVinci Resolve and its bridge, CapCut, free disk space; and which
    editors are ready to build in. Needs no footage folder and changes nothing. Call it when a tool fails for a reason
    that looks like setup, or when the user asks whether everything is installed."""
    r = subprocess.run([sys.executable, "-m", "vlogkit.check"], capture_output=True, text=True, timeout=120)
    return _clip((r.stdout or "") + (("\n" + r.stderr) if r.stderr.strip() else "")) or "(no output)"


@tool
def project_init(folder: str, title: str = "", fps: str = "", size: str = "", language: str = "", sources: list[str] = []) -> str:
    """Create or refresh the project of a footage folder: lists the clips in file-name order, gives each a short id
    (001, 002, ...) and records size, frame rate and length. Call this first, and again whenever clips are added.
    title = the video's working title (default: folder name). fps like "30000/1001" or "25" (default: what most clips use).
    size like "1920x1080". language = speech language code for transcription ("vi", "en", ...; default "auto").
    sources = ["alias=/other/footage/folder"] to also use clips of another vlogkit project as "alias:001"."""
    args = [_folder(folder)]
    for k, v in (("--title", title), ("--fps", fps), ("--size", size), ("--language", language)):
        if v:
            args += [f"{k}={v}"]                # one word: a single word that begins with "-" ("-vlog-") would be read as another option
    for s in sources:
        args += [f"--source={s}"]
    r = subprocess.run([sys.executable, "-m", "vlogkit.project"] + args, capture_output=True, text=True)
    return _clip(r.stdout + r.stderr)


@tool
def footage_prepare(folder: str) -> str:
    """Extract speech audio and overview thumbnails for every clip and build contact sheets (10 x 11 labelled frames per
    sheet, each labelled 'clip-id seconds'). Background job 'prep': poll job_status until finished; its log ends with the
    sheet paths. Look at every sheet before planning the edit."""
    return _job_start(folder, "prep", [sys.executable, "-m", "vlogkit.prep"])


@tool
def transcribe(folder: str, language: str = "", clips: list[str] = [], out: str = "asr") -> str:
    """Transcribe speech with word timings (mlx-whisper on Apple Silicon; the first run downloads about 2.5 GB: the model, 1.6 GB, and its Python packages).
    Start footage_prepare first; while that job is still running, each clip is transcribed once it has been prepared.
    Background job 'asr': poll job_status. language overrides the project's setting; give clips
    and out="asr_en" to re-transcribe a few clips in another language without replacing the main transcript.
    Only one transcription runs at a time on this computer, whatever the folder (several at once exhaust memory)."""
    ws = _ws(folder); proj = json.load(open(os.path.join(ws, "project.json"))); lang = language or proj.get("language") or "auto"; _leaf(out, "out")
    uv = os.environ.get("UV") or shutil.which("uv") or os.path.expanduser("~/.local/bin/uv")
    if not uv or not os.path.exists(uv):
        return "uv was not found, so the transcription environment cannot be started. Install uv or transcribe another way and put whisper-format JSON in .vlogkit/asr/<id>.json."
    env = _env(folder); model = os.environ.get("VLOGKIT_WHISPER_MODEL", "mlx-community/whisper-large-v3-turbo")
    cached = os.path.expanduser("~/.cache/huggingface/hub/models--" + model.replace("/", "--"))
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "asr.py")
    argv = [uv, "run", "--no-project", "--python", f"{sys.version_info.major}.{sys.version_info.minor}", "--with", "mlx-whisper", "python", script, ws, lang, "--out", out] + list(clips)
    log, pidf = _job_paths(folder, "asr")
    if _job_state(folder, "asr")[0] == "running":
        return "a transcription is already running for this folder; poll job_status(folder, 'asr')"
    try:                                                    # one started for another folder, by this session or another
        busy = subprocess.run(["pgrep", "-f", r"python[0-9.]* .*vlogkit/asr\.py"], capture_output=True, text=True).stdout.split()
    except OSError:
        busy = []
    if busy:
        return ("a transcription is already running on this computer for another folder, and two at once exhaust memory. "
                "Call transcribe again when that one has finished.")
    # offline only when the model is completely there: a download that was cut off must be allowed to resume
    if glob.glob(os.path.join(cached, "snapshots", "*", "weights.*")) and not glob.glob(os.path.join(cached, "blobs", "*.incomplete")):
        env["HF_HUB_OFFLINE"] = "1"
    with open(log, "w") as lf:
        p = subprocess.Popen(argv, stdout=lf, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    open(pidf, "w").write(str(p.pid))
    return f"transcription started in the background (language: {lang}). Poll job_status(folder, 'asr'); it ends with 'ASR DONE'."


@tool
def job_status(folder: str, name: str = "") -> str:
    """State and latest log lines of a background job: 'prep', 'asr' or 'beauty' (empty name = those that were started)."""
    out = []
    for n in ([name] if name else ["prep", "asr"] + (["beauty"] if os.path.exists(_job_paths(folder, "beauty")[1]) else [])):
        st, tail = _job_state(folder, n); out.append(f"[{n}] {st}\n{tail[-1500:]}")
    return "\n".join(out)


@tool
def transcript(folder: str, clips: list[str] = [], max_chars: int = 700, dir: str = "asr") -> str:
    """Transcript per clip as 'start-end text | ...' (seconds). clips empty = all. Repeated and typical invented lines are
    filtered out. Automatic transcripts contain errors, more so for quiet or overlapping speech: treat them as a guide."""
    return _run(folder, "transcript", ["dump", max_chars] + (list(clips) or ["all"]) + ["--dir", _leaf(dir, "dir")])


@tool
def transcript_words(folder: str, spans: list[str]) -> str:
    """Word-level timings for cutting sound bites. spans like "012:30:45" (clip 012, seconds 30 to 45). '‖' marks a pause,
    a clean place to cut; [n.n] marks the second."""
    return _run(folder, "transcript", ["words"] + list(spans))


@tool
def frames(folder: str, spans: list[str], out_name: str = "strip", width: int = 256) -> str:
    """A picture with one row of labelled frames per span, to find exact moments. spans like "012:30:45:1.5" (clip 012 from
    30 s to 45 s, a frame every 1.5 s). Returns the picture's path."""
    ws = _ws(folder); os.makedirs(os.path.join(ws, "sheets"), exist_ok=True); out = os.path.join(ws, "sheets", _leaf(out_name, "out_name") + ".jpg")
    env = _env(folder); env["STRIPW"] = str(width)
    try:
        r = subprocess.run([sys.executable, "-m", "vlogkit.sheets", "strip", out] + list(spans), capture_output=True, text=True, env=env, timeout=600)
    except subprocess.TimeoutExpired:
        return "TIMEOUT after 600s in sheets: ask for fewer spans, or a larger step between frames"
    return _clip(r.stdout + r.stderr)


@tool
def frames_dense(folder: str, step: float = 2.0, clips: list[str] = []) -> str:
    """Dense sheets: a labelled frame every `step` seconds of the given clips (all when empty), 120 frames per sheet. Use for
    short projects or for the clips that matter most; returns the sheet paths."""
    return _run(folder, "sheets", ["dense", step] + list(clips), timeout=1800)


# ------------------------------------------------------------------ music, sound, looks, themes
@tool
def music_add(folder: str, path: str, id: str = "", keep: bool = True, title: str = "", source: str = "", license: str = "", mood: str = "") -> str:
    """Register a music file for this project and analyse its tempo and beats. id = short name used in the edit script
    (letters and digits). keep=True also copies it into the user's music library with title, source URL, licence and mood
    words, so later videos can reuse it and credits can be written."""
    args = ["add", os.path.abspath(os.path.expanduser(path))] + ([id] if id else []) + (["--keep"] if keep else [])
    for k, v in (("--title", title), ("--source", source), ("--license", license), ("--mood", mood)):
        if v:
            args += [f"{k}={v}"]                # one word: a single word that begins with "-" ("-live-") would be read as another option
    return _run(folder, "music", args)


@tool
def music_list(folder: str) -> str:
    """Tracks registered for this project, plus audio files waiting in the folder's music/ subfolder."""
    return _run(folder, "music", ["list"])


@tool
def music_library(folder: str) -> str:
    """The user's music library (tracks kept from earlier videos) with tempo, mood, licence and how often each was used.
    Prefer tracks that were used least; a video should not reuse the music of the previous one."""
    return _run(folder, "music", ["library"])


@tool
def music_profile(folder: str, id: str) -> str:
    """Energy of a registered track over time and where it lifts, to choose the start point (m0) of each chapter and where
    to put titles."""
    return _run(folder, "music", ["profile", id])


@tool
def sfx_list() -> str:
    """The built-in synthesized sound effects and what each is for."""
    from . import sfx
    return sfx.catalog()


@tool
def looks_presets() -> str:
    """The built-in colour looks: what each is for, and its recipe (copy one and change it to make your own)."""
    from . import looks
    return "\n".join(f"{k:<13} {v['doc']}\n{'':<13} recipe: {json.dumps({a: b for a, b in v.items() if a != 'doc'})}" for k, v in looks.PRESETS.items())


@tool
def looks_make(folder: str, looks: dict) -> str:
    """Install colour looks for this project. looks = {"name used in the edit": "preset name" or a recipe dict}. Recipe keys
    (value that changes nothing; a usual range): wb [r,g,b] multipliers ([1,1,1]; 0.9-1.1), exposure (1.0; 0.8-1.25),
    contrast (0; -0.2 to 0.4), lift (0; -0.03 to 0.05), gain (1.0; 0.9-1.1), gamma (1.0; 0.85-1.15), pivot (0.45),
    sat (1.0; 0 to 1.4), vibrance (0; 0 to 0.4), shadow/mid/high [r,g,b] offsets ([0,0,0]; within +-0.05),
    hues [[centre degrees, width, sat x, brightness +, [r,g,b]]], special sepia|nightvision|xray|mono.
    looks_presets shows each preset's recipe to start from. Check them with looks_preview."""
    return _run(folder, "looks", ["make"] + [f"{k}={v if isinstance(v, str) else json.dumps(v)}" for k, v in looks.items()])


@tool
def looks_preview(folder: str, specs: list[str], out_name: str = "looks") -> str:
    """Picture comparing camera original (top) and graded (bottom). specs like "day:012:33.5" (look 'day' on clip 012 at
    33.5 s). Check skin tones first, then whites, then blacks. Returns the picture's path."""
    ws = _ws(folder); os.makedirs(os.path.join(ws, "sheets"), exist_ok=True)
    return _run(folder, "sheets", ["look", os.path.join(ws, "sheets", _leaf(out_name, "out_name") + ".jpg")] + list(specs))


@tool
def theme_kinds(folder: str, theme: str = "") -> str:
    """What a graphics theme can draw: its stills, animations and the fields of each. theme empty = all bundled themes
    (pop, signage, storybook, documentary, vhs); or the path of a custom theme file inside the footage folder."""
    return _run(folder, "gfx", ["kinds"] + ([_theme(folder, theme)] if theme else []))


@tool
def graphics_test(folder: str, frame: str, groups: list, theme: str = "pop", options: dict = {}, out_name: str = "gfx_test") -> str:
    """Preview graphics over a real frame before using them. frame like "012:33.5". groups = list of pictures, each a list of
    jobs: [[{"kind": "sub", "text": "hello"}, {"kind": "tag", "text": "9/10"}], [{"kind": "title", "en": "DAY ONE"}]].
    Returns the picture's path. Check that text is readable, inside the frame and not over faces."""
    ws = _ws(folder); os.makedirs(os.path.join(ws, "sheets"), exist_ok=True)
    return _run(folder, "gfx", ["test", os.path.join(ws, "sheets", _leaf(out_name, "out_name") + ".jpg"), frame, json.dumps(groups), _theme(folder, theme), json.dumps(options)])


# ------------------------------------------------------------------ the edit
@tool
def edit_compile(folder: str, script: str = "") -> str:
    """Run the edit script (default: <folder>/edit assets/edit.py; another script must also be inside the footage folder) and return its report: total length, chapters with the
    music each uses (OVERRUN = chapter longer than its track) and WARN lines. Nothing is rendered yet: the editor builds
    refuse a compiled edit until edit_build has rendered its graphics and sound."""
    f = _folder(folder); _ws(folder); script = _inside(folder, script, "the edit script") if script else os.path.join(f, "edit assets", "edit.py")
    if not os.path.exists(script):
        return f"no edit script at {script}"
    try:
        r = subprocess.run([sys.executable, script], capture_output=True, text=True, env=_env(folder), cwd=f, timeout=1800)
    except subprocess.TimeoutExpired:
        return "TIMEOUT after 1800s in the edit script"
    return _clip(("" if r.returncode == 0 else f"FAILED (exit {r.returncode})\n") + r.stdout + r.stderr)


@tool
def edit_build(folder: str, script: str = "", lufs: float = -14.0) -> str:
    """Compile the edit script, then render its graphics, mix the audio stems and draw the storyboard, stopping at the
    first step that fails. Returns all reports and the storyboard paths (the middle frame of every picture event, in
    order): look at them to check pacing, repeats and framing before building in Resolve."""
    out = ["== compile", edit_compile(folder, script)]
    # "ERROR": a wrong folder or script path, which edit_compile hands back as text. Going on from there would render
    # and mix the edit of an earlier compile and report it as this one's.
    if out[-1].startswith(("FAILED", "ERROR", "TIMEOUT", "no edit script")):
        return "\n".join(out)
    for label, module, args in (("graphics", "gfx", ["render"]), ("audio", "audio", [lufs]), ("storyboard", "sheets", ["story"])):
        out += ["== " + label, _run(folder, module, args, timeout=3600)]
        if out[-1].startswith(("FAILED", "TIMEOUT")):
            break
    return _clip("\n".join(out))


@tool
def storyboard(folder: str, first: int = -1, last: int = -1) -> str:
    """Storyboard sheets of the compiled edit (optionally only picture events first..last)."""
    return _run(folder, "sheets", ["story"] + ([first, last] if first >= 0 else []))


# ------------------------------------------------------------------ the beauty pass
def _beauty_argv(args):
    """The beauty steps need OpenCV, which the server does without (as transcription brings its own packages): they
    run in an environment that adds it to this server's own."""
    uv = os.environ.get("UV") or shutil.which("uv") or os.path.expanduser("~/.local/bin/uv")
    if not uv or not os.path.exists(uv):
        raise ValueError("uv was not found, so the environment for the beauty pass cannot be started. Install uv and try again.")
    pkg = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); server = os.path.dirname(pkg)
    if os.path.exists(os.path.join(server, "pyproject.toml")):
        return [uv, "run", "--quiet", "--project", server, "--with", OPENCV, "python", "-m", "vlogkit.beauty"] + [str(a) for a in args], {}
    return ([uv, "run", "--quiet", "--no-project", "--with", OPENCV, "--with", "numpy", "--with", "pillow", "python", "-m", "vlogkit.beauty"] + [str(a) for a in args],
            {"PYTHONPATH": pkg})


@tool
def beauty_people(folder: str, again: bool = False) -> str:
    """Who is in the footage: looks at a frame every few seconds of every clip, groups the faces into persons A, B, C, ...
    (most seen first) and draws a sheet with a row of faces per person, each labelled 'clip seconds'. Open the sheet and
    decide who the main person is: whoever holds the camera and talks to it. That letter goes to beauty_make. The first
    call fetches OpenCV and two small face models (about 80 MB in all); everything runs on this computer. again=True
    looks at the footage afresh (it does so by itself when clips were added)."""
    _ws(folder); argv, extra = _beauty_argv(["people"] + (["--again"] if again else [])); env = _env(folder); env.update(extra)
    try:
        r = subprocess.run(argv, capture_output=True, text=True, env=env, cwd=_folder(folder), timeout=1800)
    except subprocess.TimeoutExpired:
        return "TIMEOUT after 1800s in beauty people"
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr.strip() else "")
    return _clip(("" if r.returncode == 0 else f"FAILED (exit {r.returncode})\n") + out) or "(no output)"


@tool
def beauty_make(folder: str, who: str = "", strength: float = 1.0, remember: bool = False) -> str:
    """The beauty pass: even out the skin (acne marks, scars, redness, blotches) of one person in every shot the compiled
    edit shows, keeping eyes, brows, lips, hair, glasses and the grain of the picture. Run it after edit_build, when the
    cut is settled, and before resolve_build or capcut_build. who = a letter from beauty_people, "everyone", or empty for
    the remembered main person (else the person seen most). strength: 0.5 light, 1.0 usual, 1.5 heavy. remember=True
    keeps this person as the main one for the user's later videos. It follows the faces through each shot, writes
    smoothed COPIES of just those stretches into "edit assets/beauty" (the clips are never changed) and points the edit
    at them; later edit_builds keep using them and say when new shots need another beauty_make. Shots the script marks
    beauty=False stay as filmed. Background job 'beauty' (about a minute per 15 seconds of face shots): poll
    job_status(folder, 'beauty') until it ends with BEAUTY DONE, then open the before-and-after sheet it names and
    look: marks gone, features and skin texture kept, nobody smoothed who should not be."""
    _ws(folder); argv, extra = _beauty_argv(["make", f"--who={who}", f"--strength={strength}"] + (["--remember"] if remember else []))
    return _job_start(folder, "beauty", argv, wait=50, extra_env=extra)


# ------------------------------------------------------------------ Resolve
@tool
def resolve_build(folder: str, resolve_project: str = "") -> str:
    """Build the compiled edit as a new timeline in DaVinci Resolve (Resolve must be open with the davinci bridge started).
    Uses the named Resolve project; else the one used before; else the open project if it already contains this footage;
    else opens or creates a project named after the video (the project that was open is saved first). Imports graphics and
    stems into two new bins, creates the timeline with named tracks, places every picture, layer and overlay, applies looks,
    speeds, transforms, transitions and fades, lays the stems and saves. Never deletes or overwrites anything: a rebuild
    makes a new timeline ("Title v2"). Returns a step-by-step report; 'BUILD DONE with 0 problems' is the goal."""
    return _run(folder, "resolve", ["build"] + (["--project", resolve_project] if resolve_project else []), timeout=3600)


@tool
def resolve_plan(folder: str, resolve_project: str = "", timeline: str = "") -> str:
    """Fallback when resolve_build reports NO_BRIDGE: write the build as Lua files and list them. Pass each file's contents
    to the davinci server's run_lua tool in order (stop at the first result with an 'error' field), then call
    resolve_mark_built. The Resolve project must be open and named as given."""
    return _run(folder, "resolve", ["plan"] + ([timeline] if timeline else []) + (["--project", resolve_project] if resolve_project else []))


@tool
def resolve_mark_built(folder: str) -> str:
    """Record that the planned Lua chunks were run by hand, so the next compile uses new file names."""
    return _run(folder, "resolve", ["built"])


@tool
def resolve_frames(folder: str, frames: list[int], out_name: str = "review") -> str:
    """Review picture of the built timeline at the given timeline frames (as Resolve renders them, with looks and overlays).
    Check every title, every kind of overlay and each look before rendering. Returns the picture's path."""
    if not frames:
        raise ValueError("frames must name at least one timeline frame, such as [0, 120, 480]")
    ws = _ws(folder); os.makedirs(os.path.join(ws, "sheets"), exist_ok=True)
    return _run(folder, "resolve", ["frames", os.path.join(ws, "sheets", _leaf(out_name, "out_name") + ".jpg"), ",".join(str(int(f)) for f in frames)])


@tool
def resolve_render(folder: str, name: str = "") -> str:
    """Start rendering the built timeline to <folder>/export/<name>.mp4 (H.264, timeline resolution; default name = timeline
    name; an existing file is never overwritten). Poll resolve_render_status."""
    return _run(folder, "resolve", ["render"] + ([name] if name else []))


@tool
def resolve_render_status(folder: str) -> str:
    """Progress of the render started by resolve_render."""
    return _run(folder, "resolve", ["status"])


# ------------------------------------------------------------------ CapCut
def _capcut(args, folder=None, timeout=1800):
    env = _env(folder) if folder else {k: v for k, v in os.environ.items() if k != "VLOGKIT_PROJECT"}
    try:
        r = subprocess.run([sys.executable, "-m", "vlogkit.capcut"] + [str(a) for a in args], capture_output=True, text=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return f"TIMEOUT after {timeout}s"
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr.strip() else "")
    return _clip(("" if r.returncode == 0 else f"FAILED (exit {r.returncode})\n") + out) or "(no output)"


@tool
def capcut_status() -> str:
    """Is CapCut (desktop) installed, which version, where its projects live, and what can and cannot be done with it from outside."""
    return _capcut(["status"])


@tool
def capcut_projects() -> str:
    """The projects CapCut has on this computer: last change, length, name (read only)."""
    return _capcut(["list"])


@tool
def capcut_build(folder: str, name: str = "", subtitles: str = "image") -> str:
    """Write the compiled edit (after edit_build) as a new, fully editable CapCut project; CapCut does not need to be told and
    lists it on its home screen at once. Same edit list as resolve_build: cuts, speeds, freezes, reversed shots, layers and
    picture-in-picture, crops, looks (as LUTs), push-ins, dissolves, dips and fades (as keyframes), every caption and animation,
    and the sound stems on their own tracks. subtitles="text" writes spoken-line subtitles as CapCut text the user can retype
    (default font) instead of the theme's pictures. The media is placed under ~/Movies/vlogkit/<video>/ as no-cost clones,
    because CapCut may only read the Movies folder. Never changes an existing CapCut project: a rebuild makes "Title v2".
    CapCut cannot be made to export from outside: the user presses Export (or you drive the app with computer-use tools),
    then render_verify(folder, path=<exported file>) checks the result. Returns what was written and any NOTE lines about
    things that were approximated."""
    args = ["build"] + ([name] if name else []) + (["--text-subtitles"] if subtitles == "text" else [])
    _ws(folder)
    return _capcut(args, folder)


@tool
def capcut_inspect(name: str) -> str:
    """Tracks and items of one CapCut project by name, as CapCut last saved it (read only): use it to see what the user changed."""
    return _capcut(["inspect", _leaf(name, "the project name")])


@tool
def render_verify(folder: str, path: str = "", frames: list[int] = []) -> str:
    """Check a finished render: frame count against the edit list, loudness, how closely its sound matches the intended mix
    overall and per chapter (below about 0.98 = something missing or shifted), how far voices sit above the music, the end
    fade; writes a sheet of frames (path in the output) to look at. path empty = the last Resolve render; for a CapCut export
    pass the exported file."""
    ws = _ws(folder)
    if not path:
        path = json.load(open(os.path.join(ws, "project.json"))).get("render", {}).get("path", "")
    if path:                                    # "~/Movies/day.mp4", or "export/day.mp4" inside the footage folder
        path = os.path.expanduser(path); path = path if os.path.isabs(path) else os.path.join(_folder(folder), path)
    if not path or not os.path.exists(path):
        return f"no render file at {path}" if path else "no render file found; pass its path"
    return _run(folder, "verify", [path] + ([",".join(str(int(f)) for f in frames)] if frames else []), timeout=1800)


# ------------------------------------------------------------------ memory across videos
@tool
def history(action: str = "list", entry: dict = {}) -> str:
    """The user's record of finished videos, so each new one can be different. action="list" shows earlier videos (concept,
    theme, music, looks). action="add" stores entry = {"title", "folder", "concept", "theme", "music": [...], "looks": [...],
    "length", "notes"} when a video is finished."""
    p = os.path.join(HOME, "history.json"); h = json.load(open(p)) if os.path.exists(p) else []
    if action == "add":
        e = dict(entry); e.setdefault("date", datetime.date.today().isoformat()); h.append(e)
        os.makedirs(HOME, exist_ok=True); json.dump(h, open(p, "w"), ensure_ascii=False, indent=1)
        return f"recorded; {len(h)} videos in the history"
    if not h:
        return "no earlier videos recorded"
    return "\n".join(f"{e.get('date', '?')}  {e.get('title', '?')}: concept '{e.get('concept', '?')}', theme {e.get('theme', '?')}, "
                     f"music {e.get('music', [])}, looks {e.get('looks', [])}" + (f" ({e['notes']})" if e.get("notes") else "") for e in h)


@tool
def preferences(action: str = "get", values: dict = {}) -> str:
    """The user's standing preferences for all videos (language of speech, subtitle language, frame size, anything they have
    asked for). action="get" reads them; action="set" merges values into them. Read them at the start of every edit."""
    p = os.path.join(HOME, "config.json"); c = json.load(open(p)) if os.path.exists(p) else {}
    if action == "set":
        c.update(values); os.makedirs(HOME, exist_ok=True); json.dump(c, open(p, "w"), ensure_ascii=False, indent=1)
    return json.dumps(c, ensure_ascii=False, indent=1) if c else "no preferences saved yet"


def main():
    mcp.run()


if __name__ == "__main__":
    main()
