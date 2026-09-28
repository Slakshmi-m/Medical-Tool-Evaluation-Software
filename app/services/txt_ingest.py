"""
TXT ingestion: turn an uploaded plain-text VR log into raw text ready for
parser.parse_action_log(). The text is already in the '<time> | <elapsed>
| ...' line format, so this only has to get the bytes decoded -- CRLF line
endings need no handling here, since the parser splits with splitlines().

Encoding is not declared in a .txt, so it's inferred: a UTF-16 BOM means
UTF-16 (Notepad's "Unicode" save), otherwise UTF-8 (BOM stripped if
present), falling back to cp1252 for German Windows "ANSI" exports where
umlauts aren't valid UTF-8.
"""

import codecs


def extract_text(file_bytes: bytes) -> str:
    if file_bytes.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return file_bytes.decode("utf-16")
    try:
        return file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return file_bytes.decode("cp1252", errors="replace")
