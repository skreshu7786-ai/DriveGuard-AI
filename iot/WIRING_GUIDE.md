# ESP32 + MPU6050 + NEO-6M GPS Hardware Wiring Guide

> **Safety Notice:** Always disconnect power before changing wiring. Bench-test with a USB power bank before mounting inside a vehicle enclosure. Do NOT power an entire vehicle system directly from 12V without an automotive-rated buck converter (5V / 2A with TVS surge protection).

## Bill of Materials
| Component | Quantity | Notes |
|-----------|----------|-------|
| ESP32 DevKit V1 (30 or 38 pin) | 1 | Wi-Fi + dual UART + I2C |
| MPU6050 6-axis IMU breakout (GY-521) | 1 | 3.3V logic, I2C addr `0x68` (AD0->GND) |
| u-blox NEO-6M GPS module + ceramic antenna | 1 | UART 9600 baud, needs outdoor sky view |
| Active Piezo Buzzer (3.3V) | 1 | Optional cabin alert |
| 5V Automotive Buck Converter + Fuse | 1 | Vehicle deployment only |
| Jumper wires & breadboard / enclosure | 1 set | Vibration-damped mounting recommended |

## Pin Connections

### 1. MPU6050 (I2C) → ESP32
| MPU6050 Pin | ESP32 Pin | Purpose |
|-------------|-----------|---------|
| VCC | `3V3` | 3.3V power |
| GND | `GND` | Common ground |
| SCL | `GPIO 22` | I2C Clock |
| SDA | `GPIO 21` | I2C Data |
| AD0 | `GND` | Fixes I2C address at `0x68` |

### 2. NEO-6M GPS (UART2) → ESP32
| NEO-6M Pin | ESP32 Pin | Purpose |
|------------|-----------|---------|
| VCC | `3V3` (or `VIN/5V` if board includes 3.3V regulator) | Check module silkscreen |
| GND | `GND` | Common ground |
| TX | `GPIO 16 (RX2)` | NMEA stream from GPS to ESP32 |
| RX | `GPIO 17 (TX2)` | Config commands from ESP32 to GPS |

### 3. Optional Cabin Buzzer & LED
- Status LED: built-in `GPIO 2`
- Buzzer (+): `GPIO 25`, Buzzer (-): `GND`

## Sensor Range & Mounting Notes
1. Configure MPU6050 accelerometer to `±16g` (lower ranges clip during real collisions!).
2. Mount rigidly to the vehicle chassis or dashboard bracket; loose adhesive creates false vibration spikes.
3. Obtain a vehicle's `X-Device-Key` via Admin / Vehicles → Rotate Device Key and place it in `driveguard_esp32.ino`.
4. Note on HTTPS: For internet deployment, use `WiFiClientSecure` + TLS endpoint behind Nginx/reverse proxy so device keys are never sent in plaintext HTTP.

## Testing Without Physical Hardware
Use the built-in IoT Telemetry Simulator page in the web dashboard, or run:
```bash
python iot/hardware_simulator.py --crash-at 4 --count 8
```
All simulated packets carry `"is_simulated": true` and are visibly labeled throughout the database and UI.
