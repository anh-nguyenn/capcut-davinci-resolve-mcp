# The edit script

An edit script is a Python file, normally `<folder>/edit assets/edit.py`, that describes the video
from top to bottom. `edit_compile` (or `edit_build`) runs it. It starts with:

```python
from vlogkit.dsl import *
theme("pop")                      # the graphics theme for this video
```

and ends with `finish()`.

Contents: [the model](#the-model) · [chapters](#chapters) · [picture events](#picture-events) ·
[overlays](#overlays-captions-titles-stickers) · [layers](#picture-layers) ·
[sound](#sound) · [animations](#animations) · [reading the report](#reading-the-report) ·
[patterns](#patterns) · [things that bite](#things-that-bite)

## The model

There is a **cursor** that starts at 0 and moves forward every time you add a picture event. Each
picture event (`S`, `B`, `F`, `P`, `C`, `M`) goes on the main picture track at the cursor and
returns a dict describing itself: `e["r"]` is its timeline start frame, `e["n"]` its length in
frames. Overlays, layers and sounds are then attached to an event or to a time.

- Times you pass in are **seconds in the source clip** (as printed on contact sheets and in the
  transcript). Positions you get back are **timeline frames**. `FPS` converts: `e["r"] / FPS` is
  seconds on the timeline, `fr(1.5)` is 1.5 seconds in frames.
- Clip ids are the strings from `project_init`: `"001"`, `"002"`, ... Photos are `"p001"`, ...
  Clips from another project registered with `sources` are `"alias:001"`.
- Video tracks: 1 picture, 2-4 picture layers, 5 frames/borders, 6 effects, 7 captions, 8 titles,
  9-10 spare. Audio is mixed for you into stems: music, original audio, sound effects, narrator.

## Chapters

```python
CH(name, music=None, m0=0.0, look=None, snap=True, xf=1.2, mgain=0.0, bpm=100.0)
```

Every picture belongs to a chapter. A chapter sets the music, where in the track it starts (`m0`
seconds, snapped to the nearest beat), and the colour look of its footage.

- `music`: id of a track registered with `music_add`, or `None` for no music (then `bpm` sets the
  beat grid used for shot lengths).
- `m0`: pick from `music_profile`. Start the cold open on a quiet part; start the title chapter a
  few beats before a lift so the title lands on it.
- `look`: name of a look installed with `looks_make`. A shot can override it with `look="other"`.
- `snap`: when True, shots measured in beats end exactly on beats of this track.
- `xf`: seconds of crossfade from the previous chapter's music. `mgain`: dB trim for this track.
- `m0="continue"`: the previous chapter's track plays straight on, with no restart or crossfade.
  Use it when one song should run under several chapters that each want their own look or name:
  `CH("street", music="demo", m0="continue", look="street")`.
- The report shows where `m0` really landed ("asked 31, moved to the beat").

## Picture events

```python
S(cid, a, b=None, pre=0.15, post=0.25, lvl=-16.0, duck=-10.0, **props)
```
**Sync bite**: picture with its own sound, voices up. `a, b` are source seconds, or words to find
in what was said: `S("012", "so hungry", "let's go")` runs from the word "so" to the word "go";
with only `a`, it runs to the end of that sentence. Matching ignores case and punctuation but the
words must be the transcript's own (numbers too: "10", not "ten"). The compile report lists every
bite with the words it holds: read it.
`pre`/`post` pad the cut so words are not clipped; take times from `transcript_words` and cut at
the `‖` pauses. `duck` is how far the music drops (dB) under this voice, never less than 10 dB (a value closer
to 0 is treated as -10); `lvl` is the voice loudness.

```python
B(cid, t, n=2, x=1.0, amb=-31.0, stab=True, dur=None, **props)
```
**B-roll** from about `t` seconds for `n` beats (or `dur` seconds). `stab=True` picks the
steadiest stretch near `t`. `x` is speed: `0.5` slow motion, `2`-`8` fast, negative for reverse
(then `t` is the moment shown first and it runs backwards from there). `amb` is the level of the
clip's own ambience under the music; `None` for silence. Ambience is only kept at normal speed.

```python
F(cid, t, n=4, dur=None, **props)        # freeze frame of cid at t
P(photo, n=3, dur=None, **props)         # a photo ("p001"); fills the frame unless fill=False
C(kind, n=None, dur=3.0, **fields)       # a full-screen card drawn by the theme (title, chapter card, end card)
M(anim_or_name, dur=None, s=0.0, **props) # an opaque animation as a picture (see Animations)
```

`**props` on any picture event:

| prop | meaning |
|---|---|
| `look="name"` | override the chapter's look (`look=None` for none) |
| `fx=("push",)` | slow push-in. `("dis",)` cross-dissolve from the previous shot, `("dip",)` dip through black. Combine: `fx=("dis", "push")` |
| `fill=True` | zoom a vertical clip (or odd-shaped photo) to fill the frame instead of showing bars |
| `zoom=1.2`, `pan=`, `tilt=` | scale and shift (pixels; pan right and tilt up are positive) |
| `rot=`, `flipx=True` | rotate (degrees), mirror |
| `crop=[l, r, t, b]` | crop in source pixels |
| `op=`, `cm=` | opacity 0-100, Resolve composite mode number |
| `fade=[in, out]` | fade frames. The last picture gets a fade-out automatically |

`VO(cid, t0, t1, lvl=-16.0, duck=-11.0)` starts the *sound* of a clip at the cursor without its
picture and returns its length in seconds; add b-roll after it to cover that time. This is how a
story someone tells becomes a montage. It pads the times a little (`pre`, `post`) like `S`. To
subtitle it, hang the caption on the first b-roll shot: `on(e, "sub", start=0.2, end=d, text="...")`.

## Overlays: captions, titles, stickers

Graphics are drawn by the theme. `theme_kinds` lists each theme's kinds and fields.

```python
on(ev, kind, start=0.0, end=None, role="sub", **fields)   # over an event, from start to end seconds into it
subs(ev, [(t0, t1, "text"), ...], kind="sub", role="sub", **fields)   # subtitles; times are SOURCE seconds
ov(kind, r, n, role="sub", fi=3, fo=4, op=None, cm=None, **fields)    # anywhere: frame r, n frames
ova(name, r, n, role="fx", fi=0, fo=0, ext="png", s=0)                # a ready-made asset (theme extras, animations)
```

- `role` picks the track: `"sub"` captions (7), `"title"` titles (8), `"fx"` (6), `"frame"` (5),
  or a track number such as `9`. Two overlays on the same track cannot overlap in time; the
  compiler moves a colliding one to a spare track and prints a WARN. Avoid it by giving
  simultaneous overlays different roles: subtitles on `"sub"`, a corner stamp on `"title"` or `9`.
- `subs` takes the times straight from `transcript_words`, clips each line to its event and stops
  it where the next begins. Lines shorter than 6 frames are dropped.
- `at(ev, t)` gives the timeline frame where source second `t` of an event is shown, for placing
  an overlay or sound on an exact moment: `ov("tag", at(e, 14.2), fr(1.5), text="!!")`.
- Full-length overlays (letterbox bars, tape frame): `ova("bars", 0, now(), role="frame")` just
  before `finish()`.

## Picture layers

```python
LAY(cid, t, trk=2, r=None, n=None, x=1.0, look="ch", kind="v", amb=None, **props)
place(rect, cx=None, cy=None, zf=1.0, rot=None)     # -> props that show a clip inside rect=(x, y, w, h)
```

`LAY` puts another picture on track 2, 3 or 4 over the *last* picture event (or at frame `r` for
`n` frames). With `place` it becomes picture-in-picture or a split screen:

```python
e = B("014", 20, n=8)
LAY("015", 5, trk=2, **place((1180, 80, 640, 360)))          # small window, top right
```

`place` crops the layer to the window's shape and keeps source point `(cx, cy)` in its middle.
For a photo layer use `kind="p"`. Themes with frames (`storybook` `split`, `post`) are built for
this: draw the frame as an overlay and fill its windows with layers.

Vertical clips (1080x1920 in a 1920x1080 timeline) make a three-panel shot:

```python
e = B("021", 4, n=4)                       # centre panel
LAY("021", 6, trk=2, pan=-2023); LAY("021", 9, trk=3, pan=2023)
```

`pan=±2023` moves such a clip exactly one third of the frame. (This number is for that size
combination; check other sizes with `resolve_frames`.)

## Sound

```python
sfx(name, dt=0.0, lvl=-22, at=None)          # at the cursor + dt seconds, or at an absolute second
N(text, voice="Daniel", rate=165, lvl=-15.0, at=None, duck=-12.0, gap=0.0)   # narrator line, returns its length
```

- `sfx_list` shows the built-in sounds. Because the cursor has already moved past an event when
  you write the next line, place sounds on an event with `at=e["r"] / FPS` (its start), or use a
  negative `dt`.
- `N` speaks a line with the macOS speech synthesizer on its own audio track (so the user can mute
  or re-record it) and ducks the music. It starts at the cursor: call it *before* the pictures it
  should play over, and give those pictures at least the returned length. `say -v '?'` lists
  voices.
- Music levels and ducking are automatic: every `S`, `VO` and `N` dips the music. Ducks closer
  than 0.8 s merge, so music does not pump between sentences.

## Animations

```python
a = anim("opening", "board", rows=[...])     # render one of the theme's animations (cached)
M(a)                                         # opaque animation: a picture event
ova(a["name"], e["r"], a["frames"], ext="mov")   # transparent animation: an overlay
```

`anim` returns `{"name", "dur", "frames", "alpha", ...}` plus whatever the theme reports (for
example `keys`, the times of each key press in the `storybook` typewriter, for placing key
sounds). `alpha` tells you which of the two placements applies. Long animations are large files
(a transparent one is about 6 MB per second): keep them short.

## Skin smoothing (the beauty pass)

The script never names a smoothed copy. `beauty_make` writes copies for the shots of the compiled
edit, and from then on every compile shows a shot from a copy wherever one covers it, and says so
in the report (`beauty: 16 shots use smoothed copies ...`).

```python
S("020", 4.4, 8.4, beauty=False)      # this one shot stays as filmed
beauty(False)                          # so does everything after this line...
beauty(True)                           # ...until this one
```

A shot that was added or moved after `beauty_make` is shown as filmed, with a `WARN` that names
how many: run `beauty_make` again. Speed changes, reverses and freezes work on copies as on clips.
The storyboard labels a shot on a copy with `*` after its clip number.

## Reading the report

```
total 5391 frames = 179.9s (3.00 min); pictures 84; layers 6; overlays 97; ...; build tag a
  open              0.0-   9.6s (  9.6s) music lofi 12.0-21.6 of 142s look day
  market            9.6-  71.2s ( 61.6s) music funk 30.1-91.7 of 95s look market OVERRUN
  WARN overlay moved to V9: gaabc_sub @812
```

- `OVERRUN`: the chapter needs more music than the track has left. Lower `m0`, shorten the
  chapter, or split it over two tracks.
- `WARN overlay moved`: two overlays shared a track; give one another `role`.
- `WARN ... source too short`: the clip ends before the shot does; move `t` earlier or shorten it.
- `WARN no beat for the shot`: it says which: the chapter has run past the end of its music
  (shorten it, lower `m0`, or change track), or the shot is shorter than the minimum.
- `WARN look ... has not been made`, `WARN theme ... has no graphic kind`: a name the build would
  stop on. Unknown clips, photos and sound effects stop the compile with the valid names.
- `LAYER OVERLAP`: two layers on the same track at once; use another `trk`.
- `WARN the voice ... runs past the end of the video` (also for a narrator line or a sound effect):
  sound is cut where the pictures end. Add pictures after the `VO` or `N`, or shorten it.
- From the audio step: `hit gain cap: [("012", 31)]` means that voice was too quiet to bring up
  to level. Cut it, or keep it short with a subtitle.

The build tag (`a`, `b`, ...) is part of every generated file name and advances after each Resolve
build. You never set it; it exists because Resolve must not be handed a changed file under a path
it already knows.

## Patterns

**Cold open, then title on the lift**
```python
CH("open", music="lofi", m0=8.0, look="day")
e = S("031", "this is the best", "ever had"); subs(e, [(41.2, 43.0, "This is the best thing I've ever had.")])
e = F("031", 43.4, n=4); on(e, "big", text="(it was 9 am)"); sfx("camera_shutter", at=e["r"] / FPS)
ova("white", e["r"], 4, fo=4)                          # flash on the freeze
LIFT = 32.7                                            # from music_profile: where the track lifts
CH("title", music="lofi", m0=30.5, look="day")         # start a little before it
e = B("002", 12, n=8, fx=("push",))
on(e, "title", start=LIFT - 30.5, en="MARKET DAY", meta="saturday", role="title")   # the title appears on the lift
sfx("whoosh_long", at=e["r"] / FPS + LIFT - 30.5 - 0.3)
```

**Montage on the beat**
```python
for cid, t in [("004", 3), ("005", 11), ("007", 2), ("007", 19), ("009", 6)]:
    B(cid, t, n=2)
B("010", 14, n=4, x=0.5)                               # land on a slow one
```

**A story told over pictures**
```python
d = VO("018", 62.0, 74.5)                              # her explaining the plan
B("019", 4, dur=d * 0.4); B("020", 10, dur=d * 0.3); B("021", 2, dur=d * 0.3)
```

**Speed through the boring part**
```python
e = B("022", 5, n=8, x=6.0); on(e, "tag", text="15 minutes later", x=120, y=120); sfx("whoosh_short", at=e["r"] / FPS)
```

**Flashback or gag in another look**
```python
e = B("003", 40, n=4, look="sepia"); on(e, "tag", text="earlier that day")
```

**Counting gag across the video**: keep a counter in Python and show it each time.
```python
count = 0
def another(e):
    global count; count += 1
    on(e, "num", big=str(count), en="coffees so far", role="title"); sfx("ding", at=e["r"] / FPS)
```

**Decorate every shot** (a stamp, a frame): set a hook once.
```python
def stamp(ev, opts):
    if ev["k"] == "v": on(ev, "corner", text="DAY 3", role=9)
HOOK["attach"] = stamp
```

**Ending**
```python
e = B("040", 30, n=8, x=0.5, fx=("dis",)); on(e, "big", text="goodnight", fs=160)
C("card", dur=2.5, text="see you tomorrow", fx=("dip",))
finish()
```

## Things that bite

- `finish()` must be the last line; nothing after it is used.
- An event's overlays must fit inside the video: an overlay past the end is flagged.
- The storyboard shows each shot's source frame with the captions that are up at its middle. It
  does not show layers, looks or zooms on clips; the editor does (`resolve_frames`, or CapCut's
  preview). `storyboard(first, last)` writes its own `story_part_...` file.
- Caption positions (`x`, `y` in theme fields) are the centre of the graphic in frame pixels
  unless the theme's `theme_kinds` text says otherwise.
- `B` may move your `t`: `stab=True` picks the steadiest moment near it, and a shot too long for
  the clip slides earlier. Pass `stab=False` when the exact moment matters.
- `print()` in the script shows up in the compile report; an event is a dict (`r`, `n`, `s`, `x`,
  `cid`, `look`, `ch`, `i`) you can read.
- Reverse and fast shots need source to run through: a 2-second shot at `x=4` uses 8 seconds of
  the clip.
- Clips whose frame rate differs from the timeline are handled (they play at normal speed), but a
  50 or 60 fps clip slowed with `x=0.5` is the smooth kind of slow motion; a 30 fps one is not.
- Text in captions is drawn by the theme's fonts. If a script or symbol shows as a box in
  `graphics_test`, use the theme's `native_font` option or a different theme.
- The script is ordinary Python: loops, functions and variables are welcome. Keep it readable;
  the user may want to change a caption later.
