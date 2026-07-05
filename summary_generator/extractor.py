"""
Summary extractor — detects sections in PDF / plain text and produces
per-section summaries with scored key-point sentences.
"""

from __future__ import annotations

import re
from pathlib import Path

import fitz

from .models import Summary, SummaryResult
from .text_merger import _merge_lines

# ── Section patterns ──────────────────────────────────────────────────────────

# Level 1: 第X章 / 第X节 / 第X篇 / 第X部
_SECTION_L1 = re.compile(
    r'^(第[一二三四五六七八九十百千零\d]+[章节篇部])'
)

# Level 2: 第X节 or X.Y title
_SECTION_L2 = re.compile(
    r'^(第[一二三四五六七八九十百千零\d]+节|\d+\.\d+\s+\S)'
)

# Level 3: X.Y.Z title or （一）/（二）style
_SECTION_L3 = re.compile(
    r'^(\d+\.\d+\.\d+\s+\S|^（[一二三四五六七八九十]+）)'
)

# Combined for quick check
_ANY_SECTION = re.compile(
    r'^(第[一二三四五六七八九十百千零\d]+[章节篇部]'
    r'|\d+\.\d+\s+\S'
    r'|\d+\.\d+\.\d+\s+\S'
    r'|（[一二三四五六七八九十]+）)'
)

# Strip numbering prefix to get clean title
_STRIP_NUMBERING = re.compile(
    r'^(第[一二三四五六七八九十百千零\d]+[章节篇部]\s*'
    r'|\d+\.\d+\.\d+\s+'
    r'|\d+\.\d+\s+'
    r'|（[一二三四五六七八九十]+）\s*)'
)

# ── Scoring keywords ──────────────────────────────────────────────────────────

_DEFINITION_KW = re.compile(
    r'定义|是指|概念|含义|所谓|defined|means|refers', re.I
)
_IMPORTANCE_KW = re.compile(
    r'重要|关键|核心|主要|important|key|core|essential', re.I
)
_BOOK_TITLE_RE = re.compile(r'《[^》]+》')
_MULTI_WORD_CAPS = re.compile(r'[A-Z][a-z]+\s+[A-Z][a-z]+')

# Sentence splitter
_SENTENCE_END = re.compile(r'[。！？.!?]')

# Garbage line
_GARBAGE_RE = re.compile(
    r'^[\s\x08\u200b\u2003\u0c5c\u00a0]*$|^[^\u4e00-\u9fff\w]{1,3}$'
)


def _is_section_header(line: str) -> bool:
    """Return True if line looks like a section header (short + matches pattern)."""
    line = line.strip()
    if len(line) > 40:
        return False
    return bool(_ANY_SECTION.match(line))


def _strip_numbering(title: str) -> str:
    """Remove leading numbering prefix from a section title."""
    cleaned = _STRIP_NUMBERING.sub('', title).strip()
    return cleaned if cleaned else title.strip()


def _score_sentence(sentence: str) -> float:
    """Score a sentence for key-point relevance."""
    score = 0.0
    if _DEFINITION_KW.search(sentence):
        score += 3.0
    if _IMPORTANCE_KW.search(sentence):
        score += 2.0
    if 30 <= len(sentence) <= 100:
        score += 1.0
    if _MULTI_WORD_CAPS.search(sentence):
        score += 1.0
    if _BOOK_TITLE_RE.search(sentence):
        score += 1.5
    return score


