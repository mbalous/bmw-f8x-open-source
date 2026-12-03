# Six-way EU6 priority comparison

Stock calibrations 029.040.254; common program 1a84-029.040.001.
ZCP means Competition; CS is the package's CSL-labelled calibration.

## Exact identities

| Variant | SWFL | XML variant | Gearbox | Market |
|---|---|---|---|---|
| Base manual | 260a | MEVD17.2.G-S55-BG2-B30-F080-HG-EU6 | HG | EU6 |
| ZCP manual | 38a8 | MEVD17.2.G-S55-BG2-B30-F080-HG-EU6 | HG | EU6 |
| Base DKG | 260b | MEVD17.2.G-S55-BG2-B30-F080-DKG-EU6 | DKG | EU6 |
| ZCP DKG | 38aa | MEVD17.2.G-S55-BG2-B30-F080-DKG-EU6 | DKG | EU6 |
| CS DKG | 4911 | MEVD17.2.G-S55-CSL-B30-F080-DKG-EU6 | DKG | EU6 |
| GTS DKG | 38b0 | MEVD17.2.G-S55-GTS-B30-F080-DKG-EU6 | DKG | EU6 |

## Complete-object equality and conflict-byte counts

M/D/C are per-row equality groups, not numerical values or donor approvals.
Conflicts select addresses where Base manual, Base DKG and CS all differ.

| Role | Header | Conflict bytes | Base manual | ZCP manual | Base DKG | ZCP DKG | CS DKG | GTS DKG |
|---|---|---:|---|---|---|---|---|---|
| lower | 0x801A5BD2 | 11 | M | M | D | D | C | C |
| upper | 0x801A5CF2 | 9 | M | M | D | D | C | C |
| state1 | 0x801A6658 | 10 | M | M | D | D | C | C |
| state2 | 0x801A6538 | 11 | M | M | D | D | C | C |

Total conflict bytes: **41**.
Observed byte-level equality patterns: `M,M,D,D,C,C`.

## Example complete signed 16-bit cells

One conflicting cell per object; these are not unsigned byte values.

| Role | Cell target | Base manual | ZCP manual | Base DKG | ZCP DKG | CS DKG | GTS DKG |
|---|---|---:|---:|---:|---:|---:|---:|
| lower | 0x801A5C06 | 168 | 168 | 18 | 18 | -32 | -32 |
| upper | 0x801A5D4C | 277 | 277 | 137 | 137 | 297 | 297 |
| state1 | 0x801A6690 | 150 | 150 | 140 | 140 | 120 | 120 |
| state2 | 0x801A6570 | 130 | 130 | 70 | 70 | 90 | 90 |

## Interpretation boundary

Equality alone does not establish physical function, live activation or a required donor.
Transfer decisions remain unresolved. No modified calibration is generated.
All exact byte/cell values are in priority-six-way-bytes.csv.
See ../S55_manual_CS_gap_analysis.md for the code trace and decision rationale.

## Input provenance

- 260a binary SHA-256: `73bf0287b34265a63017c5c56812a54dc56e35c7bfbd6ca35b9936265d185e96`;
  XML SHA-256: `26c6cdfac0df05e015329f70c112c7a73ff76e25511bcfc9d300ae29d173b223`.
- 38a8 binary SHA-256: `258ef7ebc9d76c75b95f9ab44eaac6a2525a8ade4f0394253ee209fa730241df`;
  XML SHA-256: `886eedeea7dd4d6b7bc5fa31d7f21c5678423e52629761a7a58fed3257ee4021`.
- 260b binary SHA-256: `da9bff31e85f54ff310f50c9c87c717e434f7615060d6ab019bedfa5381ea64c`;
  XML SHA-256: `77ab4ff4ac86b32e515af8311e01e575d5ee71fd1ffdb93860c627535c7dec94`.
- 38aa binary SHA-256: `e2546aa7d9cdf56c013f34ca839bea4bbd40ea3ed38ac3f932578c47d28a6f60`;
  XML SHA-256: `8ac30c5fa2a91db65390b922e4916616415a52b225743b9b1e99b489f28f5721`.
- 4911 binary SHA-256: `90a00986d2aacab30499e23eda8ef626fb2cefb0e4cb9d0951c4cfc9e2485aa7`;
  XML SHA-256: `c168f551be7cc5a73aedb3fc297c976ec1e668aa125fa9160219a1aa61be9ea2`.
- 38b0 binary SHA-256: `feb68705a5c4ea6aaf9c60f742b20de19afb6659db36afc7aa12e8dc24440bd6`;
  XML SHA-256: `23a33383a9e5023dedf7cab644e2b492c718fd962dcebf88f0857df420d31aea`.
