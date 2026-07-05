"""
Demo script for summary-generator.

Extracts section summaries and key points from a sample PDF.
"""

from __future__ import annotations

import sys
from pathlib import Path

from summary_generator import SummaryExtractor

SAMPLE_PDF = Path(
    "/Users/linmukong/WebstormProjects/ppt-bot-v2/packages/data/chapter04.pdf"
)


def main() -> None:
    pdf_path = SAMPLE_PDF
    if len(sys.argv) > 1:
        pdf_path = Path(sys.argv[1])

    if not pdf_path.exists():
        print(f"PDF not found: {pdf_path}")
        sys.exit(1)

    print(f"Extracting summaries from: {pdf_path.name}")
    print("=" * 60)

    extractor = SummaryExtractor(max_summaries=20, max_key_points=5)
    result = extractor.extract_from_pdf(pdf_path)

    print(f"Document title: {result.title}")
    print(f"Sections found: {len(result.summaries)}")
    print("=" * 60)

    for i, summary in enumerate(result.summaries, 1):
        print(f"\n[{i}] {summary.section}  (page {summary.page})")
        print(f"    Summary: {summary.summary[:120]}{'...' if len(summary.summary) > 120 else ''}")
        print(f"    Key points: {len(summary.key_points)}")
        for j, kp in enumerate(summary.key_points, 1):
            print(f"      {j}. {kp[:80]}{'...' if len(kp) > 80 else ''}")

    print("\n" + "=" * 60)
    print("Done.")


if __name__ == "__main__":
    main()
