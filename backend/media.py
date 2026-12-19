"""Read the real length of the sound the browser uploads.

The browser keeps the video and sends only its sound: 16 kHz mono 16-bit PCM WAV, about 1.9 MB a
minute instead of 20+ MB of video. The length comes from the file's size, not from anything the
browser says, because Transcribe bills by the real length.
"""
import struct

RATE = 16000
BYTES_PER_S = RATE * 2         # mono, 16-bit
HEADER = 44


class BadAudio(ValueError):
    pass


def wav_seconds(head, size):
    """head: the file's first 44 bytes; size: its full size. Accepts only the exact format the browser writes."""
    if len(head) < HEADER or head[:4] != b"RIFF" or head[8:16] != b"WAVEfmt " or head[36:40] != b"data":
        raise BadAudio("the upload isn't the sound file this app makes")
    fmt_size, fmt, channels, rate, _, _, bits = struct.unpack("<IHHIIHH", head[16:36])
    if (fmt_size, fmt, channels, rate, bits) != (16, 1, 1, RATE, 16):
        raise BadAudio("the upload isn't the sound file this app makes")
    return (size - HEADER) / BYTES_PER_S
