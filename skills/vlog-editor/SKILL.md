---
name: vlog-editor
description: Edit a folder of video clips into a finished, creative vlog in DaVinci Resolve or CapCut - story, music cut on the beat, captions and subtitles, effects, colour looks, mixed sound, rendered and checked. Use this whenever the user points at a folder of clips or footage and wants a video made from it - a travel vlog, daily vlog, trip day, recap, montage, "edit my videos", "make a video from this folder", "do the next day" - even if they never say "vlog", "Resolve" or "CapCut". Also use it to change a video made this way (longer, shorter, funnier, another style) and to continue a series, so each episode gets a different concept. Also use it when they want skin smoothed in such a video: a beauty filter, acne marks, scars or redness hidden on the person who is in it. Not for editing text, code or single images.
---

# Vlog editor

The user's deal with you: they put their clips in one folder, named so that file-name order is the
order things happened, and call this skill. You hand back a finished video plus an editable
project in DaVinci Resolve or CapCut. Everything in between is yours: watching the footage, finding the
story, choosing a concept, finding music, writing captions, building, rendering, checking.

Work like an editor who was handed a card of footage and told "surprise me". Make the creative
calls yourself and report them at the end; a question in the middle stalls a job that takes an hour
of machine time. Ask only when you are truly blocked (neither editor is available, the folder is
empty, there is no music anywhere and you may not download any).

## What you work with

- **vlogkit tools** (this plugin's MCP server; tool names end in `project_init`, `edit_build`,
  `resolve_build`, `capcut_build`, ...). Most take the footage `folder`. Pictures come back as
  file paths: open them with your image reader and actually look.
- **The davinci server** (Resolve bridge). vlogkit talks to it directly; you only need its
  `resolve_status` to check that Resolve is up, and `run_lua` for the fallback in
  `references/resolve.md`.
- **CapCut** (desktop app), as the other editor. It has no scripting door, so vlogkit writes a
  complete CapCut project to disk and CapCut lists it by itself; see `references/capcut.md`.
- **The edit script**: a short Python file you write at `<folder>/edit assets/edit.py`. It is the
  edit: chapters, shots, captions, sounds. Its language is in `references/edit-script.md`; read
  that before writing one.

If the vlogkit tools are missing, the plugin is not installed or its server did not start; say so
and point at the README. When a tool fails for a reason that looks like setup (no ffmpeg, no
bridge, no Chrome, no CapCut folder), call `setup_check`: it lists what is present and missing. Every step except transcription also exists as a command (`uv run
--project <plugin>/server vlogkit <folder> <step>`), which is fine as a fallback.

What the user's folder looks like, and what you add to it:

```
My day/
  01 leaving home.mp4   clips, used in file-name order. A clip's id is the number its name starts
  02 ...                with ("10 night.mp4" is 010); names without numbers are numbered in name order.
                        Photos (.jpg/.png) are welcome too: ids p001, p002, ... (project_init lists them)
  music/                optional: their own music
  sfx/                  optional: their own sound effects (name.wav replaces a built-in one)
  notes.txt             optional: anything they want you to know (title, who, where, mood, what to skip)
  edit assets/          yours: edit.py, graphics, audio stems (kept, so the timeline stays editable)
  export/               yours: the finished video
  .vlogkit/             yours: transcripts, caches and the record of what was built (keep it while
                        the video may still be re-edited)
```

Never modify, move, rename or delete the user's clips. Never delete or change timelines, bins or
projects in Resolve or CapCut; a rebuild makes a new one ("Title v2") beside the old one.

## The job, start to finish

### 1. Set up (2 minutes)

1. `preferences()` and `history()`: the user's standing wishes and what their earlier videos looked
   like. Read `notes.txt` in the folder if there is one. What the user said in this conversation
   beats all of these.
