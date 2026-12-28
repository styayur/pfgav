"""Independent read-only verifier for the observed solid NSIS LZMA layout."""
import hashlib
import lzma
import struct
import zlib

LIMIT = 512 * 1024 * 1024
SIGNATURE = b"\xef\xbe\xad\xdeNullsoftInst"


def blocks(data):
    """Key records by their offset after the header, including unnamed records."""
    start = data.find(SIGNATURE) - 4
    if start < 512 or start % 512 or len(data) < start + 37:
        raise ValueError("unsupported NSIS stub")
    flags, header, length = struct.unpack_from("<I16xII", data, start)
    end = start + length
    if flags or length < 37 or end > len(data):
        raise ValueError("unsupported NSIS header")
    view = memoryview(data)
    if zlib.crc32(view[512:end-4]) != struct.unpack_from("<I", data, end-4)[0]:
        raise ValueError("NSIS CRC")
    props, dictionary = struct.unpack_from("<BI", data, start + 28)
    if props != 0x5d or not 4096 <= dictionary <= 64 * 1024 * 1024:
        raise ValueError("unsupported NSIS compression")
    stream = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[
        dict(id=lzma.FILTER_LZMA1, dict_size=dictionary, lc=3, lp=0, pb=2)])
    raw = memoryview(stream.decompress(view[start+33:end-4], max_length=LIMIT+1))
    if (len(raw) > LIMIT or not stream.eof or stream.unused_data or not header
            or header + 4 >= len(raw) or struct.unpack_from("<I", raw)[0] != header):
        raise ValueError("incomplete solid stream")
    records = {}
    cursor = header + 4
    while cursor < len(raw):
        if len(records) >= 256 or cursor + 4 > len(raw):
            raise ValueError("invalid record count or length")
        size = struct.unpack_from("<I", raw, cursor)[0]
        if cursor + 4 + size > len(raw):
            raise ValueError("truncated NSIS data")
        records[cursor-header-4] = (size, hashlib.sha256(raw[cursor+4:cursor+4+size]).hexdigest())
        cursor += 4 + size
    return records


def reconcile(records, named):
    """Require every named byte stream to match one record and bound any listing gap."""
    if not named or not records:
        raise ValueError("missing records")
    offsets = sorted(named)
    for i, offset in enumerate(offsets):
        actual, digest, estimate = named[offset]
        if records.get(offset) != (actual, digest):
            raise ValueError("NSIS member digest mismatch")
        if estimate is not None and estimate != actual:
            if i + 1 == len(offsets) or offset + 4 + estimate != offsets[i + 1]:
                raise ValueError("unexplained NSIS size discrepancy")
            gap = sum(4 + size for pos, (size, _) in records.items() if offset < pos < offsets[i + 1])
            if gap <= 0 or gap + actual != estimate:
                raise ValueError("unaccounted NSIS bytes")
    return {offset: row for offset, row in records.items() if offset not in named}
