"""Tests for summary_generator.extractor."""

from __future__ import annotations

import pytest

from summary_generator import SummaryExtractor, Summary, SummaryResult


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def extractor() -> SummaryExtractor:
    return SummaryExtractor(max_summaries=20, max_key_points=5)


# ── 1. extract_from_text with CJK section headers ────────────────────────────

CJK_SECTIONS_TEXT = """\
计算机网络基础

第一章 概述
计算机网络是指将地理位置不同的具有独立功能的多台计算机及其外部设备，通过通信线路连接起来。
网络的核心功能是数据通信和资源共享。所谓互联网，是指全球性的网络互联系统。

第二章 物理层
物理层是OSI模型的最底层，负责在物理媒介上传输原始比特流。
物理层的主要任务是确定与传输媒体的接口有关的机械特性、电气特性、功能特性和过程特性。

第三章 数据链路层
数据链路层负责在相邻节点之间可靠地传输数据帧。
数据链路层的核心功能包括帧同步、差错控制和流量控制。
"""


def test_cjk_section_extraction(extractor: SummaryExtractor):
    result = extractor.extract_from_text(CJK_SECTIONS_TEXT)
    assert isinstance(result, SummaryResult)
    assert result.title  # title should be detected
    assert len(result.summaries) >= 2

    titles = [s.section for s in result.summaries]
    # Should detect chapter headers (numbering stripped)
    assert any("概述" in t for t in titles)
    assert any("物理层" in t for t in titles)


def test_cjk_sections_have_summaries(extractor: SummaryExtractor):
    result = extractor.extract_from_text(CJK_SECTIONS_TEXT)
    for summary in result.summaries:
        assert isinstance(summary, Summary)
        assert len(summary.summary) > 0
        assert len(summary.summary) <= 300


# ── 2. extract_from_text with no sections (paragraph fallback) ───────────────

NO_SECTION_TEXT = """\
机器学习简介

机器学习是人工智能的一个重要分支，它使计算机系统能够从数据中自动学习和改进。
监督学习是一种使用标注数据来训练模型的方法。常见的监督学习算法包括决策树、支持向量机和神经网络。

无监督学习则使用未标注的数据来发现数据中的隐藏模式。聚类分析和降维是无监督学习的典型应用。
K-Means算法是最常用的聚类算法之一，它将数据点划分为K个簇。
"""


def test_paragraph_fallback(extractor: SummaryExtractor):
    result = extractor.extract_from_text(NO_SECTION_TEXT)
    assert isinstance(result, SummaryResult)
    assert result.title
    # Should produce at least one summary from paragraphs
    assert len(result.summaries) >= 1
    # Section titles should be truncated paragraph snippets
    for s in result.summaries:
        assert len(s.section) <= 64  # 60 chars + "..."


def test_fallback_summaries_have_content(extractor: SummaryExtractor):
    result = extractor.extract_from_text(NO_SECTION_TEXT)
    for s in result.summaries:
        assert len(s.summary) > 0
        assert len(s.summary) <= 300


# ── 3. Key point extraction scoring ──────────────────────────────────────────

SCORING_TEXT = """\
第一章 基本概念
数据库是指长期储存在计算机内的、有组织的、可共享的大量数据的集合。
数据库管理系统（DBMS）是位于用户与操作系统之间的一层数据管理软件。
关系模型是最重要的数据模型，它用二维表来表示实体及实体之间的联系。
SQL是结构化查询语言，是关系数据库的标准语言。
"""


def test_key_point_scoring_definitions(extractor: SummaryExtractor):
    result = extractor.extract_from_text(SCORING_TEXT)
    assert len(result.summaries) >= 1
    section = result.summaries[0]

    # Sentences with definition keywords should be in key points
    all_kp_text = " ".join(section.key_points)
    # "数据库是指" or "数据模型" should appear (definition-keyword bonus)
    has_definition_kp = (
        "是指" in all_kp_text
        or "数据模型" in all_kp_text
        or "数据库" in all_kp_text
    )
    assert has_definition_kp, f"Expected definition key point, got: {section.key_points}"


def test_key_point_count_limit():
    extractor = SummaryExtractor(max_summaries=20, max_key_points=2)
    result = extractor.extract_from_text(SCORING_TEXT)
    if result.summaries:
        assert len(result.summaries[0].key_points) <= 2


# ── 4. Summary text truncation ───────────────────────────────────────────────

LONG_SECTION_TEXT = """\
第一章 绪论
这是一个非常长的段落，包含了大量的内容，用来测试摘要文本是否会被正确地截断到三百个字符以内。
我们需要确保系统能够处理各种长度的输入文本，并且在生成摘要时不会超出预定的字符限制。
这是第三句话，同样包含了丰富的信息和内容，用于验证截断逻辑的正确性和可靠性。
这是第四句话，用于进一步测试系统的健壮性和稳定性。
"""


def test_summary_truncation(extractor: SummaryExtractor):
    result = extractor.extract_from_text(LONG_SECTION_TEXT)
    for s in result.summaries:
        assert len(s.summary) <= 300, (
            f"Summary too long ({len(s.summary)} chars): {s.summary[:50]}..."
        )


def test_summary_truncation_with_many_sentences(extractor: SummaryExtractor):
    """Generate a section with many sentences and verify 300-char cap."""
    long_text = "第一章 测试\n" + "。".join([f"句子{i}包含一些测试内容用于验证截断" for i in range(50)])
    result = extractor.extract_from_text(long_text)
    for s in result.summaries:
        assert len(s.summary) <= 300


# ── 5. to_dict serialization ─────────────────────────────────────────────────

def test_summary_to_dict():
    s = Summary(
        section="概述",
        summary="这是一段摘要文本。",
        key_points=["关键点1", "关键点2"],
        page=5,
    )
    d = s.to_dict()
    assert d == {
        "section": "概述",
        "summary": "这是一段摘要文本。",
        "key_points": ["关键点1", "关键点2"],
        "page": 5,
    }


def test_summary_result_to_dict():
    s1 = Summary(section="第一章", summary="摘要一", key_points=["点1"], page=1)
    s2 = Summary(section="第二章", summary="摘要二", key_points=["点2"], page=10)
    result = SummaryResult(title="测试文档", summaries=[s1, s2])

    d = result.to_dict()
    assert d["title"] == "测试文档"
    assert len(d["summaries"]) == 2
    assert d["summaries"][0]["section"] == "第一章"
    assert d["summaries"][1]["page"] == 10


def test_empty_summary_to_dict():
    s = Summary(section="空章节", summary="")
    d = s.to_dict()
    assert d["key_points"] == []
    assert d["page"] == 0


def test_empty_result_to_dict():
    result = SummaryResult(title="空文档", summaries=[])
    d = result.to_dict()
    assert d["summaries"] == []
