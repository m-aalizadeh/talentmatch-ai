import re
import unicodedata

from app.data.skill_dictionary import SKILL_DICTIONARY


def _normalize_key(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = value.casefold().strip()
    return re.sub(r"[\s._-]+", "", value)


def _build_alias_lookup() -> dict[str, tuple[str, str]]:
    lookup = {}

    for canonical_name, metadata in SKILL_DICTIONARY.items():
        aliases = [
            canonical_name,
            *metadata.get("aliases", []),
        ]

        for alias in aliases:
            key = _normalize_key(alias)

            if not key:
                continue

            existing = lookup.get(key)

            if existing and existing[0] != canonical_name:
                raise ValueError(f"Skill alias collision: {alias!r}")

            lookup[key] = (
                canonical_name,
                metadata["category"],
            )

    return lookup


ALIAS_LOOKUP = _build_alias_lookup()


def normalize_skill_name(name: str) -> tuple[str, str] | None:
    """
    Return (canonical_name, category) for known skills.
    Unknown skills remain unchanged by the caller.
    """
    return ALIAS_LOOKUP.get(_normalize_key(name))


def _unique(values: list) -> list:
    """Keep insertion order while removing duplicates."""
    return list(dict.fromkeys(value for value in values if value))


def normalize_skills(skills: list[dict]) -> list[dict]:
    """
    Normalize known skill aliases and merge duplicate skills.

    Evidence from different occurrences is preserved.
    Evidence at the same text span is merged, including its sources.
    Unknown skills are not semantically merged.
    """
    normalized = {}

    for original in skills:
        skill = dict(original)
        original_name = skill.get("name", "").strip()

        if not original_name:
            continue

        resolved = normalize_skill_name(original_name)

        if resolved:
            canonical_name, canonical_category = resolved
            skill["name"] = canonical_name
            skill["category"] = canonical_category
            key = ("known", _normalize_key(canonical_name))
        else:
            # Unknown skills are grouped only by normalized spelling
            # and category, not by semantic similarity.
            key = (
                "unknown",
                _normalize_key(original_name),
                skill.get("category", ""),
            )

        if key not in normalized:
            skill["evidence"] = [dict(item) for item in skill.get("evidence", [])]
            skill["sections"] = list(skill.get("sections", []))
            skill["sources"] = list(skill.get("sources", []))
            normalized[key] = skill
            continue

        existing = normalized[key]

        existing["sections"] = _unique(
            existing.get("sections", []) + skill.get("sections", [])
        )
        existing["sources"] = _unique(
            existing.get("sources", []) + skill.get("sources", [])
        )

        evidence_by_span = {
            (
                item.get("start"),
                item.get("end"),
                item.get("section"),
            ): item
            for item in existing["evidence"]
        }

        for incoming in skill.get("evidence", []):
            span_key = (
                incoming.get("start"),
                incoming.get("end"),
                incoming.get("section"),
            )

            current = evidence_by_span.get(span_key)

            if current is None:
                copied = dict(incoming)
                existing["evidence"].append(copied)
                evidence_by_span[span_key] = copied
                continue

            current["sources"] = _unique(
                current.get("sources", []) + incoming.get("sources", [])
            )

            current_score = current.get("model_score")
            incoming_score = incoming.get("model_score")

            if incoming_score is not None and (
                current_score is None or incoming_score > current_score
            ):
                current["model_score"] = incoming_score

    return list(normalized.values())
