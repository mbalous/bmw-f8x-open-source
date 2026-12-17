# BM3 "ASD Enable / Disable" Captures and Stock S55 DME DID `0x5FFD`

This document analyzes `bm3_asd_enable.pcapng` and `bm3_asd_disable.pcapng`, explains why
E-Sys shows no change in ASD module coding, traces what UDS DID `0x5FFD` actually does in
the stock S55 DME firmware, and documents how to replicate and verify the command over
ENET/HSFZ.

## Provenance and Scope

The raw captures contain a vehicle identifier and are held in the private
archive rather than tracked directly in the research repository.

| Artifact | Identity / Scope | SHA-256 |
| --- | --- | --- |
| `bmw-ecu-archive/bootmod3_dumps/bm3_asd_enable.pcapng` | ENET/HSFZ TCP port `6801` capture (`169.254.1.1:54558` ↔ `169.254.64.104:6801`), 34 packets | `035aedea57b7e9c93a41c045ce84b5d93b5750dddd58162f5b082f8939acfac0` |
| `bmw-ecu-archive/bootmod3_dumps/bm3_asd_disable.pcapng` | ENET/HSFZ TCP port `6801` capture (`169.254.1.1:54558` ↔ `169.254.64.104:6801`), 26 packets | `1eb8c2b19b2a0e973193ef6ee61f058dfcd7bc0d7d1e2cad0670c66f19047d6c` |
| `bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin` | Stock S55 CSL EU6 DKG full image (`0x80000000`–`0x803fffff`, 4 MiB) | `18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89` |
| `bmw-ecu-archive/dme_bin/510_S55_BG2_EU6_DKG_254.bin`, `Comp`, `GTS` | Stock S55 EU6 DKG full images used to cross-check DID `0x5FFD` tables/handlers and `CW_SOUND` | See `research/general/S55_vehicle_DME_identifiers.md` |

---

## 1. What the Captures Do on the Wire

Both captures record an active BMW ENET / HSFZ diagnostic session on TCP port `6801`
between tester `0xF4` (`169.254.1.1`) and the vehicle gateway (`169.254.64.104`).

HSFZ framing is `[4-byte BE payload_len][2-byte BE control][payload]`, where:
- `0x0001` = diagnostic data (`HSFZ_DATA`), payload starts with `[src_addr][dst_addr][UDS...]`
- `0x0002` = gateway acknowledgement (`HSFZ_ACK`, echoes request payload)

Aside from periodic TCP/HSFZ keepalives (`00` → `000000000000`) and periodic VIN polling
to the gateway `0x10` (`22 F1 90` → `62 F1 90 <17-byte VIN>`), each capture performs
**exactly one** diagnostic write, targeting the **DME (`0x12`)**:

### Enable (`bm3_asd_enable.pcapng`, packets #18–#20)

| Packet | Direction | Raw HSFZ Hex | Decoded Meaning |
| --- | --- | --- | --- |
| `#18` | Tester → Gateway | `00000006 0001 f4 12 2e 5f fd 00` | UDS `WriteDataByIdentifier` (`0x2E`) to **DME (`0x12`)**, DID **`0x5FFD`**, data **`0x00`** |
| `#19` | Gateway → Tester | `00000006 0002 f4 12 2e 5f fd 00` | HSFZ gateway ACK |
| `#20` | DME → Tester | `00000005 0001 12 f4 6e 5f fd` | Positive response `0x6E 5F FD` |

### Disable (`bm3_asd_disable.pcapng`, packets #09–#11)

| Packet | Direction | Raw HSFZ Hex | Decoded Meaning |
| --- | --- | --- | --- |
| `#09` | Tester → Gateway | `00000006 0001 f4 12 2e 5f fd 01` | UDS `WriteDataByIdentifier` (`0x2E`) to **DME (`0x12`)**, DID **`0x5FFD`**, data **`0x01`** |
| `#10` | Gateway → Tester | `00000006 0002 f4 12 2e 5f fd 01` | HSFZ gateway ACK |
| `#11` | DME → Tester | `00000005 0001 12 f4 6e 5f fd` | Positive response `0x6E 5F FD` |

Notice what is **not** sent in either capture:
- No frames to the ASD module (BMW diagnostic address `0x3F`).
- No `DiagnosticSessionControl` (`0x10`) or `SecurityAccess` (`0x27`).
- No FDL/CAFD coding writes (`0x2E 33 20` / `33 50` / `33 51` in coding session `0x10 41`).

### Why E-Sys Shows No Difference in ASD Coding

E-Sys compares the CAFD/FDL coding stored in the **ASD ECU (`0x3F`)**. Because BM3 never
communicates with `0x3F` and never modifies any CAFD coding data, reading or comparing
ASD coding in E-Sys will show zero differences. The toggle lives entirely inside the
**DME (`0x12`)** as a 1-byte persistent diagnostic parameter (`DID 0x5FFD`).

---

## 2. Traced Implementation in Stock S55 DME Firmware

