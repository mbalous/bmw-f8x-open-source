#!/usr/bin/env python3
"""Generate a UDS coding signature payload for DID 0x3351.

The signature input is the concatenation of the DID 0x3300, 0x3320, and 0x3350
payloads, in that order. The script selects and unwraps the signing key from an
NCD signing-key XML file, then emits the 0x3351 payload as uppercase hexadecimal.
Payloads may be supplied as hex text or, for 0x3300 and 0x3320, as binary files
using an ``@path`` argument.

Examples::

    python generate_coding_signature.py ncod-sig-keys.xml 00001A83 \
        0000CB07... 786401... CAFD_00000B0A_000_115_002

The output does not include a DID, WriteDataByIdentifier service byte, or UDS
framing. The ``cryptography`` package is required.
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError as exc:  # pragma: no cover - depends on the local environment
    raise SystemExit("This script requires cryptography: pip install cryptography") from exc

from generate_security_response import (
    digest_bytes,
    find_key,
    parse_bootloader_id,
    parse_hex,
    pkcs8_rsa_numbers,
    reverse_words,
)


# AES key used to unwrap encrypted NCD signing-key XML records.
NCOD_XML_AES_KEY = bytes.fromhex("D6E333C540863829C622B439B7D9A6C6")
ZERO_IV = bytes(16)
SGBM_TYPE_CODES = {
    "HWEL": 0x01,
    "HWAP": 0x02,
    "HWFR": 0x03,
    "GWTB": 0x04,
    "CAFD": 0x05,
    "BTLD": 0x06,
    "FLSL": 0x07,
    "SWFL": 0x08,
    "SWFF": 0x09,
    "SWPF": 0x0A,
    "ONPS": 0x0B,
    "IBAD": 0x0C,
    "SWFK": 0x0D,
    "FAFP": 0x0F,
    "FCFA": 0x10,
}


def aes_cbc_decrypt(ciphertext: bytes) -> bytes:
    """Decrypt and unpad one NCD signing key using AES-CBC.

    Args:
        ciphertext: Whole-block AES ciphertext from the XML ``keyData`` field.

    Returns:
        The original signing-key bytes.

    Raises:
        ValueError: If the ciphertext length or PKCS#5/PKCS#7 padding is invalid.
    """
    if not ciphertext or len(ciphertext) % 16:
        raise ValueError("encrypted NCD key data is not a whole AES block")
    decryptor = Cipher(algorithms.AES(NCOD_XML_AES_KEY), modes.CBC(ZERO_IV)).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    padding_length = padded[-1]
    if not 1 <= padding_length <= 16 or padded[-padding_length:] != bytes([padding_length]) * padding_length:
        raise ValueError("invalid PKCS#5 padding in encrypted NCD key data")
    return padded[:-padding_length]


def parse_cafd_id(value: str) -> bytes:
    """Parse DID 0x3350 as raw hex or a ``CAFD_<id>_<a>_<b>_<c>`` label.

    The label's four version fields are decimal in the accepted notation and
    are encoded as single bytes. The resulting SGBM identifier is exactly eight
    bytes: one type byte, the four-byte ID, and three version bytes.

    Raises:
        ValueError: If either form is malformed or a version exceeds 255.
    """
    value = value.strip()
    match = re.fullmatch(
        r"CAFD_([0-9a-fA-F]{8})_(\d{3})_(\d{3})_(\d{3})", value, re.I
    )
    if match:
        versions = [int(part) for part in match.groups()[1:]]
        if any(version > 255 for version in versions):
            raise ValueError("CAFD version fields must be in the range 000..255")
        return bytes([SGBM_TYPE_CODES["CAFD"]]) + bytes.fromhex(match.group(1)) + bytes(versions)

    try:
        result = parse_hex(value, "DID 0x3350 payload")
    except ValueError as exc:
        raise ValueError(
            "DID 0x3350 must be eight hex bytes or CAFD_XXXXXXXX_xxx_xxx_xxx"
        ) from exc
    if len(result) != 8:
        raise ValueError("DID 0x3350 payload must contain exactly eight bytes")
    return result


def read_coding_payload(value: str, label: str) -> bytes:
    """Read hex text, or binary data when value starts with @."""
    if value.startswith("@"):
        path = Path(value[1:]).expanduser()
        data = path.read_bytes()
        if not data:
            raise ValueError(f"{label} file is empty: {path}")
        return data
    return parse_hex(value, label)


def generate_signature(
    xml_path: Path,
    bootloader_id: str,
    did_3300: bytes,
    did_3320: bytes,
    did_3350: bytes,
    key_bootloader_id: str | None = None,
) -> bytes:
    """Generate the complete DID 0x3351 signature payload.

    Args:
        xml_path: NCD signing-key XML file.
        bootloader_id: Active bootloader identifier in raw or labeled form.
        did_3300: Complete DID 0x3300 payload, excluding its DID.
        did_3320: Complete DID 0x3320 payload, excluding its DID.
        did_3350: Exactly eight bytes containing the SGBM coding identifier.
        key_bootloader_id: Optional parent/shared identifier used only to
            select the XML signing-key record.

    Returns:
        For RSA keys, a four-byte word count followed by the formatted
        signature. For symmetric keys, the digest bytes directly. UDS and DID
        framing are not included.

    Raises:
        ValueError: For malformed payloads, key records, digests, or an
            unsupported key type.
        OSError: If the XML file cannot be read.
        ET.ParseError: If the XML file cannot be parsed.
    """
    if len(did_3350) != 8:
        raise ValueError("DID 0x3350 payload must contain exactly eight bytes")

    parse_bootloader_id(bootloader_id)  # validate the active ID
    key_id_bytes = parse_bootloader_id(key_bootloader_id or bootloader_id)
    key_type, plain, encoded_key, digest_algorithm = find_key(xml_path, key_id_bytes)
    key_bytes = encoded_key if plain else aes_cbc_decrypt(encoded_key)
    # The active coding blocks are signed in DID order. DID 0x3351 itself and
    # UDS framing are excluded: 3300 || 3320 || 3350.
    signed_data = did_3300 + did_3320 + did_3350

    # D.E(byte[], F, false): this is G.E(...) followed by D's four-byte
    # RSA word-count framing and G's 32-bit-word reversal.
    if key_type >= 20:
        if key_type > 23:
            raise ValueError(f"unsupported RSA key type: {key_type}")
        modulus, exponent = pkcs8_rsa_numbers(key_bytes)
        digest = digest_bytes(digest_algorithm, signed_data)
        modulus_bytes = modulus.bit_length() // 8
        if len(digest) > modulus_bytes:
            raise ValueError("digest is too large for the RSA modulus")
        block = (digest + bytes(modulus_bytes - len(digest)))[::-1]
        raw_signature = pow(int.from_bytes(block, "big"), exponent, modulus).to_bytes(
            modulus_bytes, "big"
        )
        return (len(raw_signature) // 4).to_bytes(4, "big") + reverse_words(raw_signature)

    # G.E() symmetric branch: Digest(key || input || key), without RSA framing.
    return digest_bytes(digest_algorithm, key_bytes + signed_data + key_bytes)


def main() -> int:
    """Parse command-line arguments and print the 0x3351 payload."""
    parser = argparse.ArgumentParser(
        description="Generate the 0x3351 payload from DIDs 0x3300, 0x3320, and 0x3350.",
        epilog=(
            "Payload arguments may be hexadecimal or @binary-file. DID 0x3350 "
            "also accepts CAFD_XXXXXXXX_xxx_xxx_xxx."
        ),
    )
    parser.add_argument("ncod_keys_xml", type=Path, help="path to ncod-sig-keys.xml")
    parser.add_argument(
        "bootloader_id",
        help="four-byte ID, btld-XXXXXXXX-xx.xx.xx, or BTLD_XXXXXXXX_xxx_xxx_xxx",
    )
    parser.add_argument("did_3300", help="hexadecimal DID 0x3300 payload or @file")
    parser.add_argument("did_3320", help="hexadecimal DID 0x3320 payload or @file")
    parser.add_argument("did_3350", help="hexadecimal DID 0x3350 payload or CAFD label")
    parser.add_argument(
        "--key-bootloader-id",
        help="XML NCD key-domain ID when it differs from the active bootloader",
    )
    args = parser.parse_args()

    try:
        did_3300 = read_coding_payload(args.did_3300, "DID 0x3300 payload")
        did_3320 = read_coding_payload(args.did_3320, "DID 0x3320 payload")
        did_3350 = (
            Path(args.did_3350[1:]).expanduser().read_bytes()
            if args.did_3350.startswith("@")
            else parse_cafd_id(args.did_3350)
        )
        signature = generate_signature(
            args.ncod_keys_xml,
            args.bootloader_id,
            did_3300,
            did_3320,
            did_3350,
            args.key_bootloader_id,
        )
    except (OSError, ET.ParseError, ValueError) as exc:
        parser.error(str(exc))

    print(signature.hex().upper())
    return 0


if __name__ == "__main__":
    sys.exit(main())
