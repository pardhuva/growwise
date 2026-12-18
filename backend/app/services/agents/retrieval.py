"""Finds the reference notes that help with a question.

1. Metadata: only chunks about the chosen skill are looked at.
2. Meaning: a local embedding model turns the question, each chunk and the chunk's
   typical questions into vectors. Their cosine similarity says how close they are.
   The shared words count too, because the model knows few technical names.
3. Without that model, only the words are compared. Each result says which of the two
   found it, so that word matching is never presented as semantic search.

There are a few dozen chunks, so plain Python compares them in far less than a
millisecond each. A vector database would only add memory and work here.

Nothing in this module writes text. The tutor gets the result as plain data.
"""

import logging
import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from threading import Lock
from typing import Literal, Protocol

from app.db.seed_assessment_catalog import (
    MORE_QUESTIONS,
    QUESTIONS,
    SKILLS,
    TOPICS,
)
from app.services.agents.contracts import LearningRequest, LearningTurn, Reference
from app.services.agents.references import Chunk, load_chunks
from app.services.agents.tutor_notes import is_follow_up, subject_words
from app.services.agents.tutor_topic import judge
from app.services.agents.words import key_words
from app.services.ollama_client import (
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    get_ollama_client,
)

logger = logging.getLogger("growwise")

# More notes confuse a small model.
MAX_REFERENCES = 2
# How much meaning counts next to shared words, and the lowest score of a chunk that
# helps. Chosen on questions written for this purpose: see AI_ARCHITECTURE.md.
MEANING_WEIGHT = 0.7
MIN_MEANING = 0.45
MIN_WORDS = 0.6
SECOND_BEST = 0.8
# A question belongs to a skill if few other skills are closer to it. Related skills,
# such as Caching and Scalability, share many questions.
CLOSEST_SKILLS = 3
MIN_SKILL = 0.35
# Enough for the closest skill of all.
MIN_CLOSEST_SKILL = 0.25


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector for each text."""


class OllamaEmbedder:
    """The local embedding model, through the same Ollama as the language model."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return get_ollama_client().embed(texts)


@dataclass(frozen=True)
class Found:
    chunk: Chunk
    score: float
    found_by: Literal["meaning", "words"]


@dataclass
class Retriever:
    chunks: Sequence[Chunk]
    embedder: Embedder | None = None
    # For each chunk, the vectors of its search texts.
    _vectors: list[list[list[float]]] | None = None
    _skills: dict[str, list[list[float]]] | None = None
    _lock: Lock = field(default_factory=Lock)

    def find(
        self, query: str, skill: str, limit: int = MAX_REFERENCES
    ) -> list[Found]:
        """Return the closest chunks about the skill, best first, or none."""
        places = [n for n, chunk in enumerate(self.chunks) if skill in chunk.skills]
        if not places or not query.strip():
            return []
        words = self._compare_words(query, skill)
        meaning = self._compare_meaning(query)
        if meaning is None:
            scores, found_by, least = words, "words", MIN_WORDS
        else:
            found_by, least = "meaning", MIN_MEANING
            scores = [
                MEANING_WEIGHT * close + (1 - MEANING_WEIGHT) * shared
                for close, shared in zip(meaning, words)
            ]
        ranked = sorted(places, key=lambda n: -scores[n])
        # A second note that fits much worse only distracts.
        least = max(least, SECOND_BEST * scores[ranked[0]])
        return [
            Found(self.chunks[n], scores[n], found_by)
            for n in ranked[:limit]
            if scores[n] >= least
        ]

    def is_close_to(self, question: str, skill: str) -> bool | None:
        """Compare a question with every skill. None without an embedding model."""
        embedder = self.embedder
        if embedder is None:
            return None
        try:
            with self._lock:
                if self._skills is None:
                    names, texts = zip(*_describe_skills().items())
                    self._skills = dict(zip(names, _embed_groups(embedder, texts)))
            vector = _embed_one(embedder, question)
        except _NO_EMBEDDINGS as exc:
            _warn(exc)
            return None
        scores = {name: _closest(vector, found) for name, found in self._skills.items()}
        if skill not in scores:
            return None
        closer = sum(score > scores[skill] for score in scores.values())
        least = MIN_SKILL if closer else MIN_CLOSEST_SKILL
        return closer < CLOSEST_SKILLS and scores[skill] >= least

    def _compare_meaning(self, query: str) -> list[float] | None:
        if self.embedder is None:
            return None
        try:
            with self._lock:
                if self._vectors is None:
                    self._vectors = _embed_groups(
                        self.embedder, [chunk.search_texts for chunk in self.chunks]
                    )
            vector = _embed_one(self.embedder, query)
        except _NO_EMBEDDINGS as exc:
            _warn(exc)
            return None
        return [_closest(vector, vectors) for vectors in self._vectors]

    def _compare_words(self, query: str, skill: str) -> list[float]:
        """Say how much of the query's wording each chunk has. Rare words count more."""
        parts = [list(map(key_words, chunk.search_texts)) for chunk in self.chunks]
        texts = [set().union(*words) for words in parts]
        having = Counter(word for words in texts for word in words)
        wanted = subject_words(query)
        # The skill's name is in most questions, so it does not connect them.
        wanted = wanted - key_words(skill) or wanted
        weights = {
            word: math.log(1 + len(texts) / max(having[word], 0.5)) for word in wanted
        }
        total = sum(weights.values()) or 1
        asked = key_words(query)
        # Between equal ones, the note with the most similar typical question wins.
        return [
            sum(weights[w] for w in wanted & words) / total
            + max(len(asked & part) / max(len(asked | part), 1) for part in part_words) / 100
            for words, part_words in zip(texts, parts)
        ]


