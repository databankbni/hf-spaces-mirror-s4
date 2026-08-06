"""Low-level codec for the BeatMaker3 `.bm3` container.

The file is a protobuf-style stream:
  * a 4-byte magic ``3PMB``
  * a sequence of protobuf fields (varint tag = field_num<<3 | wire_type)

Wire types used: 0 (varint), 1 (fixed64), 2 (length-delimited), 5 (fixed32).

We model the stream as a tree of :class:`Field`. Length-delimited fields are
*optionally* parsed into child fields. To guarantee a byte-exact round-trip we
only keep a length-delimited field "parsed" when re-encoding its children
reproduces the original body byte-for-byte; otherwise we keep the raw bytes.
Because every level is verified locally, the whole file round-trips exactly as
long as the original uses canonical (minimal) varints -- which BeatMaker3 does.
"""
from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import List, Optional

MAGIC = b"3PMB"

WIRE_VARINT = 0
WIRE_FIXED64 = 1
WIRE_LEN = 2
WIRE_FIXED32 = 5


class DecodeError(Exception):
    pass


# ---------------------------------------------------------------- varint

def read_varint(data: bytes, i: int):
    shift = 0
    result = 0
    start = i
    while True:
        if i >= len(data):
            raise DecodeError(f"varint overran buffer at {start}")
        b = data[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
        if shift > 70:
            raise DecodeError(f"varint too long at {start}")
    return result, i


def write_varint(n: int) -> bytes:
    if n < 0:
        raise ValueError("varint must be non-negative")
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


# ---------------------------------------------------------------- Field

@dataclass
class Field:
    fnum: int
    wtype: int
    # exactly one of these is meaningful depending on wtype:
    varint: int = 0                       # WIRE_VARINT
    fixed: bytes = b""                    # WIRE_FIXED64 / WIRE_FIXED32 (raw)
    data: bytes = b""                     # WIRE_LEN, opaque bytes
    children: Optional[List["Field"]] = None  # WIRE_LEN, parsed sub-message

    @property
    def parsed(self) -> bool:
        return self.children is not None

    def clone(self) -> "Field":
        """Deep copy, so a cloned subtree can be mutated independently."""
        return Field(
            fnum=self.fnum,
            wtype=self.wtype,
            varint=self.varint,
            fixed=self.fixed,
            data=self.data,
            children=[c.clone() for c in self.children] if self.parsed else None,
        )

    def encode(self) -> bytes:
        tag = write_varint((self.fnum << 3) | self.wtype)
        if self.wtype == WIRE_VARINT:
            return tag + write_varint(self.varint)
        if self.wtype == WIRE_FIXED64:
            assert len(self.fixed) == 8, self.fixed
            return tag + self.fixed
        if self.wtype == WIRE_FIXED32:
            assert len(self.fixed) == 4, self.fixed
            return tag + self.fixed
        if self.wtype == WIRE_LEN:
            body = encode_stream(self.children) if self.parsed else self.data
            return tag + write_varint(len(body)) + body
        raise DecodeError(f"cannot encode wire type {self.wtype}")


def decode_stream(data: bytes, start: int = 0, end: Optional[int] = None) -> List[Field]:
    """Decode a run of protobuf fields covering exactly [start, end)."""
    if end is None:
        end = len(data)
    fields: List[Field] = []
    i = start
    while i < end:
        tag, i = read_varint(data, i)
        fnum = tag >> 3
        wtype = tag & 0x7
        if fnum == 0:
            raise DecodeError(f"field number 0 at {i}")
        if wtype == WIRE_VARINT:
            val, i = read_varint(data, i)
            fields.append(Field(fnum, wtype, varint=val))
        elif wtype == WIRE_FIXED64:
            if i + 8 > end:
                raise DecodeError("fixed64 overran")
            fields.append(Field(fnum, wtype, fixed=data[i:i + 8]))
            i += 8
        elif wtype == WIRE_FIXED32:
            if i + 4 > end:
                raise DecodeError("fixed32 overran")
            fields.append(Field(fnum, wtype, fixed=data[i:i + 4]))
            i += 4
        elif wtype == WIRE_LEN:
            ln, i = read_varint(data, i)
            if i + ln > end:
                raise DecodeError("length-delimited overran")
            body = data[i:i + ln]
            i += ln
            f = Field(fnum, wtype, data=body)
            _maybe_parse(f, body)
            fields.append(f)
        else:
            raise DecodeError(f"unsupported wire type {wtype} at {i}")
    if i != end:
        raise DecodeError(f"stream ended at {i}, expected {end}")
    return fields


def _maybe_parse(f: Field, body: bytes) -> None:
    """Try to parse body as a sub-message; keep it only if it round-trips."""
    if not body:
        return
    try:
        children = decode_stream(body, 0, len(body))
    except DecodeError:
        return
    if encode_stream(children) == body:
        f.children = children
        # keep .data too as a fallback; encode() prefers children when parsed


def encode_stream(fields: List[Field]) -> bytes:
    return b"".join(f.encode() for f in fields)


# ---------------------------------------------------------------- file

@dataclass
class Bm3File:
    fields: List[Field] = dc_field(default_factory=list)

    @classmethod
    def parse(cls, data: bytes) -> "Bm3File":
        if data[:4] != MAGIC:
            raise DecodeError(f"bad magic {data[:4]!r}")
        return cls(fields=decode_stream(data, 4, len(data)))

    def encode(self) -> bytes:
        return MAGIC + encode_stream(self.fields)

    @classmethod
    def load(cls, path: str) -> "Bm3File":
        with open(path, "rb") as fh:
            return cls.parse(fh.read())

    def save(self, path: str) -> None:
        with open(path, "wb") as fh:
            fh.write(self.encode())
