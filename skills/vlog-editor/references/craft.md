# Craft: what makes the video good

These are the things that separated the videos people rewatched from the ones that were merely
assembled. None is a law; each has a reason, and the reason is what to hold on to.

## Structure

A day of footage wants this shape (for a video under a minute, shrink it: a 3-second cold open, a
title of 2-3 seconds or just a caption, one or two beats per place, an ending of one shot):

1. **Cold open (3-10 s).** The best single moment, out of order, before anything else. It buys the
   viewer's next thirty seconds. Usually a line plus a reaction, ending on a freeze or a hard cut.
2. **Title (4-8 s).** Over moving footage, on the music's first lift. Say what this is: the day,
   the place, the premise of the concept.
3. **Chapters.** One per place or activity, 30-90 seconds each. Each opens with an establishing
   beat (where are we, a chapter card or a place label), has one or two spoken moments as its
   heart, and b-roll on the music around them. Vary them: a talky chapter, then a montage.
4. **A turn.** Somewhere past the middle, change gear: slow motion on a quiet track, a night look,
   a still-photo sequence, a gag that pays off. Videos without one feel like lists.
5. **Ending (10-30 s).** A callback to the cold open or a running gag, a last line, a closing
   card. Fade out on the music's last phrase rather than cutting it off.

Follow the order things happened in (the user named the files in sequence for a reason); only the
cold open and callbacks jump around.

A daily vlog at home is the same shape, smaller: open on the most alive moment, three or four
short chapters (morning, the thing that happened, food, evening), and an ending. Daily footage
has less spectacle and more talk, so lean on lines, reactions and the editor's asides.

## Choosing what stays

- One take per moment. If there are three clips of the same view, use the steadiest three seconds
  of the best one.
- Speech earns its place by being funny, warm, or necessary to follow the story. "OK so now we are
  walking to..." is necessary once per chapter at most; often a place label does it better.
- Cut inside speech: keep the sentence that lands, drop the wind-up. Cut at pauses (`‖` in
  `transcript_words`) with the default padding so no word is clipped.
- Shaky, dark, out-of-focus footage goes, unless the moment in it is the best thing in the day;
  then it stays, short, and a caption can own the flaw ("camerawork: also hungry").
- There is no target length. A good day is often 3-8 minutes; a quiet one is better at 90 seconds
  than padded to five minutes. If the user gave a length, hit it.

## Pacing

- B-roll shots: 2 beats is brisk, 4 is normal, 8 is for a hero shot or a title. Mix them; a run of
  same-length shots reads as a slideshow.
- Cut on the beat, and put the *change* (a new place, a title, a gag) on a strong beat or a lift.
- After a burst of fast cuts, hold one shot for a long time. Contrast is what makes pace felt.
- Speed changes are punctuation: fast (4-8x) through travel and queues, slow (0.5x) on the reveal
  or the bite of food. Not every shot.

## Captions and subtitles

- **Subtitle what matters**, in the language of the audience (the user's `preferences` usually say
  which). Translate naturally, the way a friend would retell it, not word for word. Automatic
  transcripts mishear, especially names, numbers and anything said while laughing; when a line
  matters and looks wrong, check the frames around it and prefer leaving it out to inventing it.
- Keep lines short: about 40 characters, one line where possible, on screen at least a second.
  Split long sentences into two timed lines.
- **Editor's asides** are where the personality lives: a label on a snack, a rating, a correction
  ("it was not five minutes"), a tiny narrator. Write them in the concept's voice. Cute, specific
  and kind; never mocking the people in the video.
- Put captions where faces are not. Check with `graphics_test` on a real frame from that shot.
- Running gags beat one-off jokes: a counter, a recurring label, a rating scale, a "status" line
  that changes. Set one up early and pay it off at the end.
- Do not caption what the picture already says.

## Sound

- Voices sit on top (the mixer levels them and ducks the music by 9-12 dB under them). If a voice
  is too quiet to lift ("hit gain cap" in the report), cut it or shorten it and subtitle it.
- Keep ambience under b-roll (the default): markets, traffic, waves and cutlery make footage feel
  alive. Silence under music is for dreamy passages only.
