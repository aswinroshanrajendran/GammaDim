"""
Print the gamma ramp Windows currently reports for every display.

Screenshots can't show gamma changes (they are applied after the image is
captured), so this is how to confirm the dim really is in effect.

Run:  python tools/check_gamma.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gamma  # noqa: E402

for name in gamma.list_displays():
    ramp = gamma.read_ramp(name)
    if ramp is None:
        print(f"{name}: could not read gamma ramp")
        continue
    r, g, b = gamma.ramp_brightness(ramp)
    print(f"{name}: red {r}%  green {g}%  blue {b}%   (mid-grey entry 128 -> R={ramp[0][128]} G={ramp[1][128]} B={ramp[2][128]})")
