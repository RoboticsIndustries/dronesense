"""Simulated RF scene: drones flying around a wearer, seen by 4 directional antennas.

Everything here is fake input. Replace `Scene.measure()` with a real receiver
(RX5808 sweep or SDR FFT) later; the detector/tracker don't care where data comes from.
"""
import math
import numpy as np

# Common 5.8 GHz FPV video channels (MHz)
BANDS = {
    "A": [5865, 5845, 5825, 5805, 5785, 5765, 5745, 5725],
    "B": [5733, 5752, 5771, 5790, 5809, 5828, 5847, 5866],
    "E": [5705, 5685, 5665, 5645, 5885, 5905, 5925, 5945],
    "F": [5740, 5760, 5780, 5800, 5820, 5840, 5860, 5880],
    "R": [5658, 5695, 5732, 5769, 5806, 5843, 5880, 5917],
}
CHANNELS = sorted({f"{b}{i+1}": f for b, fs in BANDS.items() for i, f in enumerate(fs)}.items(),
                  key=lambda kv: kv[1])
CH_NAMES = [c for c, _ in CHANNELS]
CH_FREQ = np.array([f for _, f in CHANNELS], dtype=float)

NOISE_FLOOR = -95.0          # dBm
ANT_ANGLES = np.radians([0, 90, 180, 270])  # antenna boresights (0 = north, clockwise)


def fspl_db(dist_m, f_mhz):
    d_km = max(dist_m, 1.0) / 1000.0
    return 20 * math.log10(d_km) + 20 * math.log10(f_mhz) + 32.44


def antenna_gain_db(bearing, boresight):
    """Cardioid-ish patch pattern: +6 dBi forward, about -14 dB behind."""
    lin = 0.5 * (1 + math.cos(bearing - boresight))
    return 6 + 10 * math.log10(max(lin, 0.01))


class Drone:
    def __init__(self, name, kind, channel, pos, tx_dbm=25.0, speed=20.0, rng=None):
        self.name, self.kind, self.channel = name, kind, channel
        self.pos = np.array(pos, dtype=float)
        self.tx = tx_dbm
        self.speed = speed
        self.t = 0.0
        self.rng = rng or np.random.default_rng()
        self.center = self.pos.copy()
        self.alive = True

    def step(self, dt):
        self.t += dt
        if self.kind == "attack":                 # flies straight at the wearer
            d = np.linalg.norm(self.pos)
            if d < 5:
                self.alive = False
                return
            self.pos -= self.pos / d * self.speed * dt
        elif self.kind == "spotter":              # loiters in a slow circle
            r, w = 700.0, 0.04
            ang = math.atan2(self.center[0], self.center[1]) + w * self.t
            self.pos = np.array([r * math.sin(ang), r * math.cos(ang)])
        elif self.kind == "transit":              # crosses past at a distance
            self.pos += np.array([self.speed * dt, 0.0])
            if abs(self.pos[0]) > 3000:
                self.alive = False

    @property
    def dist(self):
        return float(np.linalg.norm(self.pos))

    @property
    def bearing(self):
        return math.atan2(self.pos[0], self.pos[1]) % (2 * math.pi)


class Scene:
    def __init__(self, drones, wifi_channels=("F4", "A5"), seed=0):
        self.drones = drones
        self.wifi = [CH_NAMES.index(c) for c in wifi_channels if c in CH_NAMES]
        self.rng = np.random.default_rng(seed)
        self.t = 0.0

    def step(self, dt):
        self.t += dt
        for d in self.drones:
            if d.alive:
                d.step(dt)

    def measure(self):
        """Return power in dBm, shape (n_antennas, n_channels)."""
        n_ch = len(CH_NAMES)
        lin = np.full((len(ANT_ANGLES), n_ch), 10 ** (NOISE_FLOOR / 10))
        for d in self.drones:
            if not d.alive:
                continue
            ci = CH_NAMES.index(d.channel)
            for a, bore in enumerate(ANT_ANGLES):
                for j in range(n_ch):         # a bit of spill into neighboring channels
                    df = abs(CH_FREQ[j] - CH_FREQ[ci])
                    if df > 30:
                        continue
                    spill = -20 * (df / 20) ** 2
                    p = d.tx - fspl_db(d.dist, CH_FREQ[ci]) + antenna_gain_db(d.bearing, bore) + spill
                    p += self.rng.normal(0, 1.5)          # fading
                    lin[a, j] += 10 ** (p / 10)
        for ci in self.wifi:                      # broadband Wi-Fi: wide, flat, omni
            for j in range(n_ch):
                if abs(CH_FREQ[j] - CH_FREQ[ci]) <= 20:
                    lin[:, j] += 10 ** ((-82 + self.rng.normal(0, 1)) / 10)
        return 10 * np.log10(lin)


def demo_scene(seed=0):
    rng = np.random.default_rng(seed)
    drones = [
        Drone("attack-1", "attack", "R3", (1500, 1400), speed=22, rng=rng),
        Drone("spotter", "spotter", "E2", (0, 700), rng=rng),
        Drone("attack-2", "attack", "B7", (-2600, 900), speed=28, rng=rng),
        Drone("transit", "transit", "R7", (-2500, -1200), speed=15, rng=rng),
    ]
    return Scene(drones, seed=seed)
