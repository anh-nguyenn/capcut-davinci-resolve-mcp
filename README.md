# vlogkit

Turn a folder of clips into a finished, creative vlog with Claude Code, in DaVinci Resolve or CapCut.

You put the day's clips in one folder, named so that file-name order is the order things
happened. You ask Claude to edit it. Claude watches the footage, reads what was said, picks a
concept that is different from your last videos, finds music and cuts on its beat, writes
subtitles and captions, mixes your original voices over the music, and builds the edit as an
editable timeline in Resolve (rendered and checked for you) or as an editable project in CapCut
(you press Export).

vlogkit is a Claude Code plugin with two parts:

- the **`vlog-editor` skill**: how to edit (workflow, craft, concepts, the edit-script language);
- the **`vlogkit` MCP server**: the tools that do the work (34 of them, from contact sheets to the
  Resolve and CapCut builds).

## Using it

```
My day/
  01 leaving home.mp4      clips: any names, used in file-name order
  02 breakfast.mp4
  ...
  music/                   optional: your own music
  sfx/                     optional: your own sound effects
  notes.txt                optional: title, who is who, the mood, what to leave out
```

Open DaVinci Resolve and start the bridge (Workspace > Scripts > Claude_MCP_Bridge), or have CapCut
installed, then in Claude Code:

```
/vlogkit:vlog-editor ~/Videos/My day
```

or just say it: "edit the videos in ~/Videos/My day into a vlog". Add anything you care about:
"keep it under three minutes", "English subtitles", "make it a cooking show", "build it in CapCut".

When it finishes you have:

- `My day/export/<title>.mp4`: the video;
- a timeline in Resolve with every caption, layer and sound stem on its own track, to change by
  hand if you like;
- `My day/edit assets/`: the edit script, graphics and audio (keep this while you keep the
  timeline);
- `My day/.vlogkit/`: working files (safe to delete).

Your clips are never changed. Nothing in Resolve or CapCut is deleted or overwritten: a new attempt
is a new timeline or project.

### Resolve or CapCut

| | DaVinci Resolve | CapCut (desktop) |
|---|---|---|
| How | driven live through its scripting bridge | a complete project is written into CapCut's project folder; CapCut lists it by itself |
| Finished file | rendered and verified with no clicks | you press Export in CapCut, then the file can be verified |
| What you get to edit | timeline with every caption, layer and stem on its own track | the same, as a CapCut project; subtitles can be real CapCut text you retype |
| Its own effects library | not used | not reachable from outside: add CapCut effects, filters, transitions and templates by hand |
| Needs | Resolve open with the bridge started | CapCut installed (tested with 9.5 on macOS) |

CapCut may only read your Movies folder, so a CapCut build places the media it uses in
`~/Movies/vlogkit/<video>/` (no-cost clones on the same disk). To make CapCut the default, tell
Claude "use CapCut by default".

It remembers across videos in `~/.vlogkit/`: your preferences, a music library, and a history of
concepts used, so a series does not repeat itself.

## Requirements

- macOS (the Resolve bridge, the fonts the themes use and the `say` narrator are macOS things).
- An editor, one or both: [DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve)
  (the free edition works) with the [DaVinci Resolve MCP bridge](https://github.com/kingjamesch/davinci-resolve-mcp)
  installed in Claude Code; and/or the CapCut desktop app.
- [uv](https://docs.astral.sh/uv/) and `ffmpeg` on your PATH.
- Apple Silicon for speech transcription (it uses `mlx-whisper`; the first run downloads a model
  of about 1.6 GB). Without it Claude edits from the pictures alone.
- Google Chrome (or Chromium, Edge, Brave) for the themes drawn with HTML: `pop`, `storybook`,
  `documentary`. `signage` and `vhs` do not need it.
- Free disk space: working files take a few percent of the footage size, and a render about
  90 MB per minute of 1080p video.

## Install

```
claude plugin marketplace add anh-nguyenn/vlogkit
claude plugin install vlogkit@vlogkit
```

Restart Claude Code. The first start of the server creates its Python environment (a minute,
needs the network once). To remove it: `claude plugin uninstall vlogkit@vlogkit`.

## What is in the box

**Themes** (the graphics of a concept; you can write your own, see
`skills/vlog-editor/references/concepts.md`):

| theme | looks like | good for |
|---|---|---|
| `pop` | chunky outlined subtitles, sticker pills, huge freeze-frame words | daily vlogs, food, friends |
| `signage` | airport wayfinding signs, split-flap boards, boarding passes, stamps | travel days, journeys |
| `storybook` | chapter cards, yellow cinema subtitles, postcards, typewriter, credits | holidays, celebrations |
| `documentary` | letterbox, narrator, lower thirds with Latin names, survey data | markets, crowds, food hunts |
| `vhs` | camcorder display, closed captions, blue screens, tracking noise | last days, recaps, nostalgia |

**Looks**: 20 colour recipes (clean, pastel, night city, tape, sepia, night vision, ...) turned
into LUTs, adjustable per project.

**Sound**: 30 synthesized effects (whooshes, pops, shutter, typewriter, flaps, tape noises, ...),
beat analysis for any music file, automatic ducking of music under voices, loudness to -14 LUFS.

**Effects in the edit script**: beat-synced cuts, freeze frames, speed ramps and reverse,
push-ins, dissolves, flashes, picture-in-picture, split screens, photo sequences, voice-over over
b-roll, a synthetic narrator, theme animations.

## Using the tools without the skill

Every tool is also a command:

```
cd server
uv run vlogkit ~/Videos/my-day project --title "My day"
uv run vlogkit ~/Videos/my-day prep
uv run vlogkit ~/Videos/my-day compile          # runs "edit assets/edit.py"
uv run vlogkit ~/Videos/my-day gfx render
uv run vlogkit ~/Videos/my-day audio
uv run vlogkit ~/Videos/my-day resolve build
```

`server/tests/smoke.sh` runs the pipeline up to the Resolve build on generated test footage, and
`server/tests/call.py` calls any tool through the MCP protocol.

## Things to know

- **Music.** vlogkit does not ship music. Claude uses what you put in `music/`, your library, or
  free-to-use tracks it finds, and tells you the source and licence of each. Check licences
  yourself before posting publicly.
- **The edit script is code.** `edit assets/edit.py` and custom themes are Python that the tools
  run on your machine. Claude writes them for your footage; do not run ones from strangers.
- **Claude cannot hear.** It works from transcripts, pictures and measurements. Listen to the
  result once before you post it.
- **Subtitles** come from automatic transcription and Claude's translation; names and numbers are
  where mistakes hide.
- **Privacy.** By default the skill keeps people's names out of captions and leaves out shots of
  documents and moments someone asked not to be filmed, and tells you what it left out.
- **16:9 only** for now: the bundled themes are drawn for 1920x1080.

## Layout

```
.claude-plugin/        plugin and marketplace manifests (the MCP server is declared in plugin.json)
skills/vlog-editor/    SKILL.md, references/, examples/, assets/theme_template.py
server/                the Python package (src/vlogkit) and its tests
```

## Licence

MIT. The Resolve bridge it talks to is a separate project with its own licence.
