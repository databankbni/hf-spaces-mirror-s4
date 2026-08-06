"""Object-level view over the low-level :mod:`bm3.codec` tree.

A BeatMaker3 object is a length-delimited message shaped like::

    f1 = <TypeName>                        # e.g. "Scene", "AudioPattern"
    f2 = { f1=<PropName>, f2=<double> | f3=<bytes/str> }   # repeated, one per property
    f4 = { f1..f8 = varint }               # repeated, reference/slot tuples
    ... (other repeated fields hold nested child objects)

Property *values* are stored by name, so editing needs no global id table:
numeric values live in ``f2`` as a little-endian float64, string/blob values in
``f3``. This module wraps that convention in :class:`Obj` for convenient reads
and writes while preserving byte-exact round-tripping via the underlying Fields.
"""
from __future__ import annotations

import struct
from typing import Iterator, List, Optional

from .codec import (
    Bm3File,
    Field,
    WIRE_FIXED64,
    WIRE_LEN,
)

TYPE_FIELD = 1
PROP_FIELD = 2   # repeated property messages
REF_FIELD = 4    # repeated reference tuples


def f64(value: float) -> bytes:
    return struct.pack("<d", value)


def read_f64(b: bytes) -> float:
    return struct.unpack("<d", b)[0]


class Obj:
    """Thin wrapper around a length-delimited Field that is an object message."""

    def __init__(self, field: Field):
        assert field.wtype == WIRE_LEN and field.parsed, "not a parsed object"
        self.field = field

    # -- identity -----------------------------------------------------
    @property
    def type_name(self) -> Optional[str]:
        for c in self.field.children:
            if c.fnum == TYPE_FIELD and c.wtype == WIRE_LEN:
                try:
                    return c.data.decode("utf-8")
                except UnicodeDecodeError:
                    return None
        return None

    # -- property access ----------------------------------------------
    def _prop_msg(self, name: str) -> Optional[Field]:
        for c in self.field.children:
            if c.fnum == PROP_FIELD and c.parsed and c.children:
                first = c.children[0]
                if first.fnum == 1 and first.wtype == WIRE_LEN and first.data == name.encode():
                    return c
        return None

    def get_num(self, name: str) -> Optional[float]:
        msg = self._prop_msg(name)
        if not msg:
            return None
        for c in msg.children:
            if c.fnum == 2 and c.wtype == WIRE_FIXED64:
                return read_f64(c.fixed)
        return None

    def get_str(self, name: str) -> Optional[str]:
        msg = self._prop_msg(name)
        if not msg:
            return None
        for c in msg.children:
            if c.fnum == 3 and c.wtype == WIRE_LEN:
                try:
                    return c.data.decode("utf-8")
                except UnicodeDecodeError:
                    return None
        return None

    def set_num(self, name: str, value: float) -> None:
        msg = self._prop_msg(name)
        if not msg:
            raise KeyError(f"no numeric property {name!r} on {self.type_name}")
        for c in msg.children:
            if c.fnum == 2 and c.wtype == WIRE_FIXED64:
                c.fixed = f64(value)
                return
        raise KeyError(f"property {name!r} is not numeric")

    def set_str(self, name: str, value: str) -> None:
        msg = self._prop_msg(name)
        if not msg:
            raise KeyError(f"no string property {name!r} on {self.type_name}")
        for c in msg.children:
            if c.fnum == 3 and c.wtype == WIRE_LEN:
                data = value.encode("utf-8")
                c.data = data
                c.children = None  # value is opaque bytes, not a sub-message
                return
        raise KeyError(f"property {name!r} is not a string")

    def props(self) -> dict:
        out = {}
        for c in self.field.children:
            if c.fnum == PROP_FIELD and c.parsed and c.children:
                first = c.children[0]
                if first.fnum == 1 and first.wtype == WIRE_LEN:
                    key = first.data.decode("utf-8", "replace")
                    val = self.get_num(key)
                    if val is None:
                        val = self.get_str(key)
                    out[key] = val
        return out

    # -- nested child objects -----------------------------------------
    def child_objects(self) -> Iterator["Obj"]:
        """Yield every descendant object message (depth-first, incl. self's kids)."""
        for c in self.field.children:
            if c.fnum in (TYPE_FIELD, PROP_FIELD, REF_FIELD):
                continue
            yield from _walk_objects(c)


def _walk_objects(field: Field) -> Iterator[Obj]:
    if field.wtype != WIRE_LEN or not field.parsed:
        return
    kids = field.children
    if kids and kids[0].fnum == TYPE_FIELD and kids[0].wtype == WIRE_LEN:
        try:
            kids[0].data.decode("utf-8")
            yield Obj(field)
        except UnicodeDecodeError:
            pass
    for c in kids:
        yield from _walk_objects(c)


class Document:
    """Whole `.bm3` document with convenient object traversal."""

    def __init__(self, bm3: Bm3File):
        self.bm3 = bm3

    @classmethod
    def load(cls, path: str) -> "Document":
        return cls(Bm3File.load(path))

    @classmethod
    def parse(cls, data: bytes) -> "Document":
        return cls(Bm3File.parse(data))

    def save(self, path: str) -> None:
        self.bm3.save(path)

    def encode(self) -> bytes:
        return self.bm3.encode()

    def all_objects(self) -> Iterator[Obj]:
        for top in self.bm3.fields:
            yield from _walk_objects(top)

    def objects_of_type(self, type_name: str) -> List[Obj]:
        return [o for o in self.all_objects() if o.type_name == type_name]

    def find_first(self, type_name: str) -> Optional[Obj]:
        for o in self.all_objects():
            if o.type_name == type_name:
                return o
        return None
