# BMW F-series Dynamic Stability Control research

## Evidence and architecture

The archive contains [`CAFD 00001A33`, version `005_000_000`](../DME/bmw-ecu-archive/psdzdata/swe/cafd/cafd_00001a33.caf.005_000_000).
It is an encrypted, compressed coding definition, not executable firmware.
The archive's flash-sequence mappings and SWE headers did not identify a
matching DSC application. No DSC disassembly was performed.

The F80/F82/F87 unit is likely **32-bit ARM Cortex** if it is the Continental/ATE
MK100. [Texas Instruments and Continental][ti-mk100] identify the MK100
family's PACE safety MCU as using dual ARM Cortex cores in lockstep. This is a
hardware-family inference, not verification of the BMW executable, exact
Cortex core, or byte order.

## Coding fields

The offsets below are zero-based and come from the supplied BimmerOSS CAF
selection rules. They describe how the vehicle order selects coding values,
not how the DSC executable consumes them.

| Record and offset | Supplied field and selection rules | Interpretation and limits |
| --- | --- | --- |
| `3000`, bytes `6–7` and `8–9` | `C_Cp_Vorderachse` and `C_Cp_Hinterachse`: front `0D64`, rear `06F9` for 2NH/SBRE | Separate front and rear brake-model coefficients, plausibly related to hydraulic pressure and braking torque. Formula, units, and scaling are unverified. The raw values are not a verified brake-bias ratio. |
| `3000`, byte `16` | `C_Variante_Fahrzeug_e`: `09` F87 M2 Competition, `0A` F82 M4 CS, `0B` F80 M3 CS, `0C` F87 M2 CS | Vehicle-variant selector. The affected DSC or M Dynamic Mode tables and thresholds are unknown. |
| `3000`, byte `18`, mask `0x0F` | `C_Variante_Bremssattel_vorne_e`: `04` 2NH/SBRE, `05` CS steel, `06` CS carbon ceramic (2NK) | Front caliper identifier. Its runtime use and interaction with `C_Cp` are unverified. |
| `3000`, byte `19`, mask `0x0F` | `C_Variante_Bremssattel_hinten_e`: `03` for 2NH/SBRE | Separate rear caliper identifier. Other values and runtime effects are unverified. |
| `3000`, byte `28`, mask `0x07` | `04` F8x/F87 non-CS group, `06` F87 CS | Separate from the vehicle variant at byte `16`. The supplied rows do not identify this field's name or purpose. |
| `3004`, byte `7` | `C_BBV_Korrekturfaktor_VA_c`: low nibble `0F` for 2NH/SBRE; `C_BBV_Korrekturfaktor_HA_c`: high-nibble value `0C` for 2NK | Front and rear brake-pad wear correction factors occupy separate nibbles of one byte. The values are supplied field values, not complete byte values; the formula is unverified. |
| `3004`, bytes `21` and `23` | `C_BBV_INIT_DISTANZ_HA_c` and `C_BBV_MAX_DISTANZ_HA_c`: both `7D` for 2NH/SBRE and both `FA` for 2NK | Rear brake-pad wear model's initial and maximum distance parameters, based on the field names. Units and scaling are unverified. |

BMW's [brake-pad wear bulletin][bmw-cbs] describes the condition-based service
model as using brake pressure, speed, temperature, and vehicle-specific
parameters. Its [carbon-ceramic brake training material][bmw-ccb] documents
different DSC behavior for brake drying. Neither source maps those behaviors
to individual CAFD bytes.

Changing only the vehicle-variant byte does not reproduce the full factory
DSC configuration. The supplied rules select brake hardware and wear-model
fields separately. They do not establish that values can be mixed safely
across brake packages.

## Missing evidence

A matching DSC SWFL `.bin` and `.xml` are needed to verify the instruction set
and trace the `3000` and `3004` fields into application code. A decoded CAFD
would help identify additional fields and allowed values, but would not by
itself establish runtime behavior.

[ti-mk100]: https://www.ti.com/about-ti/newsroom/news-releases/2013/2013-05-06-texas-instruments-and-continental-collaborate-to-deliver-first-65-nm-safety-arm--cortex--microcontroller-used-in-advanced-automotive-safety-applications.html
[bmw-cbs]: https://static.nhtsa.gov/odi/tsbs/2016/MC-10146892-9999.pdf
[bmw-ccb]: https://f80.bimmerpost.com/forums/attachment.php?attachmentid=1799873&d=1523026540
