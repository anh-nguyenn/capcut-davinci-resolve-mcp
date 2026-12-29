# CapCut: how the project is written, checked and exported

CapCut (the desktop app) has no scripting interface and no command line. What it does have is a
project folder full of plain JSON, which it watches: a project written there shows up on CapCut's
home screen within a second while CapCut is open (seen on 9.5; with CapCut closed it should be listed at the next start, which was not tested). `capcut_build` writes such a project from
the same compiled edit that `resolve_build` uses. Nothing here talks to the running app.

Tested with CapCut 9.5 on macOS. `capcut_status` shows the installed version; if the major version
is newer, build anyway and look at the result before trusting it (see "When it goes wrong").

## What `capcut_build(folder, name="", subtitles="image")` makes

A new project named after the video ("Title", then "Title v2", ...) containing, bottom to top:

| Track | What is on it |
|---|---|
| Picture | every shot: cuts, speed changes, freezes (as stills), reversed shots (small reversed copies), photos, cards |
| Dissolves | the tail of the outgoing shot, fading out over the next one (how a cross dissolve is made here) |
| Layer 2, 3, ... | picture layers: split screens, picture-in-picture, with their position, size and crop |
| Overlays 5-9 | every caption, title, sticker, frame and transparent animation, with its fades |
| Subtitles | only with `subtitles="text"`: spoken-line subtitles as CapCut text the user can retype |
| Music, Original audio, Sound effects, Narrator | the mixed stems, one per track, so levels can still be changed |

Looks are applied to each shot as a LUT (CapCut reads the `.cube` file from its path). Push-ins,
fades, dips and dissolves are keyframes, so the user can see and change them.

What is **not** carried over, and gets a `NOTE` line in the output: blend modes (`cm=`). What
changes shape: a dissolve from a shot with no spare frames after its end becomes a dip to black;
with `subtitles="text"` the subtitles use CapCut's default font instead of the theme's design
(titles and stickers keep the theme's look either way).

What CapCut's own library offers (effects, filters, transitions, text templates, stickers, auto
captions, its music) cannot be put in from outside: those are downloaded per account inside the
app. The project is fully editable, so the user adds them by hand. Say so in your report rather
than promising them.

## Where the media goes, and why

CapCut is sandboxed: it can read its own data and the user's **Movies** folder, and nothing else
unless the user picks a file by hand. So every file the project uses (the clips it needs, graphics,
stems, looks, freeze stills) is placed in `~/Movies/vlogkit/<video>/`. On the same disk these are
copy-on-write clones that take no extra space; from another disk they are real copies, and the
output says how many megabytes. The user's originals are never touched. Footage that already lives
under `~/Movies` is used where it is.

To remove a build completely: delete the project in CapCut and delete its folder in
`~/Movies/vlogkit/`. Do that only when the user asks.

## Checking it

There is no way to pull frames out of CapCut. Choose by what you have:

- **Computer-use tools available** (and the user is fine with you driving the app): ask for
  access to CapCut, open the project from the home screen, click along the time ruler and look at
  the preview at a title, each kind of caption, a look, a layer, a dissolve and the last second.
  The arrow keys step one frame. Clicks near a cut snap to it.
- **Otherwise**: tell the user the project is on CapCut's home screen and what to look at.
- Either way, `capcut_inspect(name)` shows what is in a project as CapCut last saved it: use it
  after the user says they changed something.

## Exporting

Someone has to press Export in CapCut (top right), at the project's own resolution and frame rate
(`capcut_build` prints them) and H.264; another frame rate makes `render_verify`'s frame count wrong. You may
press it with computer-use tools if the user agrees. Two things to expect:

- CapCut may answer with a sign-in or an upgrade screen ("Unlimited export" was a Pro feature on
  an install that was not signed in). Never sign in, start a trial or buy anything for the user:
  go back, and tell them what the screen said. Signing in or exporting is theirs to do.
- CapCut asks where to save. Suggest the footage folder's `export/`.

When there is a file: `render_verify(folder, path=<file>)`. It checks the frame count, loudness,
that the sound matches the intended mix, and voices against music, exactly as for Resolve. If the
user changed the edit inside CapCut first, a lower sound match is expected: say what differs
instead of calling it a fault.

A video nobody exported is not finished. If the export is waiting on the user, say exactly that in
the final report: the project is built and checked on screen, the file does not exist yet.

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| The project is not on CapCut's home screen | CapCut's project folder was not found, or CapCut keeps projects elsewhere | `capcut_status`; open CapCut once; set `VLOGKIT_CAPCUT_DRAFTS` to its project folder |
| CapCut opens the project with "Couldn't find some media" / "File not accessible" | The media is outside the Movies folder (`VLOGKIT_CAPCUT_MEDIA` points elsewhere), or the folder in `~/Movies/vlogkit` was deleted | Build again with the default media folder; or the user clicks "Link media" and picks the folder once |
| Everything is in place but shifted in time, captions fade at the wrong moment | A newer CapCut changed its project format | Compare with a project made in the app (`capcut_inspect`), tell the user, and use Resolve for this video |
| The project file "is not plain JSON" | A CapCut version that encrypts its projects | This route is closed on that version: use Resolve |
| A split screen or picture-in-picture sits slightly differently than in Resolve | Positions are converted from Resolve's units; unusual clip shapes with crops are approximated | Nudge it in CapCut, or change the numbers in the script and build again |
| A rebuild still shows an old caption | CapCut cached the old file | Rebuilds use new file names by themselves; if you edited a file by hand, run `edit_build` first |
