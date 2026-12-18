#!/usr/bin/env python3
"""Generate a UDS SecurityAccess send-key payload.

The command reads an authentication-key XML file, selects a key by the active
bootloader identifier, and calculates the response for an ECU seed. Encrypted
XML key material is decrypted with AES-CBC before use. RSA keys produce a
word-count-prefixed signature; symmetric keys produce a raw digest.

Examples::

    python generate_security_response.py authentication-keys.xml \
        00001A83 D6A480000D340851

    python generate_security_response.py authentication-keys.xml \
        BTLD_00001A90_060_000_001 74A6D0018E0B6C0F \
        --key-bootloader-id 00001A83

The output is uppercase hexadecimal payload data only. It does not include the
UDS service byte, subfunction byte, or a positive-response code, and it does
not communicate with a vehicle. The ``cryptography`` package is required.

This utility performs low-level security operations.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError as exc:  # pragma: no cover - depends on the local environment
    raise SystemExit("This script requires cryptography: pip install cryptography") from exc


# AES key and IV used to unwrap encrypted authentication-key XML records.
AUTH_XML_AES_KEY = bytes.fromhex("C26E0E82B5D42F15715C3701EF46EB0E")
ZERO_IV = bytes(16)


def parse_hex(value: str, label: str) -> bytes:
    """Decode nonempty hex bytes, allowing common separators and a 0x prefix."""
    compact = re.sub(r"[\s:_-]", "", value.strip())
    if compact.lower().startswith("0x"):
        compact = compact[2:]
    if len(compact) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", compact):
        raise ValueError(f"invalid {label}: expected hexadecimal bytes")
    return bytes.fromhex(compact)


def parse_bootloader_id(value: str) -> bytes:
    """Read the four-byte ID from a BTLD label or raw hex bytes."""
    value = value.strip()
    match = re.fullmatch(
        r"(?:btld[-_])?([0-9a-fA-F]{8})(?:-\d{2}\.\d{2}\.\d{2}|_\d{3}_\d{3}_\d{3})?",
        value,
        re.I,
    )
    if match:
        return bytes.fromhex(match.group(1))

    try:
        id_bytes = parse_hex(value, "bootloader ID")
    except ValueError as exc:
        raise ValueError(
            "bootloader ID must be 8 hex digits, BTLD-XXXXXXXX-xx.xx.xx, "
            "or BTLD_XXXXXXXX_xxx_xxx_xxx"
        ) from exc
    if len(id_bytes) != 4:
        raise ValueError("bootloader ID must contain exactly four bytes")
    return id_bytes


def aes_cbc_decrypt(ciphertext: bytes) -> bytes:
    """Decrypt and unpad one authentication key using AES-CBC.

    Args:
        ciphertext: Whole-block AES ciphertext from the XML ``keyData`` field.

    Returns:
        The original key bytes after PKCS#5/PKCS#7 padding is removed.

    Raises:
        ValueError: If the ciphertext length or padding is invalid.
    """
    if not ciphertext or len(ciphertext) % 16:
        raise ValueError("encrypted key data is not a whole AES block")
    decryptor = Cipher(algorithms.AES(AUTH_XML_AES_KEY), modes.CBC(ZERO_IV)).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    padding_length = padded[-1]
    if not 1 <= padding_length <= 16 or padded[-padding_length:] != bytes([padding_length]) * padding_length:
        raise ValueError("invalid PKCS#5 padding in encrypted key data")
    return padded[:-padding_length]


def der_read(data: bytes, offset: int) -> tuple[int, bytes, int]:
    """Read one DER TLV value.

    Args:
        data: Complete DER-encoded byte string.
        offset: Offset of the next TLV header.

    Returns:
        A tuple of ``(tag, value, next_offset)``.

    Raises:
        ValueError: If the encoded length is malformed or truncated.
    """
    if offset + 2 > len(data):
        raise ValueError("truncated DER data")
    tag = data[offset]
    length_byte = data[offset + 1]
    offset += 2
    if length_byte & 0x80:
        count = length_byte & 0x7F
        if count == 0 or offset + count > len(data):
            raise ValueError("invalid DER length")
        length = int.from_bytes(data[offset : offset + count], "big")
        offset += count
    else:
        length = length_byte
    end = offset + length
    if end > len(data):
        raise ValueError("truncated DER value")
    return tag, data[offset:end], end


def pkcs8_rsa_numbers(encoded: bytes) -> tuple[int, int]:
    """Extract the RSA modulus and private exponent from PKCS#8 data.

    The expected structure is a PKCS#8 private-key wrapper containing a
    PKCS#1 RSA private key. The parser validates the outer structure and does
    not perform cryptographic validation of every RSA factor.

    Returns:
        The positive modulus ``n`` and private exponent ``d``.

    Raises:
        ValueError: If the DER structure or RSA integers are invalid.
    """
    tag, outer, end = der_read(encoded, 0)
    if tag != 0x30 or end != len(encoded):
        raise ValueError("invalid PKCS#8 RSA key")

    offset = 0
    tag, _, offset = der_read(outer, offset)  # version
    tag, _, offset = der_read(outer, offset)  # AlgorithmIdentifier
    if tag != 0x30:
        raise ValueError("invalid PKCS#8 AlgorithmIdentifier")
    tag, private_der, offset = der_read(outer, offset)
    if tag != 0x04 or offset != len(outer):
        raise ValueError("invalid PKCS#8 private key field")

    tag, pkcs1, end = der_read(private_der, 0)
    if tag != 0x30 or end != len(private_der):
        raise ValueError("invalid RSA private key")
    offset = 0
    for _ in range(2):  # version, modulus
        tag, value, offset = der_read(pkcs1, offset)
        if tag != 0x02:
            raise ValueError("invalid RSA private key integer")
        if _ == 1:
            modulus = int.from_bytes(value, "big")
    tag, _, offset = der_read(pkcs1, offset)  # public exponent (not used)
    tag, private_exponent, offset = der_read(pkcs1, offset)
    if tag != 0x02:
        raise ValueError("invalid RSA private exponent")
    exponent = int.from_bytes(private_exponent, "big")
    if modulus <= 0 or exponent <= 0:
        raise ValueError("invalid RSA modulus or private exponent")
    return modulus, exponent


def find_key(xml_path: Path, bootloader_id: bytes) -> tuple[int, bool, bytes, str]:
    """Find and decode one key record from an authentication XML file.

    Args:
        xml_path: Path to the XML key database.
        bootloader_id: Four-byte identifier used to select the ``BL_ID``.

    Returns:
        ``(key_type, is_plaintext, encoded_key, digest_algorithm)``. When
        ``is_plaintext`` is false, ``encoded_key`` is still encrypted.

    Raises:
        ValueError: If no key matches or the selected record is malformed.
        ET.ParseError: If the XML document is malformed.
        OSError: If ``xml_path`` cannot be read.
    """
    wanted = bootloader_id.hex().upper()
    root = ET.parse(xml_path).getroot()
    for entry in root:
        children = {child.tag.rsplit("}", 1)[-1]: child for child in entry}
        bl_id = children.get("BL_ID")
        key_data = children.get("keyData")
        if bl_id is None or key_data is None:
            continue
        match = re.fullmatch(r"btld-([0-9a-fA-F]{8})-.*", (bl_id.text or "").strip())
        if match and match.group(1).upper() == wanted:
            try:
                key_type = int(key_data.attrib["type"])
            except (KeyError, ValueError) as exc:
                raise ValueError(f"key {wanted} has an invalid type") from exc
            plain_text = entry.attrib.get("plain", "false").strip().lower() == "true"
            encoded = parse_hex(key_data.text or "", "key data")
            digest = key_data.attrib.get("digestAlg", "MD5")
            return key_type, plain_text, encoded, digest
    raise ValueError(f"no authentication key for bootloader ID {wanted}")


def digest_bytes(name: str, data: bytes) -> bytes:
    """Hash ``data`` using an XML digest name.

    Common spellings such as ``SHA-256`` and ``SHA_256`` are normalized.
    Supported algorithms are MD5 and SHA-1, SHA-224, SHA-256, SHA-384, and
    SHA-512.
    """
    normalized = re.sub(r"[-_/]", "", name.strip()).lower()
    aliases = {
        "md5": "md5",
        "sha1": "sha1",
        "sha224": "sha224",
        "sha256": "sha256",
        "sha384": "sha384",
        "sha512": "sha512",
    }
    if normalized not in aliases:
        raise ValueError(f"unsupported digest algorithm: {name}")
    return hashlib.new(aliases[normalized], data).digest()


def reverse_words(data: bytes) -> bytes:
    """Reverse the order of 4-byte words without reversing bytes in a word."""
    if len(data) % 4:
        raise ValueError("RSA signature length is not a multiple of four bytes")
    return b"".join(data[offset : offset + 4] for offset in range(len(data) - 4, -1, -4))


def generate_response(
    xml_path: Path,
    bootloader_id: str,
    seed: bytes,
    key_bootloader_id: str | None = None,
) -> bytes:
    """Generate the complete payload bytes for a send-key request.

    Args:
        xml_path: Authentication-key XML file.
        bootloader_id: Active identifier, accepted in raw hexadecimal or a
            supported BTLD label form.
        seed: ECU seed bytes exactly as received, excluding UDS framing.
        key_bootloader_id: Optional identifier of a parent/shared key record.

    Returns:
        An RSA response with its four-byte word-count prefix, or a raw digest
        for a symmetric key. No UDS service or subfunction bytes are included.

    The active bootloader ID is always included in the cryptographic input,
    even when ``key_bootloader_id`` selects a different XML key record.

    Raises:
        ValueError: For malformed IDs, keys, digests, or unsupported key types.
        OSError: If the XML file cannot be read.
        ET.ParseError: If the XML file cannot be parsed.
    """
    id_bytes = parse_bootloader_id(bootloader_id)
    key_id_bytes = (
        parse_bootloader_id(key_bootloader_id) if key_bootloader_id else id_bytes
    )
    key_type, plain, encoded_key, digest_algorithm = find_key(xml_path, key_id_bytes)
    key_bytes = encoded_key if plain else aes_cbc_decrypt(encoded_key)

    # G.E() input in D.E(seed, F, id): FF FF FF FF || BL_ID || seed.
    signed_data = b"\xFF" * 4 + id_bytes + seed

    if key_type >= 20:
        if key_type > 23:
            raise ValueError(f"unsupported RSA key type: {key_type}")
        modulus, exponent = pkcs8_rsa_numbers(key_bytes)
        digest = digest_bytes(digest_algorithm, signed_data)
        modulus_bytes = modulus.bit_length() // 8
        block = (digest + bytes(modulus_bytes - len(digest)))[::-1]
        raw_signature = pow(int.from_bytes(block, "big"), exponent, modulus).to_bytes(modulus_bytes, "big")
        # D.h(): 4-byte word-count prefix followed by the signature in reversed words.
        return (len(raw_signature) // 4).to_bytes(4, "big") + reverse_words(raw_signature)

    # G.E() symmetric branch: Digest(key || input || key).
    return digest_bytes(digest_algorithm, key_bytes + signed_data + key_bytes)


def main() -> int:
    """Parse command-line arguments and print the generated payload."""
    parser = argparse.ArgumentParser(
        description="Print a UDS send-key payload as uppercase hexadecimal.",
        epilog=(
            "The result contains payload bytes only; UDS service and "
            "subfunction bytes are not added."
        ),
    )
    parser.add_argument("auth_keys_xml", type=Path, help="path to the authentication XML file")
    parser.add_argument(
        "bootloader_id",
        help=(
            "four-byte hex ID, btld-XXXXXXXX-xx.xx.xx, or BTLD_XXXXXXXX_xxx_xxx_xxx; "
            "version suffixes are ignored"
        ),
    )
    parser.add_argument("seed", help="hexadecimal ECU seed bytes")
    parser.add_argument(
        "--key-bootloader-id",
        help=(
            "XML key-domain ID to use when it differs from the active bootloader; "
            "the active bootloader ID is still included in the signed input"
        ),
    )
    args = parser.parse_args()

    try:
        seed = parse_hex(args.seed, "seed")
        response = generate_response(
            args.auth_keys_xml,
            args.bootloader_id,
            seed,
            args.key_bootloader_id,
        )
    except (OSError, ET.ParseError, ValueError) as exc:
        parser.error(str(exc))
    print(response.hex().upper())
    return 0


if __name__ == "__main__":
    sys.exit(main())