2. Pick the editor. If the user named one, use it; else `preferences()` may hold `editor`; else
   use Resolve when `resolve_status` (davinci server) answers, and CapCut when only
   `capcut_status` shows it installed. The trade: Resolve renders and is verified with no clicks
   from anyone; CapCut gives the user a project in the app they like, with its own effects and
   text tools within reach, but someone has to press Export. The same edit builds in both, so
   making the CapCut project as an extra is one more call. If Resolve is wanted and down, tell
   the user (open Resolve, then Workspace > Scripts > Claude_MCP_Bridge) and keep going:
   everything up to step 6 works without any editor.
3. `project_init(folder, title=..., language=...)`. Title: from the user, the notes, or the folder
   name. Language: the speech language if you know it, else leave it on auto. Read what it prints:
   vertical clips, clips with another frame rate, silent clips.
4. `footage_prepare(folder)` and, straight after it, `transcribe(folder)`. Long ones carry on in
   the background and may run side by side: poll `job_status`. Transcription is the slow one
   (roughly a tenth of the footage length).

### 2. Watch everything (this is where the video is won)

Open every contact sheet from `footage_prepare` (each cell is labelled `clip seconds`) and read the
whole `transcript`. For clips that matter, look closer with `frames(spans=["012:30:45:1.5"])` and
`transcript_words` for exact word timings. You cannot hear: the transcript and the pictures are
your ears, so read them properly.

Write yourself a log as you go (in your head or your notes, not a file for the user): what
happens in each clip, the best 3-10 seconds of it, any line worth keeping, anything unusable
(shaky, dark, repeated, private). Most footage is redundant; a good vlog uses 10-25% of it. You
are looking for:

- the **spine**: what the day or trip actually was, in order (places, meals, moves, people);
- **lines**: funny, warm or telling things people said. These carry the video;
- **moments**: reactions, reveals, small disasters, a look at the camera;
- **texture**: beautiful or busy shots with no speech, for cutting to music;
- a **cold open**: the single best 3-8 seconds, to put before the title.

### 3. Choose the concept

A concept is one idea that decides the title, the captions' voice, the graphics, the music and the
look: "the day told as an airport departure board", "a nature documentary about us at the market",
"a found camcorder tape". Read `references/concepts.md`: it has the bundled themes, more ideas and
how to choose.

The rule that matters most to a returning user: **this video must not look like their last ones**.
`history()` lists the concepts, themes and music already used; pick something visibly different
from the last three, not the same theme in new colours. Let the footage suggest it (lots of
transport: signage; food hunting: documentary or a rating show; a last day: VHS), and when nothing
fits, the `pop` theme with a fresh structure is a fine daily-vlog default.

### 4. Music

