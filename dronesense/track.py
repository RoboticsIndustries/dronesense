"""Keep one track per drone over time and rank them by threat."""
from collections import deque
from dataclasses import dataclass, field
import math
import numpy as np
from .sim import CH_NAMES, CH_FREQ


@dataclass
class Track:
    channel: str
    first_seen: float
    history: deque = field(default_factory=lambda: deque(maxlen=40))  # (t, power, bearing, range)
    last_seen: float = 0.0

    def update(self, t, det):
        self.history.append((t, det.power, det.bearing, det.range_m))
        self.last_seen = t

    @property
    def power(self):
        return float(np.mean([h[1] for h in list(self.history)[-3:]]))

    @property
    def range_m(self):
        return float(np.median([h[3] for h in list(self.history)[-5:]]))

    @property
    def bearing(self):
        b = [h[2] for h in list(self.history)[-5:] if h[2] is not None]
        if not b:
            return None
        return math.atan2(np.mean(np.sin(b)), np.mean(np.cos(b))) % (2 * math.pi)

    @property
    def closing_db_s(self):
        """Slope of signal strength in dB per second (positive = getting closer)."""
        h = list(self.history)
        if len(h) < 5:
            return 0.0
        t = np.array([x[0] for x in h]); p = np.array([x[1] for x in h])
        return float(np.polyfit(t - t[0], p, 1)[0])

    @property
    def status(self):
        c, r = self.closing_db_s, self.range_m
        if c > 0.6 and r < 400:
            return "DIVING"
        if c > 0.12:
            return "APPROACHING"
        if abs(c) <= 0.12:
            return "LOITERING"
        return "LEAVING"

    @property
    def threat(self):
        """0-100 score: close + closing fast = high."""
        closeness = max(0.0, 1 - self.range_m / 2500)
        closing = min(max(self.closing_db_s, 0) / 1.5, 1)
        return round(100 * (0.5 * closeness + 0.5 * closing))


class Tracker:
    def __init__(self, timeout=2.0):
        self.tracks = {}
        self.timeout = timeout

    def update(self, t, detections):
        for d in detections:
            f = CH_FREQ[CH_NAMES.index(d.channel)]
            # same drone if within 12 MHz of an existing track (names can flip R3 <-> B1)
            tr = next((x for c, x in self.tracks.items()
                       if abs(CH_FREQ[CH_NAMES.index(c)] - f) <= 12), None)
            if tr is None:
                tr = self.tracks[d.channel] = Track(d.channel, first_seen=t)
            tr.update(t, d)
        for ch in [c for c, tr in self.tracks.items() if t - tr.last_seen > self.timeout]:
            del self.tracks[ch]
        return self.ranked()

    def ranked(self):
        return sorted(self.tracks.values(), key=lambda tr: tr.threat, reverse=True)


def alert_pattern(tracks):
    """What the vibration motor would do."""
    if not tracks:
        return "silent"
    top = tracks[0]
    if top.status == "DIVING":
        return "RAPID PULSE (take cover)"
    if top.status == "APPROACHING":
        return "double buzz every 2 s"
    return "single long buzz (drone nearby)"
