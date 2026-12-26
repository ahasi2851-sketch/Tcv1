"""Chat message decoder: field 5 -> 1 uid, 2 chat id, 3 chat type, 4 text, 9.1 nickname."""
from types import SimpleNamespace


class DecodeWhisper:
    def ParseFromString(self, packet):
        data = _raw_field(packet, 5)
        if not data:
            raise ValueError("not a chat packet")
        self.Data = SimpleNamespace(
            uid=_number(data, 1), Chat_ID=_number(data, 2), chat_type=_number(data, 3),
            msg=_text(data, 4),
            Details=SimpleNamespace(Nickname=_text(_raw_field(data, 9), 1) or "Player"))


def _varint(buf, pos):
    value = shift = 0
    while True:
        byte = buf[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7


def _scan(buf):
    pos = 0
    while pos < len(buf):
        tag, pos = _varint(buf, pos)
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            value, pos = _varint(buf, pos)
        elif wire in (1, 2, 5):
            if wire == 2:
                size, pos = _varint(buf, pos)
            else:
                size = 8 if wire == 1 else 4
            value = buf[pos:pos + size]
            pos += size
        else:
            raise ValueError("bad wire type")
        yield field, wire, value


def _find(buf, wanted, wire, default):
    for field, kind, value in _scan(buf):
        if field == wanted and kind == wire:
            return value
    return default


def _number(buf, n):
    return _find(buf, n, 0, 0)


def _raw_field(buf, n):
    return _find(buf, n, 2, b"")


def _text(buf, n):
    return _raw_field(buf, n).decode("utf-8", "ignore")
