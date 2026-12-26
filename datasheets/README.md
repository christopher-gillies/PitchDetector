# Datasheets

The makers' own documents for the parts in this project, downloaded on December 22, 2026. "Used as" gives the reference on the schematics.

## Chips and modules

| Datasheet | What it is | Used as | From |
|---|---|---|---|
| [ATmega328P (Microchip)](atmega328p.pdf) | The processor, on the Uno, Nano and soldered board | Uno and Nano, U4 | [source](https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/ATmega48A-PA-88A-PA-168A-PA-328-P-DS-DS40002061B.pdf) |
| [Arduino Uno R3](arduino-uno.pdf) | Board manual, with its pins | Uno | [source](https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf) |
| [Arduino Nano](arduino-nano.pdf) | Board manual, with its pins | Nano | [source](https://docs.arduino.cc/resources/datasheets/A000005-datasheet.pdf) |
| [ST7735R (Sitronix)](st7735r.pdf) | The chip inside the screen | Screen | [source](https://cdn-shop.adafruit.com/datasheets/ST7735R_V0.2.pdf) |
| [MAX98357A (Maxim)](max98357a.pdf) | Speaker amplifier | Amp module, U3 | [source](https://cdn-shop.adafruit.com/product-files/3006/MAX98357A-MAX98357B.pdf) |
| [MAX4466 (Maxim)](max4466.pdf) | Microphone amplifier | Mic module, U6 | [source](https://cdn-shop.adafruit.com/datasheets/MAX4465-MAX4469.pdf) |
| [SN74LVC245A (TI)](sn74lvc245a.pdf) | Level shifter, 5 V to 3.3 V | Breadboard U2, boards U1 | [source](https://www.ti.com/lit/ds/symlink/sn74lvc245a.pdf) |
| [TPS61023 (TI)](tps61023.pdf) | Makes 5 V from the batteries | U2 | [source](https://www.ti.com/lit/ds/symlink/tps61023.pdf) |
| [XC6206P332MR (Torex)](xc6206.pdf) | Makes 3.3 V | U5 | [source](https://www.lcsc.com/datasheet/C5446.pdf) |
| [AO3401A (AOS)](ao3401a.pdf) | Protects against backwards batteries | Q1 | [source](https://www.lcsc.com/datasheet/C15127.pdf) |

## Other parts on the printed circuit boards

| Datasheet | What it is | Used as | From |
|---|---|---|---|
| [GMI9767P (INGHAi)](gmi9767p-microphone.pdf) | Microphone; partly in Chinese | MK1 | [source](https://www.lcsc.com/datasheet/C234014.pdf) |
| [TAXM16M4RLBCCT2T (Yajingxin)](crystal-16mhz.pdf) | 16 MHz crystal | Y1 | [source](https://www.lcsc.com/datasheet/C164049.pdf) |
| [SWPA4030S1R0NT (Sunlord)](swpa-inductor.pdf) | 1 µH coil | L1 | [source](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/196/Inductor.pdf) |
| [RK09K1130A8G (Alps)](rk09k-knob.pdf) | 10 kΩ knob; partly in Chinese | RV1 | [source](https://www.lcsc.com/datasheet/C470294.pdf) |
| [K2-1102SP-C4SC-04 (HRO)](k2-1102sp-button.pdf) | Guitar/piano button | SW1 | [source](https://www.lcsc.com/datasheet/C127509.pdf) |
| [JS202011AQN (C&K)](js202011aqn-switch.pdf) | Battery switch | SW2 | [source](https://www.lcsc.com/datasheet/C221662.pdf) |
| [CL21 series (Samsung)](samsung-capacitors.pdf) | 22 pF, 100 pF, 220 nF, 1 µF and 22 µF capacitors | C1, C2, C4, C6 to C9, C11, C12, C15, C16, C18, C19, C21, C22 | [source](https://www.lcsc.com/datasheet/C1804.pdf) |
| [CC0805KRX7R9BB104 (Yageo)](yageo-capacitors.pdf) | 100 nF capacitors | C3, C5, C10, C13, C14, C17, C20 | [source](https://www.lcsc.com/datasheet/C49678.pdf) |
| [0805W8F series (Uniroyal)](uniroyal-resistors.pdf) | All resistors except 100 kΩ | R1 to R4, R6 to R12, R14 | [source](https://www.lcsc.com/datasheet/C17408.pdf) |
| [RC0805FR-07100KL (Yageo)](yageo-resistors.pdf) | 100 kΩ resistors | R5, R13 | [source](https://www.lcsc.com/datasheet/C96346.pdf) |
| [HC-PM254-8.5H (Hong Cheng)](hc-pm254-sockets.pdf) | Module sockets; one drawing for every length | J1 to J6 | [source](https://www.lcsc.com/datasheet/C22373902.pdf) |
| [2.54-2*3P (Boomele)](programming-socket.pdf) | Programming port; in Chinese | J9 | [source](https://www.lcsc.com/datasheet/C56182.pdf) |
| [B2B-PH-K-S (JST)](jst-ph.pdf) | Speaker socket | J7 | [source](https://www.lcsc.com/datasheet/C131337.pdf) |
| [KF301-5.0-2P (Kefa)](kf301-terminal.pdf) | Battery screw terminal | J8 | [source](https://www.lcsc.com/datasheet/C474881.pdf) |

## Notes

- **ATmega328P:** the original is 33 MB, so this copy was re-saved at 14 MB. It has all 653 pages, with the text and drawings unchanged.
- **Modules:** the microphone, amplifier and screen boards have no datasheet from a known maker. These are the datasheets of the chips on them.
- **Not included:** the speaker, battery holder and breadboard parts such as loose resistors and capacitors, because their exact makes are not known.
- **Copyright:** these documents belong to their makers. The project's MIT license does not cover them. Check the source link for a newer version.