DID `0x5FFD` is **not** a custom bootmod3 addition — it is natively implemented in the
stock Bosch MEVD17.2.G S55 firmware. The table entries and read/write handlers below are
byte-for-byte identical across all four local stock EU6 DKG images (`BG2`, `Comp`, `CSL`,
`GTS`). Application small-data base register `a0` is `0xd00088c0` (initialized at
`0x80116020` / `0x801160d2`).

### 2.1 UDS `WriteDataByIdentifier` (`0x2E 5F FD`) Path

1. **Service `0x2E` descriptor (`0x80048230`):** dispatches `0x2E` to `0x8010cb1c` with
   table header `0x80053e70` (86 entries starting at `0x80053e80`).
2. **DID lookup (`0x80054108`):** `{ did = 0x5FFD, idx = 0x0084, ptr = 0x00000000 }`.
3. **Handler dispatch (`0x8010cbc6`):** indexes function pointer table `0x80045eec[0x84]`
   (`0x800460fc`) → **`0x800d17de`**.
4. **Validation & NVRAM write (`0x800d17de`):**
   - No `SecurityAccess` (`0x27`) or extended-session check is required.
   - Payload length must be `1` byte (else status `6` → **NRC `0x13`** `incorrectMessageLengthOrInvalidFormat`).
   - Payload value must be `< 2` (`0x00` or `0x01`; else status `9` → **NRC `0x31`** `requestOutOfRange`).
   - Precondition bit `0xd0000a54:5` must be `1` (else status `33` → **NRC `0x22`** `conditionsNotCorrect`).
   - Stores the byte to `[a0]-19868` (`0xd0003b24`) and calls the persistent-storage
     service **`0x8012de86(block=6, buf=0xd0003b24, offset=91, len=1, id=214, ...)`**.
   - Tail-jumps to **`0x803686b6`**, which polls write completion (`0xc00043f2`/`0xc00043f3`)
     and calls **`0x803683ee`** to reload the NVRAM block into RAM (returning status `0`
     → **`6E 5F FD`**, status `1` → pending, or status `13` → NRC `0x22` on timeout).

Because `0x8012de86` writes to DME persistent storage (block `6`, offset `91`, ID `214`),
the setting persists across ignition cycles.

### 2.2 UDS `ReadDataByIdentifier` (`0x22 5F FD`) Path

- `ReadDataByIdentifier` table entry at `0x8003fff8`: `{ d_min = 0x5FFD, d_max = 0x5FFD, flags = 0x0016, ptr = 0x80042100 }`.
- Descriptor at `0x80042100` points to **`0x800ca22a`**:

```asm
0x800ca22a  mov d2, 1
0x800ca22c  ld.bu d15, 0xd0000ab6
0x800ca230  extr.u d15, d15, 3, 1    ; returns bit 3 of 0xd0000ab6 (0 or 1)
0x800ca234  st.b [a4]0, d15
0x800ca236  ret
```

Sending `22 5F FD` to DME `0x12` therefore reads back the active state (`62 5F FD 00` or
`62 5F FD 01`).

### 2.3 Exact RAM Propagation and Sole Stock Consumer

Exhaustive scans of all TriCore absolute (`ABS`), `a0`-relative (`BOL`), and literal
pointer references in `bmw-ecu-archive/dme_bin/510_S55_CSL_EU6_DKG_254.bin` trace the entire signal chain:

```text
NVRAM (block 6, offset 91, ID 214)
  │  reloaded by 0x803683ee -> 0x80368658..0x8036869c (byte == 1 ? 1 : 0)
  ▼
0xd0000ab6 : bit 3  (also read by 0x22 5F FD at 0x800ca22c)
  │  copied by 0x800b2cd0 and 0x800b3ba2
  ▼
0xd0000b48 : bit 0
  │  copied by 0x80350520 (inside 0x803504fe)
  ▼
0xd000bcc7 : bit 0  (sole consumer in stock firmware: 0x802d64fe)
  │  checked at 0x802d64e4..0x802d6514
  ▼
0xd00087a1 ([a0]-287) : bit 2  ──▶  0xd00087a1 : bit 3 (0x802d6550..0x802d6568)
```

