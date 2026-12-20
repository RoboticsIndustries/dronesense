"""Run DroneSense on the real cheap hardware (ESP32 + RX5808 over USB).

  python live.py --list                    show serial ports
  python live.py --port /dev/cu.usbserial-0001
  python live.py --port ... --calibrate    20 s of quiet-room readings -> calibration.json
  python live.py --fake                    test without hardware (simulated serial lines)

One antenna means no direction: the threat list shows "?" for bearing.
"""
import argparse, json, math, os, sys, time
import numpy as np
from dronesense.sim import CH_NAMES, NOISE_FLOOR
from dronesense.detect import detect
from dronesense.track import Tracker, alert_pattern

CAL_FILE = "calibration.json"
N = len(CH_NAMES)

# RX5808 RSSI is roughly linear in dBm: about -90 dBm at the quiet floor up to
# about -35 dBm right next to a transmitter. Calibration sets the floor per channel.
DEFAULT_CAL = {"floor_adc": [600] * N, "adc_per_db": 22.0}


def load_cal():
    if os.path.exists(CAL_FILE):
        with open(CAL_FILE) as f:
            return json.load(f)
    return DEFAULT_CAL


def adc_to_dbm(adc, cal):
    floor = np.array(cal["floor_adc"], dtype=float)
    return NOISE_FLOOR + (np.array(adc, dtype=float) - floor) / cal["adc_per_db"]


def parse(line):
    parts = line.strip().split(",")
    if len(parts) != N + 2 or parts[0] != "S":
        return None
    try:
        return int(parts[1]), [int(x) for x in parts[2:]]
    except ValueError:
        return None


class FakeSerial:
    """Pretends to be the ESP32: one drone on R3 that flies in, plus noise."""
    def __init__(self):
        self.t0 = time.time(); self.rng = np.random.default_rng(1)
    def readline(self):
        time.sleep(0.3)
        t = time.time() - self.t0
        adc = 600 + self.rng.normal(0, 8, N)
        dist = max(1500 - 25 * t, 20)
        dbm = 25 + 2 - (20 * math.log10(dist / 1000) + 20 * math.log10(5732) + 32.44)
        adc[CH_NAMES.index("R3")] += (dbm - NOISE_FLOOR) * 22
        return ("S,%d," % (t * 1000) + ",".join(str(int(a)) for a in adc) + "\n").encode()
    def write(self, b):
        pass


def open_port(a):
    if a.fake:
        return FakeSerial()
    import serial
    return serial.Serial(a.port, 115200, timeout=3)


def calibrate(ser, seconds=20):
    print(f"Calibrating for {seconds} s. Keep drones and video transmitters OFF...")
    rows, t0 = [], time.time()
    while time.time() - t0 < seconds:
        p = parse(ser.readline().decode(errors="ignore"))
        if p:
            rows.append(p[1]); print(".", end="", flush=True)
    if not rows:
        sys.exit("\nNo data. Check the port and that the firmware is flashed.")
    floor = np.median(np.array(rows), axis=0).round().astype(int).tolist()
    cal = {"floor_adc": floor, "adc_per_db": DEFAULT_CAL["adc_per_db"]}
    with open(CAL_FILE, "w") as f:
        json.dump(cal, f)
    print(f"\nSaved {CAL_FILE} from {len(rows)} sweeps.")


def run(ser, thresh):
    cal, tracker, last_level = load_cal(), Tracker(timeout=4.0), -1
    levels = {"silent": 0, "single": 1, "double": 2, "RAPID": 3}
    print("Listening. Ctrl+C to stop.")
    while True:
        p = parse(ser.readline().decode(errors="ignore"))
        if not p:
            continue
        ms, adc = p
        reading = adc_to_dbm(adc, cal)[None, :]          # shape (1 antenna, 40 channels)
        tracks = tracker.update(ms / 1000, detect(reading, thresh_db=thresh))
        alert = alert_pattern(tracks)
        level = next(v for k, v in levels.items() if alert.startswith(k))
        if level != last_level:
            ser.write(f"A{level}\n".encode()); last_level = level
        os.system("clear" if os.name != "nt" else "cls")
        print(f"DroneSense live   t={ms/1000:6.1f}s   alert: {alert}\n")
        if not tracks:
            print("  no drones detected")
        for tr in tracks:
            print(f"  {tr.channel:<3} {tr.status:<11} threat {tr.threat:3d}  "
                  f"{tr.power:6.1f} dBm  ~{tr.range_m:5.0f} m  {tr.closing_db_s:+.2f} dB/s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--calibrate", action="store_true"); ap.add_argument("--fake", action="store_true")
    ap.add_argument("--thresh", type=float, default=10.0, help="dB above floor to count as a signal")
    a = ap.parse_args()
    if a.list:
        from serial.tools import list_ports
        for p in list_ports.comports():
            print(p.device, "-", p.description)
        sys.exit()
    if not (a.port or a.fake):
        sys.exit("Give --port (see --list) or --fake")
    ser = open_port(a)
    try:
        calibrate(ser) if a.calibrate else run(ser, a.thresh)
    except KeyboardInterrupt:
        ser.write(b"A0\n"); print("\nstopped")
