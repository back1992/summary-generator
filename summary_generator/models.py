from dataclasses import dataclass, field


@dataclass
class Summary:
    """A section summary with key points."""
    section: str           # section title
    summary: str           # summary text (first few sentences, up to 300 chars)
    key_points: list[str] = field(default_factory=list)
    page: int = 0          # page number where section starts

    def to_dict(self) -> dict:
        return {
            "section": self.section,
            "summary": self.summary,
            "key_points": self.key_points,
            "page": self.page,
        }


@dataclass
class SummaryResult:
    """Result of summary extraction."""
    title: str                              # document title
    summaries: list[Summary] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "summaries": [s.to_dict() for s in self.summaries],
        }