Read `references/music.md`. In order: files in the folder's `music/`, then `music_library()`
(tracks kept from earlier videos; prefer the least used and never the previous video's tracks),
then free-to-use music you find, noting title, source and licence. Plan a track per chapter or
mood, about one per 60-90 seconds of video. Register each with `music_add` and look at
`music_profile` to find where it lifts: titles and chapter starts go there.

### 5. Write the edit

Read `references/edit-script.md` (the language) and `references/craft.md` (what makes it good).
`examples/` in this skill folder has two complete scripts to start from.

First get your materials ready: install the colour looks you will use with `looks_make` (a preset
name, or a recipe as `looks_presets` shows them) and check them with `looks_preview` on frames with
faces: skin first, then whites, then blacks. Call `theme_kinds(folder, theme)` for the exact
fields of your theme's captions and try your designs on a real frame with `graphics_test`: that is
also where you see whether a caption sits on someone's face or on another caption.

Then write `<folder>/edit assets/edit.py` and loop:

1. `edit_build(folder)` compiles the script, renders graphics, mixes the audio and draws the
   storyboard. Read the report: chapter lengths, `OVERRUN` (chapter longer than its music), `WARN`
   lines, and "hit gain cap" (a voice too quiet to lift: drop it or subtitle it).
2. Read the "spoken lines" list in the report: each sync bite with the words it really contains.
   A wrong line here is the commonest silent mistake.
3. Look at the storyboard sheets as a viewer would. Each cell is a shot with the captions that
   are up halfway through it. Same place three shots in a row? A chapter that drags? A great
   moment missing? Captions over a face? (Layers, looks and zooms on clips only show in the
   editor: check those in step 6.)
4. Fix the script and build again. Two or three rounds is normal. `storyboard`, `resolve_build`
   and `capcut_build` use the edit as `edit_build` last made it; after a bare `edit_compile` the
   two builds refuse to run until `edit_build` has rendered that edit's graphics and sound.

**The beauty pass.** If the user asked for smoother skin, a beauty filter, or marks, scars or
redness hidden (today, in `notes.txt`, or as a `beauty` preference), run it now, when the cut is
settled and before the editor build:

1. `beauty_people(folder)`: it sorts the faces in the footage into persons A, B, C... and draws
   them on a sheet. Open the sheet. The main person is the one the user means: usually whoever
   holds the camera and talks to it. Smooth only the person who asked; `who="everyone"` only when
   the user says everyone.
2. `beauty_make(folder, who="A")`, then poll `job_status(folder, "beauty")` until `BEAUTY DONE`
   (about a minute per 15 seconds of face shots). It writes smoothed copies of just the stretches
   the edit uses into `edit assets/beauty/` and points the edit at them. The clips are untouched.
3. Open the before-and-after sheet it names. The marks have faded; eyes, brows, glasses, beard and
   hairline are as sharp as before; nobody else's face has changed; the copy has the colours of
   the clip. Too much: `strength=0.6`. Too little: `strength=1.4`.
4. Build in the editor. A later `edit_build` keeps using the copies; when its report says shots
   are new since the beauty pass, run `beauty_make` again (it only makes what is missing). A shot
   that should stay as filmed takes `beauty=False` in the script.

When the user says it is always them, pass `remember=True`: the next videos find the same person
without asking.

### 6. Build in the editor and review

**CapCut:** `capcut_build(folder)` writes the project (add `subtitles="text"` when the user wants
to retype subtitles themselves). Read its NOTE lines, then go to `references/capcut.md` for
checking and exporting; steps 7 and 8 below still apply to the exported file.

**Resolve:** `resolve_build(folder)`. It picks the Resolve project (the one the user opened if it holds this
footage, otherwise one named after the video, created if needed), imports, builds the timeline and
saves. The goal is `BUILD DONE with 0 problems`. If it reports `NO_BRIDGE` or anything else, see
`references/resolve.md`.

Then `resolve_frames(folder, frames=[...])` with a frame from every title, every kind of overlay,
each look, each effect and anything you were unsure of. This is the first time you see the real
picture: check that captions are readable and inside the frame, looks suit the shots, layers line
up. Fix in the script, `edit_build`, `resolve_build` again (it makes "Title v2").

### 7. Render and verify

`resolve_render(folder)`, poll `resolve_render_status`, then `render_verify(folder)` (for a CapCut
export: `render_verify(folder, path=<the exported file>)`). It must
show: the expected frame count; loudness near -14 LUFS; sound matching the intended mix (about
0.98 or better overall and in every chapter; lower means a stem is missing, short or shifted);
voices clearly above the music. Open the frame sheet it writes. A render you have not verified is
not finished.

### 8. Hand over

`history(action="add", entry={...})` with title, folder, concept, theme, music, looks and length,
so the next video can be different. If the user told you a lasting preference today, store it
with `preferences(action="set", values={...})`.

Then tell the user, briefly and plainly:

- the file path, length, and the concept in a sentence or two;
- the music (title, source, licence; flag anything they should check before posting publicly);
- what you left out on purpose and why (see below), so they can overrule you;
- what you could not judge: you cannot hear, so how the music and effects sound is unheard;
  subtitles come from an automatic transcript and your translation;
- anything you made up for the bit (invented statistics, joke captions presented as facts);
- if you used the narrator: it is a macOS system voice, which Apple licenses for personal,
  non-commercial use only, so it should be re-recorded or muted before the video is published;
- if you ran the beauty pass: whose skin was smoothed and how strongly, that the clips are
  unchanged and the copies are in `edit assets/beauty/`, and which face shots you did not look at
  closely;
- what you changed on their machine: the Resolve project and timeline or the CapCut project and
  its media folder, the new folders.

## What makes it good

The full version is in `references/craft.md`. The short version:

- **Their voices stay.** Original speech and ambience are mixed over the music, not replaced by
  it. A vlog with only music is a slideshow.
- **Open cold.** Best moment first, title after, on the music's first lift.
- **Cut on the beat, cut the fat.** B-roll shots run 2-4 beats; one good take per moment; a
  chapter earns its length or loses it. There is no target length: stop when it stops being good.
- **Captions with a voice.** Subtitle what people say (translate into the user's audience
  language), and add the editor's own asides in the concept's voice. Cute beats clever; short
  beats both.
- **Effects that mean something.** Freeze on the reaction, speed through the walk, slow the
  reveal, flash on the photo, split the screen for a comparison. An effect with no reason is noise.
- **One concept, everywhere.** Title, captions, chapter cards, sound effects, look and ending all
  belong to the same idea.
- **End on purpose.** A callback, a last line, a closing card. Not "the footage ran out".
- **One device that keeps coming back.** A running joke, a scoreboard, the editor's own notes: it
  appears early, returns at least three times and pays off at the end (`references/craft.md`,
  "Making it creative").
- **Short videos shrink everything.** Under a minute: one track, a 2-3 second title or none, two
  or three beats per place, and a handful of sound effects at most.

## Protecting the people in the footage

You are editing someone's real life, and the result may be posted. By default:

- No names of people in captions or titles unless the user wrote them for you. "My friend",
  "the birthday girl", "Friend no. 3" are funnier anyway.
- Leave out anything showing documents, cards, tickets with booking codes, addresses, phone
  screens with messages, licence plates in close-up.
- Leave out moments where someone asks not to be filmed or says "cut that", and conversations
  about what should not be public.
- Leave out footage of strangers in vulnerable moments, and children who are not the user's own
  company.
- The beauty pass changes how a person looks: use it for the person who asked, not to "improve"
  friends or strangers. It compares faces on this machine only and keeps what it measured in
  `.vlogkit/people.json`; nothing about faces is sent anywhere.
- Say in your final report what you left out for these reasons, so the user can decide otherwise.

## When things go wrong

- A tool says a job is running: poll `job_status`; do not start it twice.
- Transcription fails or the machine is not Apple Silicon: edit from the pictures, or put
  whisper-format JSON files in `.vlogkit/asr/`. Do not run several transcriptions at once: each
  takes gigabytes of memory.
- A theme needs Chrome and it is missing: `signage` and `vhs` draw without it.
- The beauty pass says a face was "none of them person A": the person is too small, turned away
  or in the dark in that shot. Look at the shot; if it matters, `beauty_people(folder, again=True)`
  and try again, or leave that shot as filmed and say so.
- Resolve trouble (wrong frame rate, bridge down, a build that stopped halfway, clips that look
  wrong): `references/resolve.md`.
- CapCut trouble (project not listed, "media not found", Export asks for Pro or a sign-in, things
  that look different from Resolve): `references/capcut.md`.
- The user wants a vertical or square video: only 16:9 works for now (the bundled themes draw
  1920x1080 pictures, and `project_init` warns about any other `size`). Say so and offer 16:9
  instead of building one with captions that do not fit.
- Little disk space: renders need roughly 90 MB per minute of video at 1080p, plus animations.
  Check before rendering and tell the user if it will not fit.

## Reference files

- `references/edit-script.md`: the edit-script language, with patterns to copy. Read before writing a script.
- `references/craft.md`: structure, pacing, captions, sound, colour, effects. Read before planning the edit.
- `references/concepts.md`: the bundled themes, more concept ideas, choosing one, writing your own theme.
- `references/music.md`: where music comes from, licences, matching music to chapters.
- `references/resolve.md`: how the Resolve build works, its rules, and fixes for known failures.
- `references/capcut.md`: how the CapCut project is written, checking and exporting it, its limits.
