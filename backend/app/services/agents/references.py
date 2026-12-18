"""Reads Growwise's reference notes and cuts them into chunks for retrieval.

The notes are the Markdown files in `app/references`. One `##` section holds one idea:
its source, a short text, typical questions and perhaps one complete code example. This module knows
nothing about searching or about the language model.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[2] / "references"
# The embedding model reads 256 word pieces well, and a small language model is
# confused by long notes. A longer section is cut between paragraphs.
MAX_WORDS = 150

_SECTION = re.compile(r"^## ", re.M)
_FIELD = re.compile(r"^(Skills|Covers|Source|Questions): (.+)$", re.M)
_CODE = re.compile(r"^```(\w+)\n(.*?)^```$", re.M | re.S)


class BadReference(ValueError):
    """Raised for a note that does not say its skills or its source."""


@dataclass(frozen=True)
class Chunk:
    title: str
    text: str
    # Names of catalog skills. Only questions about one of them can find this chunk.
    skills: frozenset[str]
    # The one skill that its file explains completely enough to answer from it alone.
    covers: str
    source_title: str
    source_url: str
    code: str | None = None
    # Typical questions that the text answers. They are only used to find it: a
    # question is more like another question than like an explanation.
    questions: tuple[str, ...] = ()

    @property
    def search_texts(self) -> list[str]:
        return [f"{self.title}. {self.text}", *self.questions]


def parse(markdown: str) -> list[Chunk]:
    """Return the chunks of one file, in order."""
    head, *sections = _SECTION.split(markdown)
    shared = dict(_FIELD.findall(head))
    chunks = []
    for section in sections:
        title, _, body = section.partition("\n")
        fields = shared | dict(_FIELD.findall(body))
        skills = frozenset(s.strip() for s in fields.get("Skills", "").split(",") if s.strip())
        source, _, url = (part.strip() for part in fields.get("Source", "").partition("|"))
        if not (skills and source and url.startswith("https://")):
            raise BadReference(f"{title!r} needs skills, and a source with a link.")
        codes = _CODE.findall(body)
        text = _CODE.sub("", _FIELD.sub("", body)).strip()
        if not text:
            raise BadReference(f"{title!r} has no text.")
        if len(codes) > 1:
            raise BadReference(f"{title!r} has more than one code example.")
        for number, part in enumerate(_cut(text)):
            chunks.append(
                Chunk(
                    title=title.strip(),
                    text=part,
                    skills=skills,
                    covers=shared.get("Covers", "").strip(),
                    source_title=source,
                    source_url=url,
                    code=codes[0][1].strip() if codes and number == 0 else None,
                    questions=tuple(
                        q.strip() for q in fields.get("Questions", "").split("|") if q.strip()
                    ),
                )
            )
    return chunks


def _cut(text: str) -> list[str]:
    """Join paragraphs until a chunk is full. A paragraph is never cut itself."""
    parts: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = " ".join(paragraph.split())
        if parts and len(f"{parts[-1]} {paragraph}".split()) <= MAX_WORDS:
            parts[-1] += f"\n\n{paragraph}"
        else:
            parts.append(paragraph)
    return parts


@lru_cache
def load_chunks() -> tuple[Chunk, ...]:
    """Return the chunks of every reference file."""
    return tuple(
        chunk
        for path in sorted(REFERENCES.glob("*.md"))
        for chunk in parse(path.read_text(encoding="utf-8"))
    )
