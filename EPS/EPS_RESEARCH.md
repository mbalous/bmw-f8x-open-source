# BMW F-series ZF electric power steering research

## Archived artifacts and architecture

| Role | Archived file | Flash range |
| --- | --- | --- |
| Bootloader | [`btld_000025e2.bin.002_004_000`](../DME/bmw-ecu-archive/psdzdata/swe/btld/btld_000025e2.bin.002_004_000) | `0x1B000–0x9FFFF` |
| Application | [`swfl_000025e3.bin.002_011_000`](../DME/bmw-ecu-archive/psdzdata/swe/swfl/swfl_000025e3.bin.002_011_000) | `0x1B000–0x9FFFF` |
| Calibration tables | [`swfl_000025e4.bin.002_011_002`](../DME/bmw-ecu-archive/psdzdata/swe/swfl/swfl_000025e4.bin.002_011_002) | `0xA0000–0xBFFFF` |
| Coding definition | [`cafd_00001a2f.caf.000_002_016`](../DME/bmw-ecu-archive/psdzdata/swe/cafd/cafd_00001a2f.caf.000_002_016) | Not applicable |

The bootloader and application use the **32-bit, little-endian Renesas V850**
instruction set. The bootloader's reset branch at `0x1B000` leads to coherent
V850 startup code, and Radare2 decodes the application with the same settings.
The binaries are uncompressed. The exact MCU model was not established.

## How `3011` selects a steering calibration

In the archived application, `3011 EPS_VEHICLE_VAR` is a 16-byte coding
record. Its fifth byte (offset `4`, mask `0xFF`) is a vehicle-variant selector,
not an assist or steering-weight value. The application loads that byte near
`0x571EC`, derives three indices near `0x2A250`, then selects one of those
indices based on the runtime mode near `0x2E10A`. Consumers such as `0x49308`
and `0x4963A` use the active index to look up calibration data in `000025E4`.
The individual runtime mode numbers were not independently mapped to the
driver-facing Comfort, Sport, and Sport Plus labels.

Coding selects calibration data already present in the firmware package; it
does not flash a new map. The CAF's vehicle-order rules, the FDL labels, and the
firmware's numeric lookup are separate. A label alone does not establish which
tables a car uses or how the steering will feel.

### Known labels for CAFD `000_002_016`

These labels and vehicle-order notes come from the supplied BimmerOSS research;
they were not independently extracted from the CAFD.

| Selector | Supplied label | Supplied vehicle-order notes |
| --- | --- | --- |
| `0x01` | F80 | F80, F82, and F87 M2 CS |
| `0x02` | F83 | F83 M4 Cabrio |
| `0x03` | F87 | F87 M2 N55; the reported `0x03`/`0x04` mapping is version-specific |
| `0x04` | F82GTS | Also reported in CAF selection rules for CS profiles |
| `0x05` | F8x_LENK | F80/F82/F83 with K-word `LENK` |
| `0x06` | F87_CP | F87 M2 Competition (S55) |

The archived firmware's selector accepts `0x01`–`0x0A` and falls back to
the same indices as `0x01` for out-of-range values. The additional slots
`0x07`–`0x0A` resolve to populated calibration pointers; across nine sampled
tables, their pointer sets were distinct from the other selectors. This
does not establish distinct steering behavior, OEM names, CAFD exposure,
or compatibility with a particular rack. These are static findings, not
recommendations to try unverified values on a vehicle.

## Other coding records

The application directory at `0x71B34` contains:

| Record | Payload size | What is known |
| --- | --- | --- |
| `3011` | 16 bytes | Vehicle variant at offset `4`; remaining fields not mapped |
| `3021` | 1 byte | Field meaning not verified |
| `3031` | 8 bytes | Field meanings not verified |
| `3032` | 132 bytes | Field meanings not verified |

The archived CAFD is encrypted and compressed. The proposed local E-Sys
decode was not run: the runner and BMW E-Sys libraries were not available
in this checkout. No decrypted assets were generated. The record directory
is not a complete inventory of named CAFD fields or supported values.
