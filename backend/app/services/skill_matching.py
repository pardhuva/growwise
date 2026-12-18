"""Find catalog skills named in a piece of text, using names and aliases only."""

import re
from collections.abc import Iterable

from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Skill


def find_skill_spans(
    text: str, names: Iterable[tuple[str, int]]
) -> list[tuple[int, int, int]]:
    """Return the start, the end and the skill id of every name in the text.

    Longer names are tried first and use up their text, so "Django ORM" is not
    also counted as "Django". Whole words only: "Java" is not in "JavaScript",
    and the "js" in "React.js" is not JavaScript's alias.
    """
    remaining = text.lower()
    found = []
    for name, skill_id in sorted(names, key=lambda item: (-len(item[0]), item[0])):
        pattern = rf"(?<![a-z0-9+#.]){re.escape(name.lower())}(?![a-z0-9+#])"
        for match in re.finditer(pattern, remaining):
            found.append((match.start(), match.end(), skill_id))
        remaining = re.sub(pattern, lambda m: " " * len(m.group()), remaining)
    return sorted(found)


def find_skill_ids(text: str, names: Iterable[tuple[str, int]]) -> list[int]:
    """Return matching skill ids, in the order they appear in the text."""
    return list(dict.fromkeys(skill for _, _, skill in find_skill_spans(text, names)))


def read_skill_names(db: Session) -> list[tuple[str, int]]:
    """Return every name and alias of the active catalog skills, with its skill id."""
    skills = (
        db.query(Skill)
        .options(selectinload(Skill.aliases))
        .filter(Skill.is_active.is_(True))
        .all()
    )
    return [
        (name, skill.id)
        for skill in skills
        for name in (skill.name, *(alias.alias for alias in skill.aliases))
    ]


def match_skills(db: Session, text: str) -> list[int]:
    """Return ids of the active catalog skills mentioned in `text`."""
    return find_skill_ids(text, read_skill_names(db))
