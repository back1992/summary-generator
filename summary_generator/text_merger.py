"""
Line merging logic for PDF text extraction.

Handles CJK and non-CJK text, joining split lines into proper paragraphs.
"""

from __future__ import annotations

import re

# Garbage line detection
_GARBAGE_RE = re.compile(
    r'^[\s\x08\u200b\u2003\u0c5c\u00a0]*$|^[^\u4e00-\u9fff\w]{1,3}$'
)

# Section header patterns (for line-merging boundary detection)
_SECTION_HEADER = re.compile(
    r'^(第[一二三四五六七八九十百千零\d]+[章节篇部]'
    r'|\d+\.\d+\s+\S'
    r'|\d+\.\d+\.\d+\s+\S'
    r'|（[一二三四五六七八九十]+）)'
)


def _is_cjk(c: str) -> bool:
    """Check if a character is CJK."""
    return '\u4e00' <= c <= '\u9fff' or c in '，。！？、；：""''（）《》'


def _is_cjk_pair(a: str, b: str) -> bool:
    """Check if either character in a pair is CJK."""
    return _is_cjk(a) or _is_cjk(b)


def _is_section_header(line: str) -> bool:
    """Check if a line is a section header (must be short and match pattern)."""
    if len(line) > 40:
        return False
    return bool(_SECTION_HEADER.match(line))


def _merge_lines(lines: list[str]) -> list[str]:
    """
    Merge PDF lines into paragraphs.

    - Detect CJK text and merge lines that are split mid-sentence
    - For CJK: if current line ends with a CJK char and next line starts with
      a CJK char, join without space
    - For non-CJK: join with space
    - Skip empty / garbage lines (treat as paragraph breaks)
    """
    if not lines:
        return []

    paragraphs: list[str] = []
    current = ""

    for line in lines:
        line = line.replace('\x08', '').replace('\u200b', '').strip()

        if not line or _GARBAGE_RE.match(line):
            if current:
                paragraphs.append(current)
                current = ""
            continue

        # Keep section headers as separate paragraphs
        if _is_section_header(line):
            if current:
                paragraphs.append(current)
            paragraphs.append(line)
            current = ""
            continue

        if not current:
            current = line
            continue

        prev_ends_sentence = current[-1] in '。！？.!?"")）》'

        if prev_ends_sentence:
            paragraphs.append(current)
            current = line
        else:
            if _is_cjk_pair(current[-1], line[0]):
                current += line
            else:
                current += ' ' + line

    if current:
        paragraphs.append(current)

    return paragraphs