At **`0x802d6464..0x802d6514`**, the DME evaluates the overrun exhaust-sound / burble
enable gate using calibration constants labeled in `BMW-XDFs/F series N55 S55 N13/00001A841D2801.xdf`:
- `K_T_SOUND_MN` (`0x1889EC`, minimum ECT: `50.0 °C`)
- `K_V_SOUND_MN` / `K_V_SOUND_MX` (`0x1889E0` / `0x1889DE`, vehicle speed window: `0–80.0 km/h`)
- `K_NKW_SOUND_MN` / `K_NKW_SOUND_MX` (`0x188A06` / `0x188A04`, RPM window: `1000–8000 RPM`)
- `CW_SOUND` (`0x1AB9B6`, "Burble Codeword": `0x1E` in `BG2`, `0x3F` in `Comp`/`CSL`/`GTS`):
  - **Bit 0** (`0x802d64ee`) must be `1` for this path to activate (`0` in stock `BG2`, `1` in `Comp`/`CSL`/`GTS`).
  - **Bit 4** (`0x802d64f2`) enables the `0xd000bcc7:0` inhibit check (bit 4 is `1` in all four stock images).
  - When `CW_SOUND` bit 4 is `1`, `0x802d64fe` tests **`0xd000bcc7:0`**:
    - **`0xd000bcc7:0 == 1`** (from `2E 5F FD 01`): branches out to `0x802d650a` with `d2 = 0`, forcing `[a0]-287:2 = 0` and therefore `[a0]-287:3 = 0` (inhibiting the overrun sound/burble flag consumed at `0x802210fa`, `0x80296da0`, `0x802bcfbc`, `0x802bd392`, `0x802eb4bc`, `0x802f8402`, `0x802f88bc`).
    - **`0xd000bcc7:0 == 0`** (from `2E 5F FD 00`): allows `[a0]-287:2` to be set to `1` when the remaining conditions pass.

### Important Distinction: Stock Firmware Evidence vs. Cabin-Speaker ASD

- **Observed in stock S55 firmware:** `0xd0000ab6:3`, `0xd0000b48:0`, and `0xd000bcc7:0`
  have **no other readers** and do **not** feed any CAN/FlexRay transmit buffer or ASD
  module (`0x3F`) command in the stock S55 binaries. In stock firmware, DID `0x5FFD` is a
  DME-side **sound/burble inhibit flag** (`0 = allowed / enabled`, `1 = inhibited / disabled`)
  gated by `CW_SOUND` bit 4.
- **Unverified / live-vehicle caveat:** We have not inspected a bootmod3-patched DME binary
  or tested on a live vehicle whether a custom BM3 ROM reuses `0x5FFD` for anything else,
  or whether BM3's "ASD" label for this toggle simply refers to this DME exhaust-sound
  diagnostic flag rather than cabin-speaker Active Sound Design (`0x3F`). If the goal is to
  disable **cabin-speaker** ASD, that is controlled by the ASD module (`0x3F`, via E-Sys FDL
  coding or a hardware bypass harness), not by DME DID `0x5FFD`.

---

## 3. Replication over ENET / HSFZ

Yes — this command is completely trivial to replicate because it requires **no
SecurityAccess (`0x27`)**, **no non-default diagnostic session**, and **no custom DME
flash** (it is stock DME functionality).

### Raw HSFZ Payloads (TCP port `6801`, tester `0xF4` → DME `0x12`)

- **Read current state (`22 5F FD`):**
  - Send: `00000005 0001 f4 12 22 5f fd`
  - Expect ACK: `00000005 0002 f4 12 22 5f fd`
  - Expect Response: `00000006 0001 12 f4 62 5f fd 00` (enabled) or `... 01` (disabled)
- **Enable (`2E 5F FD 00`):**
  - Send: `00000006 0001 f4 12 2e 5f fd 00`
  - Expect Response: `00000005 0001 12 f4 6e 5f fd`
- **Disable (`2E 5F FD 01`):**
  - Send: `00000006 0001 f4 12 2e 5f fd 01`
  - Expect Response: `00000005 0001 12 f4 6e 5f fd`

### Minimal Python Example (ENET / HSFZ)

```python
import socket, struct

def hsfz_txrx(sock: socket.socket, dst: int, uds: bytes, src: int = 0xF4) -> bytes:
    payload = bytes([src, dst]) + uds
    sock.sendall(struct.pack("!IH", len(payload), 0x0001) + payload)
    while True:
        hdr = sock.recv(6)
        length, ctrl = struct.unpack("!IH", hdr)
        body = b""
        while len(body) < length:
            body += sock.recv(length - len(body))
        if ctrl == 0x0002:  # HSFZ gateway ACK
            continue
        if ctrl == 0x0001 and len(body) >= 2 and body[0] == dst and body[1] == src:
            return body[2:]  # UDS response

# Example (replace IP with your vehicle's ZGW/FEM ENET IP, e.g. discovered via UDP 6811):
# with socket.create_connection(("169.254.64.104", 6801), timeout=5) as s:
#     print("Before:", hsfz_txrx(s, 0x12, bytes.fromhex("225ffd")).hex())
#     print("Write :", hsfz_txrx(s, 0x12, bytes.fromhex("2e5ffd01")).hex())  # 00=enable, 01=disable
#     print("After :", hsfz_txrx(s, 0x12, bytes.fromhex("225ffd")).hex())
```

### Preconditions and Expected NRCs

- Ignition ON, engine OFF (so precondition `0xd0000a54:5` is satisfied; otherwise the DME
  returns `7F 2E 22` `conditionsNotCorrect`).
- Any length other than 1 byte returns `7F 2E 13`; any value other than `0x00`/`0x01`
  returns `7F 2E 31`.
- This can also be sent with EDIABAS / Tool32 (`MEVD172G.prg` → `steuern_...` or raw UDS
  `2E 5F FD 00`/`01` and `22 5F FD`).
