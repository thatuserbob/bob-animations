"""Act 1 timeline. Frames are 1-based at 30 fps. The street runs as one continuous take; flashes cover part of it."""

FPS = 30
STREET = [  # name, frames, flash slot (first frame of the animatic to hold there) or None
    ("1 Downtown", 120, None), ("2a Squeeze", 135, None), ("Flash 1", 18, 480), ("2b POV", 135, None), ("Flash 2", 24, 540),
    ("3 Giants", 90, None), ("Flash 3", 24, 580), ("5 Quit", 129, None), ("Flash 4", 72, 588), ("5b Jolt", 48, None)]
SPAN, _f = {}, 1
for _n, _d, _x in STREET:
    SPAN[_n] = (_f, _f + _d - 1)
    _f += _d
STREET_END = _f - 1
FLASHES = {n: x for n, _, x in STREET if x}
STOP, GO = 592, 768  # Bob stands still between these
PHONE_POV = (614, 675)  # inside the Quit beat we look through his eyes at the screen
TAPS = (628, 660, 666)  # balance shown, hidden, shown again
HORN = 750
assert STREET_END == 795

# Office flashbacks have frame numbers of their own: they open inside a thought bubble over the street (IN frames),
# fill the picture, and close back into the bubble (OUT frames; the last one bursts on the horn instead)
OFFICE = {"Flash 1": (1001, 1088), "Flash 2": (1101, 1190), "Flash 3": (1201, 1292), "Flash 4": (1401, 1520)}
OFFICE_IN, OFFICE_OUT = 10, {"Flash 1": 10, "Flash 2": 10, "Flash 3": 10, "Flash 4": 0}
