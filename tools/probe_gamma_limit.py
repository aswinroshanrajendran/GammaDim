"""
Probe how dark Windows lets SetDeviceGammaRamp go on each display.

For each level (100% .. 5%) it tries to apply a linear dim ramp, records whether
Windows accepted it, and reads the ramp back to confirm. The original ramp is
ALWAYS restored at the end (try/finally), even if something fails.
Your screen will flash darker for about a second.

Run:  python tools/probe_gamma_limit.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gamma  # noqa: E402


def main():
    for name in gamma.list_displays():
        original = gamma.read_ramp(name)
        print(name)
        try:
            for pct in (100, 80, 60, 50, 45, 40, 35, 30, 25, 20, 15, 10, 5):
                ok = gamma.set_ramp(name, gamma.build_ramp((pct / 100,) * 3))
                back = gamma.read_ramp(name)
                print(f"  {pct:3d}%  accepted={ok!s:5}  read-back brightness={gamma.ramp_brightness(back)[0]}%")
        finally:
            if original is not None:
                gamma.set_ramp(name, original)
            print("  restored original ramp")


if __name__ == "__main__":
    main()
