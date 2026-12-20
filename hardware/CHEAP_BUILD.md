# Cheap build (~$35)

One receiver, one antenna, one vibration motor, powered and read over USB from your laptop. It detects and tracks several analog 5.8 GHz FPV drones at once (one per channel) and buzzes when one closes in. It **can't tell direction**, since that needs the 4-antenna version.

Receive-only. Nothing here transmits.

## Parts

| Part | Notes | ~Cost |
|---|---|---|
| ESP32 dev board (ESP32-WROOM-32, 30/38-pin) | any with GPIO 34 | $8 |
| RX5808 5.8 GHz receiver module, **SPI mode** | buy one sold as "SPI mod" / "SPI enabled"; otherwise you must move one resistor (search "RX5808 SPI mod") | $12 |
| 5.8 GHz antenna, SMA or u.FL to match the module | RHCP cloverleaf or a simple dipole | $6 |
| Coin vibration motor (3 V) | | $2 |
| 2N2222 or PN2222 NPN transistor, 1 kΩ resistor, 1N4148 diode | motor driver | $1 |
| Breadboard + jumper wires | | $5 |
| Micro-USB / USB-C cable for the ESP32 | probably already have one | $0 |
| **Total** | | **~$34** |

## Wiring

```
RX5808          ESP32
------          -----
5V        ->    VIN (5V)
GND       ->    GND
CH1 (DATA)->    GPIO 23
CH2 (SEL) ->    GPIO 5
CH3 (CLK) ->    GPIO 18
RSSI      ->    GPIO 34

Vibration motor
GPIO 25 -> 1kΩ -> NPN base
NPN emitter -> GND
NPN collector -> motor (-)
motor (+) -> 3V3
1N4148 across the motor (stripe toward 3V3)
```

Always connect the antenna **before** powering the RX5808.

## Flash the firmware

1. Install the Arduino IDE, then add ESP32 boards (Boards Manager → "esp32" by Espressif).
2. Open `firmware/dronesense_esp32/dronesense_esp32.ino`.
3. Board: "ESP32 Dev Module". Pick the port, then click Upload.
4. Open Serial Monitor at 115200 baud. You should see `S,<time>,<40 numbers>` about once every 1.2 s, and the motor buzzes once at boot.

## Run it on your Mac

```bash
pip3 install -r requirements.txt
python3 live.py --list                          # find the port, e.g. /dev/cu.usbserial-0001
python3 live.py --port /dev/cu.usbserial-0001 --calibrate   # drones OFF, 20 s
python3 live.py --port /dev/cu.usbserial-0001
python3 live.py --fake                          # try it with no hardware
```

## Testing with a real drone

Use a cheap analog FPV whoop or any 5.8 GHz video transmitter on a known channel (e.g. R3). Power it on across the room and walk it closer: its channel should appear, and status should move to APPROACHING / DIVING with the motor pattern changing. Test on your own transmitter only, at its normal power.

## Known limits of this version

- **No direction:** one antenna only. The full build uses 4.
- **Slow sweep:** ~1.2 s to cover 40 channels (each needs ~30 ms to settle). Fine for testing; the full build uses more receivers in parallel.
- **Analog video only:** digital systems (DJI O3/O4, Walksnail, HDZero) need an SDR.
- **Rough range:** the distance number assumes 25 dBm transmit power, so treat it as a trend, not a measurement.
- **Calibration:** `adc_per_db` in `calibration.json` is a starting guess (22 ADC counts per dB). For better numbers, record RSSI at two known distances from your transmitter and adjust it.