class SummaryExtractor:
    """Extract section summaries and key points from PDF or plain text."""

    def __init__(self, max_summaries: int = 20, max_key_points: int = 5):
        self._max_summaries = max_summaries
        self._max_kp = max_key_points

    # ── Public API ────────────────────────────────────────────────────────────

    def extract_from_pdf(self, pdf_path: str | Path) -> SummaryResult:
        """Extract summaries from a PDF file."""
        pdf_path = Path(pdf_path)
        doc = fitz.open(str(pdf_path))
        try:
            # Collect per-page paragraphs, recording page offsets
            page_paragraphs: list[tuple[int, list[str]]] = []
            for page in doc:
                lines = page.get_text().split('\n')
                merged = _merge_lines(lines)
                page_paragraphs.append((page.number + 1, merged))
        finally:
            doc.close()

        # Flatten but keep page mapping
        all_paragraphs: list[str] = []
        para_page: list[int] = []
        for page_num, paras in page_paragraphs:
            for p in paras:
                all_paragraphs.append(p)
                para_page.append(page_num)

        # Detect document title from first meaningful paragraph
        title = self._detect_title(all_paragraphs)

        # Find sections
        sections = self._find_sections(all_paragraphs, para_page)

        if not sections:
            return self._fallback(all_paragraphs, para_page, title)

        summaries = self._build_summaries(sections, all_paragraphs, para_page)
        return SummaryResult(title=title, summaries=summaries)

    def extract_from_text(self, text: str) -> SummaryResult:
        """Extract summaries from plain text."""
        lines = text.split('\n')
        merged = _merge_lines(lines)

        # Page numbers are all 0 for plain text
        para_page = [0] * len(merged)

        title = self._detect_title(merged)
        sections = self._find_sections(merged, para_page)

        if not sections:
            return self._fallback(merged, para_page, title)

        summaries = self._build_summaries(sections, merged, para_page)
        return SummaryResult(title=title, summaries=summaries)

    # ── Title detection ───────────────────────────────────────────────────────

    def _detect_title(self, paragraphs: list[str]) -> str:
        for p in paragraphs[:5]:
            p = p.strip()
            if not _GARBAGE_RE.match(p) and not p.isdigit() and len(p) >= 2:
                return p[:80]
        return "Untitled"

    # ── Section finding ───────────────────────────────────────────────────────

    def _find_sections(
        self,
        paragraphs: list[str],
        para_page: list[int],
    ) -> list[dict]:
        """Return list of {title, idx, page} for detected section headers."""
        sections: list[dict] = []
        seen_titles: dict[str, int] = {}

        for i, para in enumerate(paragraphs):
            para = para.strip()
            if not _is_section_header(para):
                continue

            # Deduplicate repeated page headers (appear > 2 times)
            key = para.strip()
            seen_titles[key] = seen_titles.get(key, 0) + 1
            if seen_titles[key] > 2:
                continue

            clean_title = _strip_numbering(para)
            page = para_page[i] if i < len(para_page) else 0
            sections.append({
                "title": clean_title,
                "idx": i,
                "page": page,
            })

        return sections

    # ── Build summaries ───────────────────────────────────────────────────────

    def _build_summaries(
        self,
        sections: list[dict],
        paragraphs: list[str],
        para_page: list[int],
    ) -> list[Summary]:
        results: list[Summary] = []

        for i, sec in enumerate(sections):
            if len(results) >= self._max_summaries:
                break

            start = sec["idx"] + 1
            end = sections[i + 1]["idx"] if i + 1 < len(sections) else len(paragraphs)
            section_text = "\n".join(paragraphs[start:end])

            summary_text = self._make_summary(section_text)
            key_points = self._extract_key_points(section_text)

            results.append(Summary(
                section=sec["title"],
                summary=summary_text,
                key_points=key_points,
                page=sec["page"],
            ))

        return results

    def _make_summary(self, text: str) -> str:
        """First 3 non-empty sentences joined, truncated to 300 chars."""
        sentences = [
            s.strip()
            for s in _SENTENCE_END.split(text)
            if s.strip()
        ]
        first_three = sentences[:3]
        joined = "。".join(first_three)
        if first_three and not joined.endswith(('。', '！', '？', '.', '!', '?')):
            joined += "。"
        return joined[:300]

    def _extract_key_points(self, text: str) -> list[str]:
        """Score sentences and return top N as key points."""
        raw_sentences = _SENTENCE_END.split(text)
        sentences = [s.strip() for s in raw_sentences if s.strip()]

        # Filter by length
        candidates = [s for s in sentences if 10 <= len(s) <= 200]

        scored = [(s, _score_sentence(s)) for s in candidates]
        scored.sort(key=lambda x: x[1], reverse=True)

        return [s for s, _ in scored[:self._max_kp]]

    # ── Fallback (no sections) ────────────────────────────────────────────────

    def _fallback(
        self,
        paragraphs: list[str],
        para_page: list[int],
        title: str,
    ) -> SummaryResult:
        """When no sections found, split by paragraphs."""
        # Group paragraphs separated by empty-ish gaps (already split by _merge_lines)
        # Treat each non-trivial paragraph as a pseudo-section
        summaries: list[Summary] = []

        for i, para in enumerate(paragraphs):
            if len(summaries) >= self._max_summaries:
                break
            para = para.strip()
            if len(para) < 10:
                continue

            section_title = para[:60] + ("..." if len(para) > 60 else "")
            summary_text = para[:300]
            key_points = self._extract_key_points(para)
            page = para_page[i] if i < len(para_page) else 0

            summaries.append(Summary(
                section=section_title,
                summary=summary_text,
                key_points=key_points,
                page=page,
            ))

        return SummaryResult(title=title, summaries=summaries)
