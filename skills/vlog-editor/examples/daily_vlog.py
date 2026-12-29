# Example edit script: an ordinary day with the "pop" theme (cute captions, stickers, freeze gags).
# Clip ids, times and words are invented; replace them with what your footage really has.
from vlogkit.dsl import *

theme("pop")
coffees = 0


def coffee(e):                                   # a running gag: count every coffee
    global coffees; coffees += 1
    on(e, "num", big=str(coffees), en="coffees so far", role="title"); sfx("ding", at=e["r"] / FPS)


def stamp(ev, opts):                             # a time stamp on shots that ask for one: B(..., cap="8:05 AM")
    if opts.get("cap"):
        on(ev, "corner", text=opts["cap"], role=9)
HOOK["attach"] = stamp

# ---- cold open
CH("open", music="lofi", m0=6.0, look="home")
e = S("009", "i have a plan", "it's a bad plan")
subs(e, [(21.0, 22.4, "I have a plan."), (22.9, 24.6, "It's a bad plan.")], c="orange")
e = F("009", 24.9, n=4); on(e, "big", text="NOTED", small="spoiler: it was"); sfx("camera_shutter", at=e["r"] / FPS)
ova("white", e["r"], 4, fo=4)

# ---- title on the lift
CH("morning", music="lofi", m0=28.0, look="home")
e = B("001", 4, n=8, fx=("push",), cap="7:40 AM")
on(e, "title", en="A NORMAL TUESDAY", meta="nothing happens (mostly)", stops=["MORNING", "WORK", "DINNER"], stop=0, role="title")
sfx("whoosh_long", at=e["r"] / FPS - 0.3)
e = B("002", 10, n=4); coffee(e)
e = S("003", 3.2, 9.8); subs(e, [(3.4, 6.0, "Today I will be productive."), (6.6, 9.5, "After this.")])
for cid, t in [("004", 2), ("004", 14), ("005", 6)]:
    B(cid, t, n=2)
e = B("006", 20, n=6, x=4.0, cap="9:15 AM"); on(e, "tag", text="commute, the short version", x=1150, y=150); sfx("whoosh_short", at=e["r"] / FPS)

# ---- the middle: one real moment, shown properly
CH("work", music="bounce", m0=15.0, look="office")
e = B("010", 5, n=4, cap="10:02 AM"); coffee(e)
e = S("011", "did you see the email", "which email")
subs(e, [(40.1, 41.8, "Did you see the email?"), (42.3, 43.2, "Which email?")])
e = B("012", 8, n=4); LAY("011", 44.0, trk=2, **place((1200, 90, 620, 349)))     # the reaction, picture in picture
on(e, "tag", text="that email", x=1240, y=470, fs=40); sfx("pop", at=e["r"] / FPS)
d = VO("013", 12.0, 21.0)                                                           # explaining, over busy hands
B("014", 3, dur=d / 2); B("015", 9, dur=d / 2)
e = B("016", 6, n=4); coffee(e)

# ---- evening: slow down
CH("dinner", music="warm", m0=22.0, look="evening", snap=False)
e = B("020", 12, dur=5.0, x=0.5, fx=("dis",), cap="7:30 PM"); on(e, "tag", text="dinner (finally)", x=140, y=860)
P("p001", dur=1.6, fx=("push",)); P("p002", dur=1.6, fx=("push",)); P("p003", dur=1.6, fx=("push",))
e = S("021", 30.5, 36.0); subs(e, [(30.8, 33.0, "So how was the plan?"), (33.6, 35.6, "We don't talk about the plan.")], c="teal")
e = F("021", 36.2, n=4); on(e, "big", text=f"{coffees} coffees", small="final score", fs=170); sfx("sparkle", at=e["r"] / FPS)
C("card", dur=2.5, text="see you tomorrow", sub="same time, probably", fx=("dip",))
finish()
