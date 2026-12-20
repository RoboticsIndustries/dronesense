# DroneSense: software prototype

A software-only prototype of a passive, wearable FPV-drone detector. It simulates several drones flying around a soldier, then detects, separates, tracks and ranks them by threat, the way the real device would.

Receive-only by design. No jamming or transmitting.

## Run it

```bash
pip install -r requirements.txt
python run.py                       # live radar window
python run.py --text                # threat list in the terminal
python run.py --text --fast         # same, no waiting
python run.py --seed 3 --seconds 60 # different random run
```

![radar](screenshot.png)

## How it works

| File | Job |
|---|---|
| `dronesense/sim.py` | Fake RF scene: 40 FPV video channels (bands A/B/E/F/R), 4 directional antennas, path loss, fading, Wi-Fi interference, and drones that attack, loiter or pass by |
| `dronesense/detect.py` | Finds signals above the noise floor, rejects channel spill and Wi-Fi, merges channels that sit a few MHz apart, estimates bearing (4-antenna power comparison) and rough range |
| `dronesense/track.py` | One track per drone, signal-strength slope (dB/s) for closing speed, status (DIVING / APPROACHING / LOITERING / LEAVING), 0–100 threat score, vibration alert pattern |
| `run.py` | Terminal output or a live polar "radar" with a threat list |

The demo scene has two attack drones (R3, B7), a loitering spotter (E2) and a drone passing at a distance (R7).

## Swapping in real hardware later

Only `Scene.measure()` is fake. It returns a `(4 antennas × 40 channels)` array of power in dBm. Replace it with:
- **4× RX5808** swept by an ESP32 (read the RSSI pin per channel), or
- **an SDR** (HackRF / ADALM-Pluto) with an FFT over 5.6–5.95 GHz.

The detector and tracker stay the same.

## Next steps

- [ ] Acoustic module: classify drone propeller sound from the laptop mic (for fiber-optic drones)
- [ ] Kalman filter for smoother bearing and range
- [ ] Digital-video fingerprinting (DJI O3/O4, Walksnail) with a small ML classifier
- [ ] Multi-wearer mesh: share bearings and triangulate drone positions
- [ ] Test on public recorded drone RF datasets
