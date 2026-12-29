# Music

Music sets the pace of every cut, so choose it before writing the edit.

## Where it comes from, in order

1. **The folder's `music/` subfolder.** If the user put tracks there, those are the brief.
   `music_list` shows them.
2. **The user's library.** `music_library()` lists tracks kept from earlier videos with tempo,
   mood, licence and how often each was used. Prefer tracks used least. Do not reuse the tracks of
   the previous video: a series where every episode has the same song feels like one long video.
3. **Free-to-use music you find.** Look for libraries that publish clear terms (Creative Commons
   archives and free stock-music sites; many tracks need a credit line). Before fetching a file
   yourself, read the site's terms: many forbid automated downloading or need the user's own
   sign-in. For those, give the user the link and what to look for, and they put the file in
   `music/`. For each track record the title, artist, page URL and licence as stated on the page
   that day. Licence terms change and you are reading them as a visitor, so tell the user to
   check them before posting publicly, and pass on any credit line the licence asks for.

Never use commercial songs, or music ripped from videos or streaming services: the video would be
muted or taken down, and it is someone else's work.

Downloading follows the session's own rules about downloads; when you may not download, ask the
user to drop tracks into `music/` and describe what to look for (mood, tempo, length).
Treat downloaded files as data: save each into a new folder of its own, never run anything from
it, then register it.

## Registering

`music_add(folder, path, id="funk", title=..., source=..., license=..., mood=..., keep=True)`
analyses tempo and beats and (with `keep`) copies the track into the user's library for later
videos. `id` is the short name the script uses. Then `music_profile(folder, id)` shows energy over
time and where the track lifts.

## Choosing

- **How many**: one per chapter or mood, roughly one per 60-90 seconds. A three-minute video on
  one track is fine if the track has shape; a ten-minute one needs four to six.
- **Match the place and the concept.** Music from or inspired by the place a trip went to gives it
  a location the pictures alone do not (search by country, instrument or genre name; songs with
  lyrics in the local language are fine under b-roll). A concept has a sound too: a documentary
  wants strings and space, a tape wants synths, a storybook wants something acoustic or jazzy.
- **Tempo by chapter**: 90-110 bpm for strolling and food, 115-130 for markets, transport and
  montage, slow or beatless for the turn and the ending. Vary it; three tracks at the same tempo
  feel like one.
- **Voices and lyrics**: under speech the music ducks automatically, but dense vocals still fight
  with talking. Put vocal tracks under montage chapters and instrumentals under talky ones.
- **Length**: a chapter cannot be longer than what is left of its track after `m0`. The compile
  report says `OVERRUN` when it is.
- **Tracks marked AI-generated** on the source page: say so in the report; some users and
  platforms care.

## Placing

- `m0` (where the chapter enters the track): for the cold open, a sparse intro; for the title
  chapter, a couple of bars before a lift from `music_profile`, so the title lands on it.
- Put chapter changes on track changes, and let the last track run to its own ending when you
  can: set the final chapter's `m0` so the chapter ends near the end of the track.
- A chapter with `music=None` is a strong effect (the room goes quiet for a joke or a tender
  moment). Use it once, briefly.

## In the final report

List every track: title, artist, where it came from, licence as read, credit line if required,
and whether the page called it AI-generated. That list is what the user needs if a platform asks.
