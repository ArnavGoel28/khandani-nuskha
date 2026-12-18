"""Read a video's real length from its own header, without downloading it.

MP4 and MOV (every phone records one of these) share one layout: a list of boxes, each starting
with a 4-byte size and a 4-byte type. The `moov` box holds `mvhd`, which stores the length as
duration / timescale. We hop from box header to box header with small range reads, so a 200 MB
video costs a handful of tiny S3 GETs. The browser's own figure for the length is never trusted:
Transcribe bills by the real one.
"""
import struct

MAX_BOXES = 64                 # a real file has a few top-level boxes; more means junk
MOOV_PEEK = 64 * 1024          # mvhd is normally the first thing inside moov


class NotAVideo(ValueError):
    pass


def video_info(read, size):
    """read(offset, length) -> bytes. Returns (seconds, kind) where kind is "mp4" or "mov"."""
    pos, kind = 0, None
    for _ in range(MAX_BOXES):
        if pos + 8 > size:
            break
        head = read(pos, 16)
        box_size, box_type = struct.unpack(">I4s", head[:8])
        header = 8
        if box_size == 1:                                  # 64-bit size follows
            box_size = struct.unpack(">Q", head[8:16])[0]
            header = 16
        elif box_size == 0:                                # runs to the end of the file
            box_size = size - pos
        if box_size < header:
            raise NotAVideo("broken video file")
        if pos == 0:
            if box_type != b"ftyp":
                raise NotAVideo("only MP4 and MOV videos are supported")
            kind = "mov" if head[8:12] == b"qt  " else "mp4"
        if box_type == b"moov":
            body = read(pos + header, min(box_size - header, MOOV_PEEK))
            return _mvhd_seconds(body), kind
        pos += box_size
    raise NotAVideo("couldn't find the video's length")


def _mvhd_seconds(moov):
    pos = 0
    while pos + 8 <= len(moov):
        box_size, box_type = struct.unpack(">I4s", moov[pos:pos + 8])
        if box_type == b"mvhd":
            body = moov[pos + 8:]
            if body[0] == 1:                               # version 1: 64-bit times
                timescale, duration = struct.unpack(">IQ", body[20:32])
            else:
                timescale, duration = struct.unpack(">II", body[12:20])
            if not timescale:
                raise NotAVideo("broken video file")
            return duration / timescale
        if box_size < 8:
            break
        pos += box_size
    raise NotAVideo("couldn't find the video's length")