_NO_EMBEDDINGS = (LLMUnavailableError, LLMTimeoutError, LLMResponseError)


def _warn(exc: Exception) -> None:
    # Nothing is kept, so it works again once the model is there.
    logger.warning(
        "No embeddings, so the tutor compares words only",
        extra={"fields": {"error": type(exc).__name__}},
    )


def _describe_skills() -> dict[str, list[str]]:
    """Return what the public catalog says about each skill, and its questions."""
    return {
        skill["name"]: [
            f"{skill['name']}. {skill['description']}",
            *(f"{skill['name']}: {name}" for slug, _, name in TOPICS if slug == skill["slug"]),
            *(
                q["prompt"]
                for q in (*QUESTIONS, *MORE_QUESTIONS)
                if q["skill_slug"] == skill["slug"]
            ),
        ]
        for skill in SKILLS
    }


def _embed_groups(
    embedder: Embedder, groups: Sequence[Sequence[str]]
) -> list[list[list[float]]]:
    """Embed all texts in one request, and return them in their groups."""
    vectors = iter(embedder.embed([text for group in groups for text in group]))
    return [[_unit(next(vectors)) for _ in group] for group in groups]


def _embed_one(embedder: Embedder, text: str) -> list[float]:
    [vector] = embedder.embed([text])
    return _unit(vector)


def _closest(vector: Sequence[float], others: Sequence[Sequence[float]]) -> float:
    """Return the cosine similarity with the closest one. All have length 1."""
    return max(sum(a * b for a, b in zip(vector, other)) for other in others)


def _unit(vector: Sequence[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector)) or 1
    return [value / length for value in vector]


def write_query(question: str, earlier: Sequence[LearningTurn]) -> str:
    """A follow-up such as "Why?" is searched with the question before it."""
    if is_follow_up(question, earlier):
        return f"{earlier[-1].question} {question}"
    return question


def add_references(request: LearningRequest, retriever: Retriever) -> LearningRequest:
    """Return the request with the reference notes that fit its question."""
    skill = request.skill
    question, is_close = request.question, None
    if question is None:
        # "HTTP Methods & Status Codes" are two subjects, with one note for each.
        parts = [
            found
            for part in skill.topics[0].split(" & ")
            for found in retriever.find(part, skill.name, limit=1)
        ]
        results = list({found.chunk: found for found in parts}.values())
    else:
        query = write_query(question, request.earlier)
        results = retriever.find(query, skill.name)
        if judge(question, request.earlier, skill, has_note=False) == "unsure":
            is_close = retriever.is_close_to(query, skill.name)
    return request.model_copy(
        update={
            "is_close_to_skill": is_close,
            "references": [
                Reference(
                    title=found.chunk.title,
                    text=found.chunk.text,
                    code=found.chunk.code,
                    source_title=found.chunk.source_title,
                    source_url=found.chunk.source_url,
                    found_by=found.found_by,
                    score=round(min(max(found.score, 0), 1), 3),
                )
                for found in results
            ],
            "reference_topics": list(
                dict.fromkeys(
                    chunk.title
                    for chunk in retriever.chunks
                    if skill.name == chunk.covers
                )
            ),
        }
    )


_shared: Retriever | None = None


def get_retriever() -> Retriever:
    """Return the retriever of the app. It computes the vectors once."""
    global _shared
    if _shared is None:
        uses_model = bool(get_ollama_client().settings.OLLAMA_EMBEDDING_MODEL)
        _shared = Retriever(load_chunks(), OllamaEmbedder() if uses_model else None)
    return _shared
