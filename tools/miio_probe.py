"""
miIO probe / validator for chunmi.pre_cooker.eh1 (and other miIO devices).

Without a token it only performs the unencrypted "hello" handshake, which
returns the device ID (DID) and current timestamp - the DID is not secret.

With a token it also sends an encrypted get_prop request and prints the
returned properties, so you can verify the token BEFORE adding the
integration in Home Assistant.

Usage:
  py -3 tools/miio_probe.py --host <COOKER_IP>
  py -3 tools/miio_probe.py --host <COOKER_IP> --token <32 hex chars>

Never paste a real token into an issue, a commit, or a chat message.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import struct
import sys
import time

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

HELLO_PACKET = bytes.fromhex(
    "21310020ffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
)

PROPS = [
    "status",
    "s_cook1",
    "temp",
    "t_left",
    "t_kw",
    "t_pre",
    "menu",
    "t_cook",
    "kpa",
    "c_lock",
    "c_status",
]


def hello(host: str, port: int, timeout: float = 3.0) -> dict:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        s.sendto(HELLO_PACKET, (host, port))
        data, addr = s.recvfrom(1024)
    if len(data) < 32 or data[:2] != b"\x21\x31":
        raise RuntimeError(f"Unexpected hello response from {addr}: {data[:8].hex()}")
    _, _, _, did, stamp = struct.unpack(">2sHIII", data[:16])
    return {"address": addr[0], "did": did, "stamp": stamp}


def encrypted_request(host: str, port: int, token: bytes, did: int,
                      stamp: int, method: str, params: list,
                      timeout: float = 3.0):
    key = hashlib.md5(token).digest()
    iv = hashlib.md5(key + token).digest()

    payload = json.dumps({"id": 1, "method": method, "params": params}).encode()
    pad_len = 16 - (len(payload) % 16)
    padded = payload + bytes([pad_len]) * pad_len
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ciphertext = enc.update(padded) + enc.finalize()

    header = bytearray(32)
    header[0:2] = b"\x21\x31"
    header[2:4] = struct.pack(">H", 32 + len(ciphertext))
    header[8:12] = struct.pack(">I", did)
    header[12:16] = struct.pack(">I", stamp + 1)
    header[16:32] = hashlib.md5(bytes(header[:16]) + token + ciphertext).digest()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        s.sendto(bytes(header) + ciphertext, (host, port))
        data, _ = s.recvfrom(4096)

    if len(data) <= 32 or data[:2] != b"\x21\x31":
        raise RuntimeError("No valid encrypted response (wrong token or device busy)")

    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    plain = dec.update(data[32:]) + dec.finalize()
    pad = plain[-1]
    if 1 <= pad <= 16:
        plain = plain[:-pad]
    return json.loads(plain.decode("utf-8", errors="ignore"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, default=54321)
    ap.add_argument("--token", default="")
    args = ap.parse_args()

    try:
        info = hello(args.host, args.port)
    except Exception as exc:
        print(f"HELLO failed: {exc}")
        print("Check that the device is powered on, on the same LAN, and UDP 54321 is not blocked.")
        return 1

    print(f"HELLO ok: {info['address']}  DID={info['did']}  stamp={info['stamp']}")

    if not args.token:
        print("\nDID is enough to leave the 'Device DID' field empty in HA (it is read from handshake).")
        print("Provide --token <32 hex> to verify the token and read properties.")
        return 0

    token_hex = args.token.strip().lower().replace(" ", "")
    try:
        token = bytes.fromhex(token_hex)
    except ValueError:
        print("Token must be 32 hex characters.")
        return 2
    if len(token) != 16:
        print(f"Token must be 16 bytes (32 hex chars), got {len(token)} bytes.")
        return 2

    try:
        resp = encrypted_request(args.host, args.port, token, info["did"],
                                 info["stamp"], "get_prop", ["status"])
    except Exception as exc:
        print(f"Encrypted request failed: {exc}")
        print("Most likely the token is wrong, or the device rejects local access.")
        return 1

    print(f"get_prop(status) -> {resp}")
    if not resp.get("result") or resp.get("error"):
        print("Device answered but the call was rejected:", resp)
        return 1

    props = {}
    for prop in PROPS:
        try:
            r = encrypted_request(args.host, args.port, token, info["did"],
                                  info["stamp"], "get_prop", [prop])
            result = r.get("result")
            props[prop] = result[0] if isinstance(result, list) and result else result
        except Exception as exc:
            props[prop] = f"<error: {exc}>"
        time.sleep(0.05)

    print("\nProperties:")
    for k, v in props.items():
        print(f"  {k:10s} = {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
