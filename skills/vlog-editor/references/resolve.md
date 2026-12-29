# DaVinci Resolve: how the build works and what to do when it does not

## What `resolve_build` does

1. Finds the project: the one named in the call; else the one this folder was built into before;
   else the project open in Resolve *if it already contains this folder's clips* (the user made
   it for this video); else it saves the open project and opens, or creates, a project named after
   the video title.
2. In a project with no timelines yet it sets the frame rate and resolution to the edit's.
3. Imports this build's graphics and audio stems into two new bins ("Title - Graphics",
   "Title - Audio") and any footage the project lacks into "Footage".
4. Creates a new timeline with named tracks: V1 Picture, V2-V4 Layers, V5 Frames, V6 Effects,
   V7 Captions, V8 Titles; A1 Music, A2 Original audio, A3 Sound effects, A4 Narrator.
5. Places every picture, layer and overlay; sets speeds, freezes, transforms, crops, looks (LUTs),
   transitions and fades; lays the stems; saves; reports.

It only adds. If a timeline with the title's name exists, the new one is "Title v2", and so on.
Old timelines, bins and render jobs are left for the user to tidy.

The user can keep editing afterwards: every caption is a still on its own track, every sound a
stem, and `edit assets/` holds all of it.

## Rules that came from things going wrong

- **Never replace a file Resolve has already imported.** Resolve remembers a file's length by
  path; a re-rendered stem under the same name gets cut at its old length, silently. vlogkit
  avoids this with the build tag in every generated file name, advancing after each build. So:
  do not copy, rename or overwrite files in `edit assets/` by hand, and rebuild through
  `edit_build` + `resolve_build` rather than patching the timeline.
- **A project's frame rate is locked once it has a timeline.** If `resolve_build` says the project
  runs at another rate, either build into a different project (`resolve_project="..."`) or redo
  `project_init` with that `fps` and rebuild everything.
- **Numbered stills become image sequences.** Resolve merges `IMG_0001.jpg, IMG_0002.jpg` into one
  clip. Generated graphics use letters-only names and photos are copied under letters-only names
  for this reason; do not import the folder's photos by hand.
- **The free edition** has no noise reduction, some effects and no scripting from outside the
  app. Anything Studio-only opens an upgrade dialog that blocks the bridge until the user closes
  it. vlogkit uses none of them; if you script Resolve yourself, stay with transforms, speed,
  composite modes, LUTs, basic transitions and fades.
- **Looks are LUT files** in Resolve's shared LUT folder, subfolder `Vlogkit`. `looks_make` writes
  them there; if that folder is not writable, the build reports "look" problems and the picture
  stays ungraded: tell the user (they can copy the `.cube` files from `.vlogkit/looks/` there).
- **One job at a time in Resolve.** If something else is using this Resolve (another assistant
  session, the user), do not switch projects under it. Check which project is open first; if it
  is someone else's work in progress, ask before building.
- **A timeout means unknown, not failed.** Look at the state (`resolve_frames`, or the davinci
  server's timeline tools) before running a build again.

## When the bridge is not there

Resolve's free edition can only be scripted from inside, so a small bridge script runs in
Resolve (Workspace > Scripts > Claude_MCP_Bridge, once per Resolve session), and the davinci MCP
server talks to it.

- `resolve_status` (davinci server) fails: ask the user to open Resolve and start the bridge
  script from that menu.
- `resolve_build` prints `NO_BRIDGE`: vlogkit could not find the davinci server's package on
  disk (it looks in `~/.local/share/davinci-resolve-mcp`, the plugin cache, and the path in the
  `VLOGKIT_DAVINCI_MCP` environment variable). Use the relay instead:
  1. Open or create the Resolve project yourself (davinci tools), and note its exact name.
  2. `resolve_plan(folder, resolve_project="<that name>")` writes numbered `.lua` files and lists
     them.
  3. Send each file's contents, in order, to the davinci server's `run_lua`. Stop at the first
     result with an `error` field. Each chunk checks the timeline's state first, so re-sending
     one that already ran is refused rather than doubled.
  4. `resolve_mark_built(folder)`.
  The render can be done the same way with the davinci server's render tools.

## When a build stops halfway

The report names the step and the reason. Nothing is rolled back: a partial timeline stays in
the project. Fix the cause and run `resolve_build` again; it builds a fresh timeline under the
next name. Tell the user which leftover timeline they can delete. Common causes:

| message | cause and fix |
|---|---|
| `clip not in the media pool` | the footage import failed (file moved, unsupported codec). Check the file exists and plays in Resolve |
| `overlay not in the graphics bin` | graphics were not rendered: run `edit_build` first and read its graphics line (`missing: [...]`) |
| `files missing on disk` | the same, caught earlier; or the audio step failed |
| `could not place ...` | Resolve refused the item: usually a source range past the end of the clip. Check the WARN lines of the compile |
| `position ... got ...` (listed as a problem, build continues) | an item landed with another length: a speed change ran out of source. Shorten the shot or move its start |
| `look ...` problem | the LUT was not found: run `looks_make` again, then rebuild |
| `transition ...` problem | no room for the transition (the shots have no spare frames around the cut). Harmless: the cut is hard instead |
| `wrong project open` | the user or another session switched projects mid-build. Ask before continuing |

## Checking the result

- `resolve_frames` renders timeline frames through Resolve with everything applied. Look at
  titles, each caption style, each look, each layer layout and both ends of every effect.
- `render_verify` after the render is the real test. Frame count must equal the edit list;
  the sound must match the intended mix (correlation near 1.0, per chapter too). A low chapter
  means a stem is short or missing there: rebuild rather than patch.
- Looks odd in the render but fine in review frames? Check the render sheet for black frames at
  cuts (a clip offline) and for captions that lasted one frame.

## Rendering

`resolve_render` renders the built timeline as H.264 .mp4 at timeline size into `export/`, never
over an existing file. It takes roughly real time on a laptop; poll `resolve_render_status`
every minute or so rather than every few seconds. Check free disk space first (about 90 MB per
minute at 1080p). The user can of course render other formats themselves from the Deliver page.
