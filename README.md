<p align="center">
  <a href="https://anh-nguyenn.github.io/capcut-davinci-resolve-mcp/"><img src="docs/preview.png" alt="vlogkit: clips in, vlog out" width="820"></a>
</p>

# vlogkit: an AI video editor for DaVinci Resolve and CapCut

[![smoke test](https://github.com/anh-nguyenn/capcut-davinci-resolve-mcp/actions/workflows/smoke.yml/badge.svg)](https://github.com/anh-nguyenn/capcut-davinci-resolve-mcp/actions/workflows/smoke.yml)
[Website](https://anh-nguyenn.github.io/capcut-davinci-resolve-mcp/)

A Claude Code plugin: one skill and an MCP server with 37 tools. Point Claude at a folder of
clips and get back a finished vlog and the editable project: story, music cut on the beat,
subtitles and captions, colour looks and mixed sound.

**Status:** early release, macOS only. Built and tested on one Apple Silicon Mac (macOS 26,
DaVinci Resolve 21.2 free, CapCut 9.5). Output is 1080p 16:9. Not affiliated with Blackmagic
Design, CapCut or Anthropic.

## Quick start

```
brew install uv ffmpeg
claude plugin marketplace add anh-nguyenn/capcut-davinci-resolve-mcp
claude plugin install vlogkit@vlogkit
```

Restart Claude Code. Put the day's clips in one folder, named so that file-name order is the
order things happened, then start Claude Code in that folder:

```
cd ~/Videos/"My day" && claude
> /vlogkit:vlog-editor edit this folder into a vlog, build it in CapCut
```

Or just say it: "edit the videos in ~/Videos/My day into a vlog". Add what you care about: "keep
it under three minutes", "English subtitles", "make it a cooking show".

CapCut is the quickest way to try it: there is nothing else to install, and you press Export at
the end. For DaVinci Resolve, where the video is rendered and checked with no clicks, install the
bridge first (see [Requirements](#requirements)).

## What Claude does with the folder

1. Looks through every clip (a still every few seconds, closer where it matters) and reads what
   was said from an offline transcript.
2. Picks a concept that differs from your last videos, and a theme for the captions.
3. Finds music (yours first), analyses its beats and cuts to them.
4. Writes the edit as a short script: chapters, shots, subtitles, captions, effects, sounds.
5. Renders the graphics, mixes your original voices over the music, and builds the timeline.
6. In Resolve: renders the file and verifies it (frame count, loudness, sound against the mix).

Ask for it and Claude also runs a **beauty pass**: it finds the main person in the footage and
evens out their skin (acne marks, scars, redness) in the shots the edit uses, keeping eyes, brows,
glasses and hair sharp and leaving everyone else as filmed. It works on copies; your clips are
never changed.

```
My day/
  01 leaving home.mp4      clips: any names, used in file-name order
  02 breakfast.mp4
  ...
  music/                   optional: your own music
  sfx/                     optional: your own sound effects
  notes.txt                optional: title, who is who, the mood, what to leave out
```

When it finishes you have `My day/export/<title>.mp4`, a timeline with every caption, layer and
sound stem on its own track, and `My day/edit assets/` (the edit script, graphics and audio).

## Themes

<p align="center"><img src="docs/themes.jpg" alt="Sample frames of the five bundled themes: pop, signage, storybook, documentary, vhs" width="900"></p>

These are real frames drawn by the kit over a generated background.

| theme | looks like | good for |
|---|---|---|
| `pop` | chunky outlined subtitles, sticker pills, huge freeze-frame words | daily vlogs, food, friends |
| `signage` | airport wayfinding signs, split-flap boards, boarding passes, stamps | travel days, journeys |
| `storybook` | chapter cards, yellow cinema subtitles, postcards, typewriter, credits | holidays, celebrations |
| `documentary` | letterbox, narrator, lower thirds with Latin names, survey data | markets, crowds, food hunts |
| `vhs` | camcorder display, closed captions, blue screens, tracking noise | last days, recaps, nostalgia |

You can write your own theme: see `skills/vlog-editor/references/concepts.md`.

Also in the box: 20 colour looks turned into LUTs, 30 synthesized sound effects, beat analysis,
automatic ducking of music under voices, loudness to -14 LUFS, beat-synced cuts, freeze frames,
fast and slow motion, reverse, push-ins, dissolves, flashes, picture-in-picture, split screens,
photo sequences, voice-over over b-roll and theme animations.

## Resolve or CapCut

| | DaVinci Resolve | CapCut (desktop) |
|---|---|---|
| How | driven live through its scripting bridge | a complete project is written into CapCut's project folder; CapCut lists it by itself |
| Finished file | rendered and verified with no clicks | you press Export in CapCut, then the file can be verified |
| What you get to edit | timeline with every caption, layer and stem on its own track | the same, as a CapCut project; subtitles can be real CapCut text you retype |
| Its own effects library | not used | not reachable from outside: add CapCut effects, filters, transitions and templates by hand |
| Needs | Resolve open with the bridge started | CapCut installed |

To make CapCut the default, tell Claude "use CapCut by default".

## Requirements

- macOS, [Claude Code](https://claude.com/claude-code), [uv](https://docs.astral.sh/uv/) and
  `ffmpeg` on your PATH.
- An editor, one or both:
  - **CapCut desktop.** Tested with 9.5.
  - **DaVinci Resolve 21.1 or newer** (the free edition works; tested with 21.2) and the
    [davinci-resolve-mcp](https://github.com/kingjamesch/davinci-resolve-mcp) bridge, installed
    as a plugin inside Claude Code:

    ```
    /plugin marketplace add kingjamesch/davinci-resolve-mcp
    /plugin install davinci-resolve@davinci-resolve-mcp
    /davinci-resolve:setup
    ```

    Restart Resolve once, then start the bridge from Workspace > Scripts > Claude_MCP_Bridge
    (once per Resolve session). If you installed the bridge from a git clone and vlogkit reports
    `NO_BRIDGE`, set `VLOGKIT_DAVINCI_MCP` to the clone's folder.
- Apple Silicon for speech transcription. The first transcription downloads about 2.5 GB once:
  the speech model (1.6 GB) and its Python packages. After that it runs offline. Without Apple
  Silicon, Claude edits from the pictures alone.
- Google Chrome (or Chromium, Edge, Brave) for the themes drawn with HTML: `pop`, `storybook`,
  `documentary`. `signage` and `vhs` do not need it.
- Free disk space: working files take a few percent of the footage size, and a render about
  90 MB per minute of 1080p video.

`setup_check` (ask Claude to "check the vlogkit setup") reports what is present and what is
missing. The first start of the server creates its Python environment (about 20 MB, needs the
network once). To remove the plugin: `claude plugin uninstall vlogkit@vlogkit`.

## Limits

- macOS only. 1080p 16:9 only: no vertical video yet.
- Claude sees still frames and cannot hear. Fast action between frames can be missed, and how the
  music and effects sound is unheard. Listen to the result once before you post it.
- Subtitles come from automatic transcription and Claude's translation; names and numbers are
  where mistakes hide.
- CapCut: you press Export, and CapCut may ask you to sign in or upgrade first. Its own effects,
  templates and auto-captions cannot be added from outside. The project format is undocumented and
  may stop working with any CapCut update.
- Photos must be JPG or PNG (HEIC photos are skipped and listed).
- The beauty pass smooths skin; it does not reshape faces, whiten teeth or add make-up. A face
  that is very small, turned away or in the dark may be left as filmed (the report says which).
  About a minute of work per 15 seconds of face shots.
- Text in Thai, Chinese, Japanese or Korean needs the Chrome-drawn themes.
- The narrator is a macOS system voice. Apple's macOS licence allows system voices for personal,
  non-commercial use only. Before you publish a video, re-record or mute the narrator track (it is
  on its own audio track for this reason).
- vlogkit ships no music. Claude uses what you put in `music/`, your library, or free-to-use
  tracks, and tells you the source and licence of each. Check licences before posting publicly.

## What it reads and writes

- **Your clips:** read only. Never modified, moved or renamed.
- **In the footage folder:** `edit assets/`, `export/` and `.vlogkit/` (transcripts, caches and
  the record of what was already built; delete it only when you are finished with the video).
  The beauty pass adds `edit assets/beauty/` (the smoothed copies) and `.vlogkit/people.json`
  (which faces belong to the same person, as numbers; it stays on your disk).
- **In your home folder:** `~/.vlogkit/` (preferences, a history of concepts used, a copy of each
  music track used) and, for CapCut builds, `~/Movies/vlogkit/<video>/` (no-cost clones on the
  same disk, real copies from another disk).
- **In DaVinci Resolve:** saves the project you have open, then opens or creates the project for
  this video; adds bins, one new timeline per build and one render job; sets that project's render
  settings; writes look files into Resolve's LUT folder under `Vlogkit/`. It never deletes or
  renames a timeline, bin or project.
- **In CapCut:** adds one new project per build. Existing projects are never opened or changed.
- **Network:** the tools themselves only download Python packages and the speech model, and for
  the beauty pass OpenCV and two face models from the OpenCV Zoo (YuNet, MIT licence; SFace,
  Apache-2.0; 38 MB, kept in `~/.vlogkit/models` and checked against known checksums). Your video
  files stay on your disk. Claude sees what it looks at: still frames and transcripts are part of
  the conversation, like any file Claude reads.

## How it works

Clips → contact sheets and transcript → Claude writes `edit assets/edit.py` → graphics and audio
stems → Resolve timeline or CapCut project → render → verify. The edit script is the edit:

```python
from vlogkit.dsl import *

theme("pop")
CH("open", music="lofi", m0=6.0, look="home")              # a chapter: its music and colour look
e = S("009", "i have a plan", "it's a bad plan")           # a spoken line, found by its words
subs(e, [(21.0, 22.4, "I have a plan."), (22.9, 24.6, "It's a bad plan.")])
e = F("009", 24.9, n=4); on(e, "big", text="NOTED")        # freeze frame with a huge caption
CH("morning", music="lofi", m0=28.0, look="home")
e = B("001", 4, n=8, fx=("push",))                         # b-roll for 8 beats, slow push-in
on(e, "title", en="A NORMAL TUESDAY", role="title")
B("006", 20, n=6, x=4.0)                                   # the commute at 4x
finish()
```

The language is documented in `skills/vlog-editor/references/edit-script.md`, with two complete
examples in `skills/vlog-editor/examples/`.

## Using the MCP server without the plugin

```
git clone https://github.com/anh-nguyenn/capcut-davinci-resolve-mcp && cd capcut-davinci-resolve-mcp
claude mcp add vlogkit -- uv run --quiet --project "$PWD/server" vlogkit-mcp
```

Other MCP clients: `{"mcpServers": {"vlogkit": {"command": "uv", "args": ["run", "--quiet",
"--project", "/absolute/path/to/server", "vlogkit-mcp"]}}}`. The tools alone do not know how to
edit: give the client `skills/vlog-editor/SKILL.md` as its instructions. Only Claude Code has
been tested.

Every step except transcription is also a command:

```
cd server
uv run vlogkit ~/Videos/my-day project --title "My day"
uv run vlogkit ~/Videos/my-day prep
uv run vlogkit ~/Videos/my-day compile          # runs "edit assets/edit.py"
uv run vlogkit ~/Videos/my-day gfx render
uv run vlogkit ~/Videos/my-day audio
uv run vlogkit ~/Videos/my-day resolve build     # or: capcut build
```

## Questions

- **Does my footage get uploaded?** The tools do not upload anything. Claude reads still frames
  and transcripts, as it reads any file you ask it to work on.
- **vlogkit shows as failed in `/mcp`.** `uv` is not on the PATH Claude Code sees, or the first
  start was still building the environment. Wait a minute and reconnect.
- **`NO_BRIDGE`.** vlogkit could not find the Resolve bridge: see Requirements.
- **The CapCut project is not listed.** Open CapCut once, or set `VLOGKIT_CAPCUT_DRAFTS` to its
  project folder.
- **No Chrome.** Use the `signage` or `vhs` theme.
- **What is left after uninstalling?** `~/.vlogkit`, `~/Movies/vlogkit`, the `Vlogkit` folder in
  Resolve's LUT folder, and the uv and speech-model caches.

## Security

vlogkit runs code. The edit script and any custom theme are Python, written by Claude and executed
by the tools with your account's full rights, outside Claude Code's Bash permission prompts. If
you set these tools to "always allow", Claude can run code it wrote without asking again. The tools
only run an edit script or custom theme that is inside the footage folder. Never use edit scripts
or themes from people you do not trust. The server also starts `ffmpeg`,
headless Chrome (on local pages it generated), `say` and `uv`; it listens on no port. See
[SECURITY.md](SECURITY.md) to report a problem.

By default the skill keeps people's names out of captions, leaves out shots of documents and
moments someone asked not to be filmed, and tells you what it left out.

## Contributing

Issues and pull requests are welcome. Before sending one, run `bash server/tests/smoke.sh`: it
runs the pipeline on generated footage and needs neither Resolve nor CapCut. `server/tests/call.py`
calls any tool through the MCP protocol. The pipeline was built while editing real travel vlogs
and then packaged; the packaged plugin is tested on generated footage.

```
.claude-plugin/        plugin and marketplace manifests (the MCP server is declared in plugin.json)
skills/vlog-editor/    SKILL.md, references/, examples/, assets/theme_template.py
server/                the Python package (src/vlogkit) and its tests
docs/                  the website and README images
```

## Licence and disclaimer

MIT. vlogkit is an independent, unofficial project, not affiliated with or endorsed by Blackmagic
Design, CapCut or Anthropic. DaVinci Resolve, CapCut and Claude are trademarks of their owners.
The Resolve bridge is a separate project with its own licence. Check that your use fits the terms
of the apps and music sources you use.
