"""Turn a raw (antennas x channels) power reading into a list of detections."""
import math
from dataclasses import dataclass
import numpy as np
from .sim import CH_NAMES, CH_FREQ, ANT_ANGLES, NOISE_FLOOR

THRESH_DB = 12.0      # how far above the noise floor counts as a signal
TX_ASSUMED = 25.0     # typical FPV video power, used for a rough range guess


@dataclass
class Detection:
    channel: str
    power: float      # dBm, strongest antenna
    bearing: float    # radians, 0 = north (None with a single antenna)
    range_m: float    # rough guess from power


def bearing_from_antennas(col_dbm):
    """Weighted vector sum of antenna directions by received power."""
    if len(col_dbm) < 3:
        return None          # one antenna can't tell direction
    lin = 10 ** (col_dbm / 10)
    x = float(np.sum(lin * np.sin(ANT_ANGLES)))
    y = float(np.sum(lin * np.cos(ANT_ANGLES)))
    return math.atan2(x, y) % (2 * math.pi)


def rough_range(power_dbm, f_mhz):
    loss = TX_ASSUMED + 6 - power_dbm          # +6 dBi antenna gain
    d_km = 10 ** ((loss - 20 * math.log10(f_mhz) - 32.44) / 20)
    return d_km * 1000


def detect(reading, thresh_db=THRESH_DB):
    best = reading.max(axis=0)
    floor = max(np.percentile(best, 20), NOISE_FLOOR)
    out = []
    for j in range(len(CH_NAMES)):
        p = best[j]
        if p < floor + thresh_db:
            continue
        # must be a local peak, otherwise it's spill from a neighboring channel
        nb = [k for k in range(len(CH_NAMES)) if k != j and abs(CH_FREQ[k] - CH_FREQ[j]) <= 25]
        if any(best[k] > p for k in nb):
            continue
        # Wi-Fi is wide and flat and the same on every antenna; FPV video is narrow
        wide = sum(1 for k in nb if best[k] > p - 4) >= 2
        flat = reading.shape[0] == 1 or reading[:, j].max() - reading[:, j].min() < 3
        if wide and flat:
            continue
        out.append(Detection(CH_NAMES[j], float(p), bearing_from_antennas(reading[:, j]),
                             rough_range(p, CH_FREQ[j])))
    # Channels from different bands can sit only a few MHz apart (R3 5732 vs B1 5733),
    # so one drone lights up several names. Keep the strongest within 12 MHz.
    out.sort(key=lambda d: d.power, reverse=True)
    kept = []
    for d in out:
        f = CH_FREQ[CH_NAMES.index(d.channel)]
        if all(abs(f - CH_FREQ[CH_NAMES.index(k.channel)]) > 12 for k in kept):
            kept.append(d)
    return kept
