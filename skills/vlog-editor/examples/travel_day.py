# Example edit script: a travel day told with the "signage" theme (airport and station wayfinding).
# Clip ids, times and words are invented; replace them with what your footage really has.
# Music ids are whatever you registered with music_add; looks are whatever you made with looks_make.
from vlogkit.dsl import *

STOPS = ["HOME", "STATION", "AIRPORT", "IN THE AIR", "ARRIVALS", "HOTEL"]
theme("signage", stops=STOPS)


def say(e, lines, **kw):                   # subtitles as yellow signs; this theme likes CAPITALS
    return subs(e, [(a, b, t.upper()) for a, b, t in lines], kind="sign", icon="talk", **kw)


def leg(i, **fields):                      # a boarding pass over the first shot of each chapter
    def card(e):
        on(e, "chap", start=0.3, end=3.6, role="title", frm=STOPS[i - 1], to=STOPS[i], at=i,
           ticket=f"DAY 1 - LEG {i} OF {len(STOPS) - 1}", **fields)
        sfx("flapshort", at=e["r"] / FPS + 0.3)
    return card


# ---- cold open: the best line of the day, then the departure board flips in
CH("open", music="groove", m0=4.0, look="day")
e = S("014", "are we going to miss it", "run")
say(e, [(52.1, 53.8, "Are we going to miss it?"), (54.0, 54.9, "Run!")])
e = F("014", 55.2, n=2); on(e, "stamp", big="DELAYED", top="MORNING REPORT", bottom="AS USUAL", at=[1300, 620]); sfx("stamp", at=e["r"] / FPS)
board = anim("opening", "board", title="DEPARTURES", clock="06:40", sub="TODAY",
             rows=[["06:40", "STATION", "ON FOOT", "LATE", "red"], ["08:15", "AIRPORT", "TRAIN", "ON TIME", "green"],
                   ["11:30", "SOMEWHERE WARM", "GATE 23", "BOARDING", "yellow"]])
M(board); sfx("flaps", dt=-board["dur"] + 0.3)

# ---- leg 1: home to the station
CH("station", music="groove", m0=31.0, look="day")
e = B("001", 6, n=8, fx=("push",)); leg(1, fields=[["DEPARTS", "06:40"], ["MOOD", "SLEEPY"]])(e)
on(e, "title", start=4.0, big="TRAVEL DAY", line="ALL GATES", under="BRING SNACKS", role=9)
e = S("003", 12.4, 19.0)
say(e, [(12.5, 15.0, "I packed everything last night."), (15.4, 18.8, "I did not pack everything last night.")])
for cid, t in [("004", 3), ("005", 14), ("005", 31), ("006", 8)]:
    B(cid, t, n=2)
e = B("007", 20, n=8, x=6.0); on(e, "note", text="18 MINUTES LATER", icon="info"); sfx("whoosh", at=e["r"] / FPS)

# ---- leg 2: the airport
CH("airport", music="lounge", m0=12.5, look="indoor")
e = B("010", 5, n=6); leg(2, fields=[["TERMINAL", "2"], ["SNACKS", "3"]])(e)
e = B("011", 9, n=4, look="xray")                          # the bag-scanner gag
on(e, "scan", head="CABIN BAGGAGE", labels=[[620, 420, "SNACKS"], [1180, 560, "MORE SNACKS"]]); sfx("beep", at=e["r"] / FPS)
e = S("012", "gate changed")
say(e, [(33.0, 35.2, "They changed the gate.")])
on(e, "pa", text="PASSENGERS ARE REMINDED THAT THE GATE IS, AS ALWAYS, THE FAR ONE", role="title"); sfx("chime", at=e["r"] / FPS)
d = VO("013", 40.0, 51.5)                                  # a story told over walking shots
B("015", 3, dur=d * 0.35); B("016", 12, dur=d * 0.35); B("017", 2, dur=d * 0.3)

# ---- leg 3: in the air (the quiet turn: slow, no cuts on the beat)
CH("air", music="clouds", m0=20.0, look="day", snap=False)
e = B("020", 30, dur=7.0, x=0.5, fx=("dis",)); leg(3)(e)
e = B("021", 10, dur=5.0)
on(e, "zones", clocks=[["HOME", "13:05", "yellow"], ["HERE", "12:05", "green"]], foot="ONE HOUR YOUNGER", role="title")
P("p001", dur=2.0, fx=("push",)); P("p002", dur=2.0, fx=("push",)); sfx("camera_shutter", dt=-4.0); sfx("camera_shutter", dt=-2.0)

# ---- legs 4 and 5: arriving
CH("arrive", music="city", m0=18.0, look="night")
e = B("030", 4, n=8); leg(4)(e)
e = S("031", 5.0, 9.6); say(e, [(5.2, 7.4, "Why is everyone walking so fast?")])
for cid, t in [("032", 6), ("033", 2), ("034", 15), ("035", 9)]:
    B(cid, t, n=4)
e = B("036", 12, n=8, fx=("push",)); leg(5, fields=[["CHECK-IN", "21:40"], ["STATUS", "HORIZONTAL"]])(e)

# ---- ending: the same board, now arrivals
end = anim("closing", "board_end", title="DEPARTURES", title_final="ARRIVALS", clock="21:40",
           rows=[["06:40", "STATION", "ON FOOT", "LATE", "red"], ["08:15", "AIRPORT", "TRAIN", "ON TIME", "green"],
                 ["11:30", "SOMEWHERE WARM", "GATE 23", "BOARDING", "yellow"]],
           final=[["MADE IT", "green"], ["MADE IT", "green"], ["ARRIVED", "green"]], big=["THANK YOU FOR", "FLYING WITH US"])
M(end, fx=("dip",)); sfx("flaps", dt=-end["dur"] + end["flip_at"])
finish()