- Sound effects are seasoning: a whoosh on a fast move, a shutter on a freeze, a ding on a
  counter, a pop on a sticker. The patterns in the script reference attach one to almost every
  device; in a real edit pick the few that land. About one every five seconds at most (far fewer
  in a quiet video), and all from the same family
  (the theme's doc line "Sound that fits" names its family).
- A narrator (`N`) suits concepts that have one (documentary, storybook). Keep lines short and
  dry; long narration over a vlog is tiring. It is a macOS system voice on its own track. Apple's
  macOS licence allows system voices for personal, non-commercial use only, not for publishing:
  say so in the report, so the user re-records or mutes that track before posting.
- You cannot hear the result. Trust the numbers from `render_verify` and say plainly in the report
  that the sound is unheard.

## Colour

- A look per kind of light, not per clip: daylight, indoors warm, mixed market light, night
  street. `looks_presets` lists the built-in recipes; recipes can be adjusted.
- Judge on faces. Skin should look like skin; then whites should be white; then blacks black. A
  look that flatters the sky and turns people orange is wrong.
- Phone and action-camera footage is already contrasty: gentle looks. Night footage: lift a
  little, do not try to make it day.
- Use a special look (sepia, night vision, x-ray, mono) as a gag or a flashback marker, briefly.
- The storyboard shows ungraded frames; judge looks with `looks_preview` and `resolve_frames`.

## Effects, and when each earns its place

| effect | how | use it for |
|---|---|---|
| freeze frame + big word | `F` + `on(e, "big", ...)` + shutter | a reaction, a face, the instant before disaster |
| flash | `ova("white", r, 4, fo=4)` | on a freeze or a photo, like a camera flash |
| push-in | `fx=("push",)` | titles, a still moment, photos |
| dissolve / dip | `fx=("dis",)` / `("dip",)` | time passing, a change of place, the ending |
| fast / slow / reverse | `x=6`, `x=0.5`, `x=-4` | travel and queues / reveals / "rewind" gags |
| picture-in-picture | `LAY` + `place` | reaction over the thing reacted to; a map or photo inset |
| split screen, triptych | layers + a frame overlay | comparisons, three vertical clips, "meanwhile" |
| photos | `P` | a burst of stills on fast beats; an album ending |
| look change | `look="sepia"` on one shot | flashbacks, "archive footage", night-vision jokes |
| theme animation | `anim` + `M` / `ova` | openings and endings (boards, typewriter, credits, static) |
| full-screen card | `C` | chapter breaks, a joke that needs a pause, the end |

Vertical clips in a horizontal video: fill the frame (`fill=True`) when the subject survives the
crop, make a triptych of three moments, or place it in a window over a wider shot. Black bars are
the last resort.

## Making it creative

A creative vlog is built from these parts. Write each one down before the script:

1. **A premise in one sentence**, taken from the footage. The best source is something a person
   said on camera: "let the AI edit this later" makes the editor a character; "we are never
   finding this place" makes it a search with a counter.
2. **A device that carries the premise**, seen at least three times and paid off at the end: the
   editor's notes in the margin, a scoreboard that ticks up, a checklist that gets crossed off, a
   clock, a recurring sticker for one friend.
3. **Two voices in type.** Subtitles are what people said. The device has its own style, place on
   screen and tone, so the viewer knows who is talking.
4. **A cold open that states the premise**: the line or the moment it comes from, then the title.
5. **A rhythm of talk and air**: a spoken stretch, then 4-8 bars of pictures on the music alone,
   then talk again. A punch-in on the punchline, a freeze with a note on the reaction, speed for
   the walk or the drive.
6. **A callback to end on**: the device's last entry answers its first.
7. **A look made for this video** when no bundled theme says it: two fonts, two or three colours
   and one graphic motif, as a theme of your own (`references/concepts.md`, "Writing your own
   theme"). Try every kind on a real frame with `graphics_test` first.

Jokes you write are yours, not facts from the day: keep them plainly jokes, and list them in the
hand-over.

## Before calling it done

Watch the storyboard and the review frames as the audience would, and ask:

- Would I keep watching after the first ten seconds?
- Is there a stretch where nothing changes for too long?
- Does every caption read in the time it has, and avoid faces?
- Does the concept show up everywhere, or only in the title?
- Is anyone shown in a way they would not like?
- Does it end, or just stop?
