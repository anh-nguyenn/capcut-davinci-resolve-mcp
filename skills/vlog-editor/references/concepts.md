# Concepts and themes

A concept is the one idea a video is built on. It answers "what is this video pretending to be?"
and from that answer come the title, the caption voice, the graphics, the music, the look, the
sound effects and the ending. A theme is the graphics half of a concept: the module that draws
its captions, cards and animations.

## Choosing

1. **Start from the footage.** What did this day have a lot of? What was its mood?
2. **Check `history()`.** The new video must be visibly different from the last three: another
   theme, another caption style, another structure, other music. If the user is making a series,
   variety between episodes is the point. Reusing a theme much later is fine if the concept on
   top of it is new.
3. **Make sure you can carry it for the whole length.** A concept that only shows in the title is
   a costume, not a concept. Before committing, list five places it will appear (cold open, title,
   subtitles, one recurring gag, the ending).
4. **Fit the people.** A deadpan documentary suits a chaotic market day; a storybook suits a
   celebration; do not make a parody out of a day that was tender.

| the footage has... | concepts that fit |
|---|---|
| transport, airports, a move from A to B | signage; a boarding-pass journey; a route map with stops |
| food hunting, markets, crowds, animals | documentary; a rating show; a field guide |
| a holiday, birthday, wedding, festival | storybook; a small film in parts; a letter home |
| a last day, a recap, old-feeling places | vhs; a photo album; a postcard set |
| an ordinary day at home or work | pop; a morning-show rundown; a to-do list that gets ticked |
| a challenge, a hike, a game, shopping | a scoreboard; quest log; budget tally |
| night out, city lights | neon looks with pop; a noir with a narrator |

## The bundled themes

Call `theme_kinds(folder, "<name>")` for the exact kinds and fields; this is the overview.

**pop**: the friendly default. Chunky outlined subtitles, sticker pills, huge freeze-frame words,
a chapter title with an optional line in a local script and a route of stops, counters, corner
stamps, colour cards. Needs Chrome. Good for daily vlogs and anything cute. Sounds: pop, boing,
ding, sparkle, whoosh, shutter. Looks: clean, soft_cool, pastel_day, night_city.

**signage**: airports and stations. Yellow wayfinding signs as subtitles, PA announcement
banners, a split-flap departure board (animated opening and a closing "arrivals" flip), boarding
passes as chapter cards, luggage tags, passport stamps, time-zone clocks, a scanner frame. No
browser needed. Text in capitals. Sounds: flaps, chime, stamp. Looks: clean, soft_cool, xray for
the scanner gag.

**storybook**: a small film in parts. Cream-and-red cards with a double frame, yellow cinema
subtitles with speaker labels, bookplates, postcards, split screens, a ledger, a typewriter
opening and an end-credits roll with an outtakes window. Needs Chrome. Sounds: typewriter keys,
carriage, page. Looks: pastel_day, amber_room, peach_street, warm_night, sepia.

**documentary**: a natural-history film about ordinary life. Letterbox bars, narrator subtitles,
lower thirds with invented Latin names, chapter titles, a survey-data card, camera-trap and
night-vision frames, binoculars, an end card; an animated title. Pair with `N()` narration.
Needs Chrome. Sounds: drum, swell. Looks: doc_rich, doc_soft, dusk, night_vision.
Anything stated as a fact for the joke (numbers, species) is your invention: tell the user.

**vhs**: a home camcorder tape. Blocky on-screen display, closed captions, date stamp, REC/PLAY/
REW status, rainbow titler text, blue screens, a cassette label, scan-line frame; animations for
tracking glitches, rewind bars, pause jitter and snow. No browser needed. Sounds: tape click,
static, rewind, beep. Looks: tape, tape_gold, tape_night, faded_memory.

## Ideas beyond the bundle

These need a custom theme (below) or creative use of an existing one's `raw` kind. Each is a
voice plus a few graphic devices:

- **Morning show / news desk**: lower-third headlines, a ticker of the day's "top stories", a
  weather card, a "breaking" banner for small disasters.
- **Video game**: a quest log that ticks off, a health/hunger bar, "achievement unlocked" toasts,
  a boss-fight title for the big meal or the hike, a score screen at the end.
- **Cooking show or restaurant review**: ingredient labels, a star rating that builds, a bill at
  the end.
- **Field notebook / scrapbook**: taped photos, handwriting, arrows and doodles, ticket stubs.
- **Silent film**: intertitle cards, iris-in, a piano track, sepia or mono look, speech shown as
  cards instead of subtitles.
- **Museum audio guide**: exhibit numbers, a placard for each "work", a calm narrator.
- **Sports broadcast**: a score bug, replays in slow motion with a "REPLAY" tag, commentary lines,
  player stats.
- **Heist plan**: a numbered plan read out at the start, then each step stamped done or failed.
- **Text messages / group chat**: speech as chat bubbles, typing dots before punchlines.
- **Weather report or travel brochure**: cheerful brochure headings against what really happened.
- **A countdown**: "ten things that happened today", number cards, the best at number one.
- **Letters home**: a narrator reads a letter; dates and places as postmarks.
- **The editor's cut**: the editor is a character. A typed brief at the start ("make it fun, hide
  my bad angles"), margin notes that comment on the footage, a tally of what was cut, and a last
  note that answers the brief.

Pick the one the footage is asking for. An unexpected match (a sports broadcast of a quiet
breakfast) is often the funniest.

## Writing your own theme

A theme is one Python file. Put it in the footage folder (for example `edit assets/theme.py`)
and name it in the script: `theme("edit assets/theme.py", accent="#e63946")`. Start from
`assets/theme_template.py` in this skill folder; it is a complete small theme.

The interface:

- **HTML theme** (easiest; needs Chrome): a `CSS` string and a `body(job)` function returning the
  HTML for one picture. The page is 1920x1080 with a transparent background, so whatever you draw
  sits over the footage. `job` is the dict of fields from the script plus `kind` and `name`.
- **PIL theme**: `KINDS = {"kind": function(job) -> RGBA image 1920x1080}`. Faster, no browser.
- Optional: `setup(options, ctx)` receives the options given to `theme(...)` and
  `ctx = {W, H, fps, title, ...}`; `EXTRA = [job, ...]` are assets always rendered (a frame, a
  flash); `ANIMS = {"kind": function(params, ctx) -> {"frames": iterator of PIL images,
  "alpha": bool, "meta": {...}}}` for animations.
- The module docstring is what `theme_kinds` prints: document every kind and field there.
- A job with `opaque=True` (cards made with `C(...)`) must paint the whole frame.

Design rules that kept themes looking good on video:

- Type has to survive compression and small screens: nothing under about 34 px, strong contrast,
  an outline or backing behind text that sits on footage.
- Keep text inside the middle 90% of the frame.
- Two type families and three or four colours for the whole theme.
- Use fonts that are on the machine; `graphics_test` shows at once if one is missing (boxes, or a
  fallback serif). Non-Latin scripts need a font that has them.
- Try every kind over a bright frame and a dark frame.
