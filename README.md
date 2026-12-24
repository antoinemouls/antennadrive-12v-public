# AntennaDrive 12V

AntennaDrive 12V is a replacement controller for powered antennas with a **reversible two-wire 12 V motor**, such as the Toyota Celica T20 antenna. The project includes the R6 PCB fabrication files, ATtiny85 firmware, a firmware generator, and a printable enclosure.

AI assisted development of the firmware generator and writing of the documentation.

## How it works

1. The car radio sends the **ANT** signal. The controller extends the antenna when ANT is active and retracts it when ANT goes low. The **permanent +12 V supply** lets retraction finish after the radio turns off.
2. The **ATtiny85** energizes one relay at a time to reverse motor polarity. Both relays stay off for **500 ms** before changing direction.
3. At the end of travel, motor current rises. By default, the controller stops at a nominal **5 A** after filtering, or after **8 s** if the end of travel goes undetected.

The controller requires a **permanent +12 V supply**, an ANT signal active at +12 V, and two motor wires isolated from the housing. The antenna must reverse direction when motor polarity reverses and draw more current at the end of travel. For other antennas, verify the signal, wiring, and motor direction on the bench. Measure startup, running, and end-of-travel current and the travel time before adjusting the thresholds or timeouts.

## Project files

| To… | Use… |
| --- | --- |
| Order the R6 PCB | [Gerber and drill ZIP](Gerbers_R6_Cu70um.zip) |
| Order components | [Parts list](#parts-list) and [CSV bill of materials](Nomenclature_achats_R6.csv) |
| Program the ATtiny85 or run a bench test | [Ready-to-flash HEX files](#ready-to-flash-hex-files) and [programming guide](#program-and-test-the-controller) |
| Generate custom firmware | [Windows and Linux generator](#generate-custom-firmware) |
| Print or edit the enclosure | [3MF and STEP files](#printable-enclosure) |

## PCB fabrication and assembly

Send the [Gerber and drill ZIP](Gerbers_R6_Cu70um.zip) as supplied to the PCB manufacturer. Order a **73.5 × 74.5 mm**, **1.6 mm** thick, two-layer FR-4 board with **70 µm (2 oz) of copper per side**. There are four non-plated 3.2 mm holes for M3 screws, spaced **66.5 × 67.5 mm** center to center.

Solder the DIP8 socket with the ATtiny85 removed. Leave **1–2 mm** between the PCB and the underside of **R8 and R10**. Check the polarity of D1–D4, C2, and C5. The cathodes of D2, D3, and D4 connect to +12 V.

## Parts list

Quantities are for one board.

| Reference | Qty. | Part | Order reference |
| --- | ---: | --- | --- |
| U1 | 1 | 5 V regulator, TO-92 | TI LM2936Z-5.0/NOPB |
| U2 | 1 | DIP8 microcontroller | Microchip ATtiny85-20PU |
| U2 socket | 1 | DIP8 socket, 7.62 mm row spacing | TE 1-2199298-2 |
| Q1, Q2 | 2 | BC337-40 NPN transistor | Diotec BC337-40-DIO |
| K1, K2 | 2 | 12 V changeover relay | Hongfa HFKW/012-1ZW |
| D1, D2, D3 | 3 | Rectifier diode | Diotec 1N4007-DIO |
| D4 | 1 | Unidirectional TVS diode | Diotec 1.5KE24A-DIO |
| C1, C3, C4, C6, C7 | 5 | 100 nF ceramic, 2.5 mm lead spacing | Vishay K104K10X7RF5UL2 |
| C2 | 1 | 22 µF / 25 V electrolytic, 2 mm lead spacing | Panasonic EEAFC1E220 |
| C5 | 1 | 1,000 µF / 35 V electrolytic, 5 mm lead spacing | Panasonic EEUFR1V102 |
| R1 | 1 | 10 kΩ | Yageo MF0207FTE-10K |
| R2, R6, R7 | 3 | 100 kΩ | Vishay MBB02070C1003FCT00 or Yageo MF0207FTE-100K |
| R3 | 1 | 47 kΩ | Vishay MBB02070C4702FCT00 or Yageo MF0207FTE-47K |
| R4, R5, R9 | 3 | 1 kΩ | Yageo MF0207FTE-1K |
| R8, R10 | 2 | 0.1 Ω / 5 W / ±5%, parallel shunts (50 mΩ nominal) | Royalohm AX5W-0R1 / PRW05WJW10KB00 |
| F1 | 1 | 1 A automotive fuse | MTA UNIVAL AMF-1A |
| F1 holder | 1 | Standard ATO fuse holder | Keystone 3522-2 (TME KEYS3522-2) |
| J1 | 1 | Right-angle 3-position PCB header | TE 643488-1 |
| J2 | 1 | Right-angle 2-position PCB header | TE 794120-1 |
| J1 plug | 1 | 3-position cable housing | TE 1-480303-0 |
| J2 plug | 1 | 2-position cable housing | TE 1-480318-0 (natural) or 1-480318-9 (black) |
| J1 and J2 plugs | 5 | Female crimp contacts | TE 61117-1 |

## Wiring and behavior

The **square pad marks pin 1** of J1, J2, and the DIP8 socket at U2. Check the J1 polarity before applying power. **F1 (1 A) protects the logic supply.** The motor supply needs its own upstream protection.

| Pin | Function |
| --- | --- |
| J1.1 | ANT, antenna control wire from the radio (+12 V when active) |
| J1.2 | Permanent +12 V main supply, fused upstream |
| J1.3 | GND |
| J2.1 / J2.2 | Motor wires, both isolated from the housing |

- **ANT low** — K2 energizes to retract the antenna. J2.2 is positive and J2.1 returns current through the shunt. The actual direction depends on the motor wiring.
- **ANT high** — K1 energizes and reverses the polarity to extend the antenna.
- **ANT changes during travel** — The active relay releases. Both relays stay off for **500 ms**, then the new movement starts with its own timer.
- **Stopping** — By default, the relay releases after **15 ms** continuously at or above **5 A** following a **50 ms** startup interval, or after **8 s** of travel. The firmware then waits for a stable change in ANT.
- **At rest** — Relay common pin 3 connects to pin 4. Both J2 pins are at **+12 V relative to ground** and **0 V apart**. A motor that is still turning may brake. The shunt measures running current, while braking current can circulate between the relay contacts.

On the bench at **12.15 V**, the Celica T20 antenna took about **6 s** in each direction and drew **1.8–2 A** during travel and **7.8 A** at the end of travel. The **5 A / 8 s** profile worked in those tests.

The estimated standby current is **about 1 mA on J1.2** with ANT low and both relays off. The LM2936 and ATtiny85 remain powered. To check standby current on the bench, put a multimeter in series with J1.2, disconnect the motor and USBasp, hold ANT at 0 V, and wait for the startup cycle to finish. [ATtiny85 datasheet, Fig. 22-4 and `22.3](https://ww1.microchip.com/downloads/en/DeviceDoc/atmel-2586-avr-8-bit-microcontroller-attiny25-attiny45-attiny85_datasheet.pdf#page=174) · [LM2936 datasheet, `6.7](https://www.ti.com/lit/ds/symlink/lm2936.pdf#page=7)

## Ready-to-flash HEX files

| File | Purpose |
| --- | --- |
| [antenne_banc_5A.hex](Firmware/antenne_banc_5A.hex) | Celica T20 firmware with a nominal 5 A cutoff and an 8 s timeout per movement |
| [test_relais.hex](Firmware/test_relais.hex) | Tests K1 and K2 separately with the **motor disconnected**. On power-up, it waits 2 s, energizes K1 for 1.5 s, waits 2 s, and energizes K2 for 1.5 s. The sequence runs once and ignores ANT. AVRDUDE should verify 160 bytes. |
| [test_ant.hex](Firmware/test_ant.hex) | Tests the ANT input through PB2 with about 25 ms of filtering. AVRDUDE should verify 180 bytes. |

For the ANT test, disconnect the USBasp after flashing, then power the board through J1.2 and J1.3. K1 stays off with J1.1 disconnected, energizes while J1.1 is connected to +12 V, and releases when ANT is removed. K2 stays off throughout. Flash the Celica T20 firmware again before reconnecting the motor.

## Generate custom firmware

Download the generator from [release v1.2.1](https://github.com/alexm931/antennadrive-12v-public/releases/tag/v1.2.1).

1. **Windows x64** · Download [AntennaDrive.exe](https://github.com/alexm931/antennadrive-12v-public/releases/download/v1.2.1/AntennaDrive.exe) or [AntennaDrive-Windows-x64.zip](https://github.com/alexm931/antennadrive-12v-public/releases/download/v1.2.1/AntennaDrive-Windows-x64.zip), which includes the licenses. If you download the ZIP, extract it before starting the EXE. The generator includes the C source and **AVR-GCC 15.2.0** in WebAssembly and works offline.

   **The EXE is unsigned.** Before running it, compare its SHA-256 hash with the one in the release notes. Open PowerShell in the folder containing the EXE.

   ```powershell
   Get-FileHash -LiteralPath .\AntennaDrive.exe -Algorithm SHA256
   ```

   If the hash matches and SmartScreen displays “Windows protected your PC,” choose **More info**, then **Run anyway** if Windows offers it. Stop if Smart App Control blocks the application or Defender reports a threat. [Microsoft SmartScreen documentation](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)

2. **Linux x64** · Download and extract [AntennaDrive-Linux-x64.tar.gz](https://github.com/alexm931/antennadrive-12v-public/releases/download/v1.2.1/AntennaDrive-Linux-x64.tar.gz). Keep `AntennaDrive`, `_internal`, `avr-tools`, and `antenne_banc_5A.c` together. Run `./AntennaDrive` in a graphical session. The package is built on Ubuntu 22.04 x64.
3. Enter the settings and click **Générer le fichier HEX…** (Generate HEX file). After compilation, **Enregistrer le firmware** (Save firmware) lets you choose the file name and destination. The generator needs no separate compiler, Arduino IDE, or programmer to create the file.
4. Use a USBasp and [AVRDUDE](#flash-a-local-hex-file-on-windows) to write the saved HEX to the ATtiny85.

### Celica T20 profile

| Setting | Default | Effect |
| --- | --- | --- |
| Maximum current while extending | 5 A | Current cutoff during extension |
| Maximum current while retracting | 5 A | Current cutoff during retraction |
| Continuous overcurrent duration | 15 ms | Time current must stay at or above the cutoff |
| Extension timeout | 8 s | Stops extension if the end of travel is not detected |
| Retraction timeout | 8 s | Stops retraction if the end of travel is not detected |
| Normal running current | 2 A | Reference value shown in the generator |
| Measured retraction time | 6 s | Reference value shown in the generator |

The generator accepts **0.1–99.9 A**, **0.1–65.5 s**, and an overcurrent duration of **1–255 ms**. It calculates the current threshold using a nominal 50 mΩ shunt and 5 V reference. The firmware keeps the 50 ms startup interval and restarts the timeout for each movement.

The Linux default profile reproduces the reference HEX. On Windows, the embedded compiler produces a different HEX from the same source and settings. The build compares relay transitions against the reference in simulation. See the [generator source](Firmware/GenerateurAutonome/generateur.py), [packaging script](Firmware/GenerateurAutonome/emballer.py), and compiler source notices for [Windows](Firmware/GenerateurAutonome/SOURCES-WINDOWS.txt) and [Linux](Firmware/GenerateurAutonome/SOURCES-AVR.txt).

## Program and test the controller

You need **AVRDUDE** and a **USBasp**. The [USBasp kit used for bench testing](https://www.amazon.fr/dp/B0CZDC885P) includes a ribbon cable and a 10-to-6-pin ISP adapter.

### USBasp driver on Windows

Use **WinUSB** with **AVRDUDE 8.3**. If the USBasp already communicates, keep the current driver. Otherwise, open [Zadig](https://zadig.akeo.ie/), select **Options → List All Devices** if needed, select **USBasp**, choose **WinUSB**, and click **Install Driver** or **Replace Driver**. [AVRDUDE WinUSB instructions](https://github.com/avrdudes/avrdude/wiki/Troubleshooting-USB-devices-in-Windows#install-the-winusb-driver-for-a-usb-device)

### Connect the USBasp to the ATtiny85

Use a breadboard with six suitable Dupont wires, a DIP8 ISP programming socket, or six direct Dupont connections if the connectors fit securely and are insulated from adjacent pins.

The diagram shows the ATtiny85 **from above**, with the **notch at the top and pin 1 at the upper left**. Use the 10-to-6-pin adapter if the USBasp cable has ten pins. [Microchip 6-pin AVR ISP pinout](https://onlinedocs.microchip.com/oxy/GUID-E9773D3D-A940-4268-9E35-189A30B5467E-en-US-1/GUID-A86E8194-0702-42A1-99BC-DC4BC6CDB518.html)

![Six connections between the USBasp and ATtiny85 DIP8, notch at the top](Docs/USBasp_ATtiny85.svg)

| Signal | USBasp 6-pin ISP | ATtiny85 DIP8 |
| --- | ---: | ---: |
| MISO | 1 | 6 |
| VCC | 2 | 8 |
| SCK | 3 | 7 |
| MOSI | 4 | 5 |
| RESET | 5 | 1 |
| GND | 6 | 4 |

Pins 2 and 3 of the ATtiny85 are unused for ISP. Make the connections with the USBasp unplugged and verify its VCC before inserting the chip.

### Flash a local HEX file on Windows

Save the [HEX file you need](#ready-to-flash-hex-files) to **Downloads** and extract the AVRDUDE ZIP there. Adjust these paths if your files are elsewhere.

```powershell
$avrdude = "$env:USERPROFILE\Downloads\avrdude-v8.3-windows-x64\avrdude.exe"
& $avrdude -v -c usbasp -p t85
```

The expected device signature is **`1E 93 0B`**. In the same PowerShell window, specify the HEX file and flash it. For the relay test and the ANT input test, use `test_relais.hex` or `test_ant.hex` with the motor disconnected.

```powershell
$hex = "$env:USERPROFILE\Downloads\antenne_banc_5A.hex"
& $avrdude -v -c usbasp -p t85 -U ("flash:w:{0}:i" -f $hex)
```

Wait for AVRDUDE to verify the flash. This command leaves the configuration fuses as set. AVRDUDE may report `Error: cannot set sck period; please check for usbasp firmware update` while still detecting the ATtiny85. For `target does not answer` or `initialization failed`, check the supply, DIP8 orientation, and all six wires. [AVRDUDE 8.3 source](https://github.com/avrdudes/avrdude/blob/v8.3/src/usbasp.c)

For a new board, first verify **5 V between U2.8 and U2.4** with the DIP8 socket empty and a current-limited 12 V supply. Run the relay test without the motor. After flashing the 5 A / 8 s firmware, check the J2 polarity without a load, then verify motor direction and end-of-travel stopping on the bench.

## Printable enclosure

The compact flat-base enclosure uses **four M3 × 30 mm screws**, with the heads recessed and the screws threaded directly into the plastic. [Enclosure dimensions, print orientation, and assembly](Boitier/Boitier_compact/README.md)

- **3MF for printing** · [Base](Boitier/Boitier_compact/AntennaDrive12V_fond_vissage_direct.3mf) · [Lid](Boitier/Boitier_compact/AntennaDrive12V_couvercle_M3x30_Weldom.3mf)
- **STEP for CAD editing** · [Base](Boitier/Boitier_compact/AntennaDrive12V_fond_vissage_direct.step) · [Lid](Boitier/Boitier_compact/AntennaDrive12V_couvercle_M3x30_Weldom.step)
