// DroneSense cheap version: ESP32 + RX5808 (SPI mode), receive-only.
// Sweeps 40 FPV video channels, prints one line per sweep over USB serial:
//   S,<millis>,<rssi ch0>,...,<rssi ch39>
// The Mac sends back an alert level: "A0".."A3"  ->  vibration pattern.
//
// Wiring (see hardware/CHEAP_BUILD.md):
//   RX5808 CH1 (DATA)   -> GPIO 23
//   RX5808 CH2 (SELECT) -> GPIO 5
//   RX5808 CH3 (CLOCK)  -> GPIO 18
//   RX5808 RSSI         -> GPIO 34 (ADC)
//   RX5808 5V / GND     -> 5V (VIN) / GND
//   Vibration motor     -> GPIO 25 through an NPN transistor (with flyback diode)

const int PIN_DATA = 23, PIN_SEL = 5, PIN_CLK = 18, PIN_RSSI = 34, PIN_MOTOR = 25;
const int SETTLE_MS = 30;   // RX5808 needs ~25-35 ms after tuning before RSSI is valid

// Same order and count (40) as dronesense/sim.py CHANNELS, sorted by frequency
const uint16_t FREQS[] = {
  5645, 5658, 5665, 5685, 5695, 5705, 5725, 5732, 5733, 5740,
  5745, 5752, 5760, 5765, 5769, 5771, 5780, 5785, 5790, 5800,
  5805, 5806, 5809, 5820, 5825, 5828, 5840, 5843, 5845, 5847,
  5860, 5865, 5866, 5880, 5880, 5885, 5905, 5917, 5925, 5945   // 5880 is both F8 and R7
};
const int N_CH = sizeof(FREQS) / sizeof(FREQS[0]);

int alertLevel = 0;

void sendBit(bool b) {
  digitalWrite(PIN_DATA, b); delayMicroseconds(1);
  digitalWrite(PIN_CLK, HIGH); delayMicroseconds(1);
  digitalWrite(PIN_CLK, LOW);  delayMicroseconds(1);
}

void writeReg(uint8_t addr, uint32_t data) {
  digitalWrite(PIN_SEL, LOW); delayMicroseconds(1);
  for (int i = 0; i < 4; i++) sendBit(addr >> i & 1);   // address, LSB first
  sendBit(1);                                            // write
  for (int i = 0; i < 20; i++) sendBit(data >> i & 1);   // data, LSB first
  digitalWrite(PIN_SEL, HIGH); delayMicroseconds(1);
}

void tune(uint16_t mhz) {
  uint16_t tf = (mhz - 479) / 2;
  uint32_t reg = ((uint32_t)(tf / 32) << 7) | (tf % 32);
  writeReg(0x1, reg);
}

int readRssi() {
  long sum = 0;
  for (int i = 0; i < 8; i++) sum += analogRead(PIN_RSSI);
  return sum / 8;
}

void motorTick() {
  // called often; makes a pattern from alertLevel without blocking the sweep
  unsigned long t = millis() % 2000;
  bool on = false;
  if (alertLevel == 1) on = t < 400;                       // long buzz
  if (alertLevel == 2) on = t < 150 || (t > 300 && t < 450); // double buzz
  if (alertLevel == 3) on = (t / 100) % 2 == 0;            // rapid pulse
  digitalWrite(PIN_MOTOR, on);
}

void readHost() {
  while (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    if (s.length() >= 2 && s[0] == 'A') alertLevel = constrain(s.substring(1).toInt(), 0, 3);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_DATA, OUTPUT); pinMode(PIN_SEL, OUTPUT); pinMode(PIN_CLK, OUTPUT);
  pinMode(PIN_MOTOR, OUTPUT);
  digitalWrite(PIN_SEL, HIGH);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_RSSI, ADC_11db);  // RSSI swings ~0.5-1.5 V
  // boot buzz so you know it's alive
  digitalWrite(PIN_MOTOR, HIGH); delay(200); digitalWrite(PIN_MOTOR, LOW);
}

void loop() {
  Serial.print("S,"); Serial.print(millis());
  for (int i = 0; i < N_CH; i++) {
    tune(FREQS[i]);
    unsigned long t0 = millis();
    while (millis() - t0 < SETTLE_MS) { motorTick(); readHost(); }
    Serial.print(','); Serial.print(readRssi());
  }
  Serial.println();
}
