"""One bounded file-size policy for every existing connector and future profile."""
MAX_GCODE_BYTES=512_000_000
LEGACY_TEXT_BYTES=100_000_000
MAX_CAPTURE_BYTES=MAX_GCODE_BYTES+16_000_000
BLOCK_BYTES=1024*1024
