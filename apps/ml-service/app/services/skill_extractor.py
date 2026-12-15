import logging
import os
import re
import threading
import time
import unicodedata

import spacy
import torch
from gliner import GLiNER
from spacy.matcher import PhraseMatcher

from app.data.skill_dictionary import SKILL_DICTIONARY
from app.services.skill_normalizer import normalize_skills

logger = logging.getLogger(__name__)


SKILL_LABELS = [
    "programming language",
    "frontend framework",
    "backend framework",
    "database technology",
    "DevOps tool",
    "machine learning library",
    "machine learning framework",
    "AI technique",
]


CASE_SENSITIVE_TERMS = {
    "JS",
    "TS",
    "ML",
    "DL",
    "MUI",
    "JWT",
    "RBAC",
    "React",
    "Vue",
    "Express",
}

AMBIGUOUS_CANONICAL_TERMS = {"Go"}


GENERIC_SKILL_EXTENSIONS = {
    "algorithm",
    "algorithms",
    "application",
    "applications",
    "concept",
    "concepts",
    "experience",
    "expertise",
    "framework",
    "frameworks",
    "library",
    "libraries",
    "method",
    "methods",
    "model",
    "models",
    "platform",
    "platforms",
    "skill",
    "skills",
    "solution",
    "solutions",
    "system",
    "systems",
    "technology",
    "technologies",
    "technique",
    "techniques",
    "tool",
    "tools",
}


SECTION_HEADINGS = {
    "ABOUT": "About",
    "PROFESSIONAL SUMMARY": "About",
    "SUMMARY": "About",
    "PROFILE": "About",
    "TECHNICAL SKILLS": "Skills",
    "SKILLS": "Skills",
    "CORE COMPETENCIES": "Skills",
    "WORK EXPERIENCE": "Experience",
    "PROFESSIONAL EXPERIENCE": "Experience",
    "EXPERIENCE": "Experience",
    "EMPLOYMENT HISTORY": "Experience",
    "PROJECTS": "Projects",
    "PERSONAL PROJECTS": "Projects",
    "EDUCATION": "Education",
    "ACADEMIC BACKGROUND": "Education",
    "CERTIFICATIONS": "Certifications",
    "COURSES": "Certifications",
}


ENTITY_TYPE_BY_CATEGORY = {
    "programming_language": "programming_language",
    "frontend": "technology",
    "backend": "technology",
    "database": "technology",
    "devops": "technology",
    "tools": "tool",
    "cloud": "technology",
    "ai_ml": "technology",
    "data_science": "technology",
    "security": "security_control",
    "security_control": "security_control",
    "methodology": "methodology",
    "engineering_practice": "engineering_practice",
    "api_standard": "api_standard",
    "unclassified": "unclassified",
    "api_standards": "api_standard",
}


def _normalize_alias(value: str) -> str:
    """Normalize aliases while preserving meaningful symbols."""
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    return re.sub(r"[\s._-]+", "", normalized)


def _clean_candidate(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value.strip(" \t\r\n,;:()[]{}")


def _clean_context(value: str) -> str:
    lines = [re.sub(r"\s+", " ", line).strip() for line in value.splitlines()]
    return " ".join(line for line in lines if line)


def _normalize_heading(line: str) -> str:
    value = unicodedata.normalize("NFKC", line)
    value = value.strip().upper()
    value = re.sub(r"^[\W_]+|[\W_]+$", "", value)
    return re.sub(r"\s+", " ", value)


def _entity_type(category: str) -> str:
    return ENTITY_TYPE_BY_CATEGORY.get(category, "unclassified")


def _alias_variants(alias: str) -> list[str]:
    """Return supported variants for a taxonomy alias."""
    variants = [alias]

    if _normalize_alias(alias) == _normalize_alias("API Integration"):
        variants.append("API integrations")

    return variants


def _normalize_whitespace_with_offsets(
    text: str,
) -> tuple[str, list[tuple[int, int]]]:
    """
    Collapse all whitespace into single spaces while preserving
    original character offsets.
    """
    normalized_chars = []
    offset_map = []

    index = 0

    while index < len(text):
        if text[index].isspace():
            whitespace_start = index

            while index < len(text) and text[index].isspace():
                index += 1

            if normalized_chars and index < len(text):
                normalized_chars.append(" ")
                offset_map.append((whitespace_start, index))
        else:
            normalized_chars.append(text[index])
            offset_map.append((index, index + 1))
            index += 1

    return "".join(normalized_chars), offset_map


class SkillExtractor:
    def __init__(self) -> None:
        self.model_name = os.getenv(
            "GLINER_MODEL_NAME",
            "urchade/gliner_small-v2.1",
        )

        self.threshold = float(os.getenv("GLINER_THRESHOLD", "0.5"))

        self.local_files_only = (
            os.getenv(
                "GLINER_LOCAL_FILES_ONLY",
                "true",
            ).casefold()
            == "true"
        )

        self._model: GLiNER | None = None
        self._inference_lock = threading.Lock()

        self._alias_lookup = self._build_alias_lookup()

        self._nlp = spacy.blank("en")
        self._nlp.add_pipe("sentencizer")

        self._case_insensitive_matcher = PhraseMatcher(
            self._nlp.vocab,
            attr="LOWER",
        )

        self._case_sensitive_matcher = PhraseMatcher(
            self._nlp.vocab,
            attr="ORTH",
        )

        self._phrase_metadata = {}

        self._build_phrase_matchers()

    @staticmethod
    def _build_alias_lookup() -> dict[str, tuple[str, str]]:
        lookup = {}

        for canonical_name, metadata in SKILL_DICTIONARY.items():
            category = metadata["category"]

            aliases = [
                canonical_name,
                *metadata.get("aliases", []),
            ]

            for alias in aliases:
                if not alias or not alias.strip():
                    continue

                for variant in _alias_variants(alias):
                    normalized_alias = _normalize_alias(variant)
                    existing = lookup.get(normalized_alias)

                    if existing and existing[0] != canonical_name:
                        raise ValueError(
                            f"Skill alias collision: {variant!r} maps to "
                            f"{existing[0]!r} and {canonical_name!r}"
                        )

                    lookup[normalized_alias] = (
                        canonical_name,
                        category,
                    )

        return lookup

    def _build_phrase_matchers(self) -> None:
        insensitive_patterns = {}
        sensitive_patterns = {}

        for canonical_name, metadata in SKILL_DICTIONARY.items():
            category = metadata["category"]

            match_key = f"SKILL::{canonical_name}"
            match_id = self._nlp.vocab.strings.add(match_key)

            self._phrase_metadata[match_id] = (
                canonical_name,
                category,
            )

            aliases = [
                canonical_name,
                *metadata.get("aliases", []),
            ]

            expanded_aliases = []

            for alias in aliases:
                expanded_aliases.extend(_alias_variants(alias))

            seen_patterns = set()

            for alias in expanded_aliases:
                if not alias or not alias.strip():
                    continue

                if (
                    canonical_name in AMBIGUOUS_CANONICAL_TERMS
                    and alias == canonical_name
                ):
                    continue

                pattern = self._nlp.make_doc(alias)

                if not pattern:
                    continue

                is_sensitive = alias in CASE_SENSITIVE_TERMS

                pattern_key = tuple(
                    token.text if is_sensitive else token.lower_ for token in pattern
                )

                if pattern_key in seen_patterns:
                    continue

                seen_patterns.add(pattern_key)

                if is_sensitive:
                    sensitive_patterns.setdefault(match_id, []).append(pattern)
                else:
                    insensitive_patterns.setdefault(match_id, []).append(pattern)

        for match_id, patterns in insensitive_patterns.items():
            self._case_insensitive_matcher.add(
                self._nlp.vocab.strings[match_id],
                patterns,
            )

        for match_id, patterns in sensitive_patterns.items():
            self._case_sensitive_matcher.add(
                self._nlp.vocab.strings[match_id],
                patterns,
            )

    def load_model(self) -> None:
        if self._model is not None:
            return

        logger.info("Loading GLiNER model: %s", self.model_name)

        model = GLiNER.from_pretrained(
            self.model_name,
            map_location="cpu",
            local_files_only=self.local_files_only,
        )

        model.eval()
        self._model = model

        logger.info("GLiNER model loaded and ready")

    def _extract_taxonomy_matches(
        self,
        doc: spacy.tokens.Doc,
    ) -> list[dict]:
        matches = []

        for matcher in (
            self._case_insensitive_matcher,
            self._case_sensitive_matcher,
        ):
            for match_id, start_token, end_token in matcher(doc):
                span = doc[start_token:end_token]

                canonical_name, category = self._phrase_metadata[match_id]

                matches.append(
                    {
                        "start": span.start_char,
                        "end": span.end_char,
                        "name": canonical_name,
                        "category": category,
                        "source": "taxonomy_matcher",
                        "model_score": None,
                    }
                )
        matches = [
            candidate
            for candidate in matches
            if not any(
                other["start"] <= candidate["start"]
                and other["end"] >= candidate["end"]
                and (
                    other["start"] < candidate["start"]
                    or other["end"] > candidate["end"]
                )
                for other in matches
            )
        ]
        matches.sort(key=lambda item: (item["start"], item["end"]))

        return matches

    @staticmethod
    def _is_generic_extension(
        text: str,
        candidate_start: int,
        candidate_end: int,
        known_matches: list[dict],
    ) -> bool:
        for known in known_matches:
            known_start = known["start"]
            known_end = known["end"]

            if candidate_start <= known_start and candidate_end >= known_end:
                prefix = text[candidate_start:known_start]
                suffix = text[known_end:candidate_end]

                extension_text = f"{prefix} {suffix}"

                words = re.findall(
                    r"[A-Za-z0-9+#.]+",
                    extension_text,
                )

                if words and all(
                    word.casefold() in GENERIC_SKILL_EXTENSIONS for word in words
                ):
                    return True

        return False

    @staticmethod
    def _build_section_boundaries(
        text: str,
    ) -> list[tuple[int, str]]:
        """
        Return the start offset of each section's content,
        rather than the start of its heading.
        """
        boundaries = [(0, "Header")]
        offset = 0

        for line in text.splitlines(keepends=True):
            heading = _normalize_heading(line)
            section = SECTION_HEADINGS.get(heading)

            if section:
                content_start = offset + len(line)
                boundaries.append((content_start, section))

            offset += len(line)

        boundaries.sort(key=lambda item: item[0])

        return boundaries

    @staticmethod
    def _section_for_offset(
        offset: int,
        boundaries: list[tuple[int, str]],
    ) -> str:
        section = "Header"

        for position, name in boundaries:
            if position > offset:
                break

            section = name

        return section

    @staticmethod
    def _to_original_offsets(
        start: int,
        end: int,
        offset_map: list[tuple[int, int]],
    ) -> tuple[int, int] | None:
        if start < 0 or end > len(offset_map) or start >= end:
            return None

        return (
            offset_map[start][0],
            offset_map[end - 1][1],
        )

    @staticmethod
    def _context_for_span(
        text: str,
        doc: spacy.tokens.Doc,
        offset_map: list[tuple[int, int]],
        start: int,
        end: int,
        section_boundaries: list[tuple[int, str]],
    ) -> str:
        """Return sentence context without including section headings."""

        original_range = SkillExtractor._to_original_offsets(
            start,
            end,
            offset_map,
        )

        if not original_range:
            return ""

        original_start, original_end = original_range

        section_start = 0
        next_section_start = len(text)

        for position, _ in section_boundaries:
            if position <= original_start:
                section_start = position
            elif position > original_start:
                next_section_start = position
                break

        for sentence in doc.sents:
            if sentence.start_char <= start and sentence.end_char >= end:
                sentence_range = SkillExtractor._to_original_offsets(
                    sentence.start_char,
                    sentence.end_char,
                    offset_map,
                )

                if sentence_range:
                    left = max(sentence_range[0], section_start)
                    right = min(sentence_range[1], next_section_start)

                    return _clean_context(text[left:right])

        left = max(0, original_start - 120, section_start)
        right = min(
            len(text),
            original_end + 120,
            next_section_start,
        )

        return _clean_context(text[left:right])

    def extract_skills(self, text: str) -> list[dict]:
        if not text or not text.strip():
            return []

        if self._model is None:
            raise RuntimeError("GLiNER model has not been loaded")

        started_at = time.perf_counter()

        normalized_text, offset_map = _normalize_whitespace_with_offsets(text)

        if not normalized_text:
            return []

        doc = self._nlp(normalized_text)

        section_boundaries = self._build_section_boundaries(text)

        # 1. Taxonomy matching

        taxonomy_matches = self._extract_taxonomy_matches(doc)

        candidates = list(taxonomy_matches)

        # 2. GLiNER inference

        with self._inference_lock, torch.inference_mode():
            entities = self._model.predict_entities(
                normalized_text,
                SKILL_LABELS,
                threshold=self.threshold,
            )

        for entity in entities:
            raw_candidate = entity.get("text", "")

            if not isinstance(raw_candidate, str):
                continue

            candidate = _clean_candidate(raw_candidate)

            if not candidate:
                continue

            candidate_start = entity.get("start")
            candidate_end = entity.get("end")

            if (
                not isinstance(candidate_start, int)
                or not isinstance(candidate_end, int)
                or candidate_start < 0
                or candidate_end <= candidate_start
                or candidate_end > len(normalized_text)
            ):
                continue

            normalized_candidate = _normalize_alias(candidate)

            if not normalized_candidate:
                continue

            taxonomy_entry = self._alias_lookup.get(normalized_candidate)

            if taxonomy_entry:
                canonical_name, category = taxonomy_entry
            else:
                if self._is_generic_extension(
                    normalized_text,
                    candidate_start,
                    candidate_end,
                    taxonomy_matches,
                ):
                    continue

                canonical_name = candidate
                category = "unclassified"

            score = entity.get("score")

            if not isinstance(score, (int, float)):
                score = None
            else:
                score = float(score)

                if not 0.0 <= score <= 1.0:
                    score = None

            candidates.append(
                {
                    "start": candidate_start,
                    "end": candidate_end,
                    "name": canonical_name,
                    "category": category,
                    "source": "gliner",
                    "model_score": score,
                }
            )

        # 3. Process candidates in document order

        candidates.sort(key=lambda item: (item["start"], item["end"]))

        extracted_by_name = {}

        for candidate in candidates:
            normalized_start = candidate["start"]
            normalized_end = candidate["end"]

            original_range = self._to_original_offsets(
                normalized_start,
                normalized_end,
                offset_map,
            )

            if not original_range:
                continue

            original_start, original_end = original_range

            matched_text = text[original_start:original_end]

            if not matched_text.strip():
                continue

            name = candidate["name"]
            category = candidate["category"]
            key = _normalize_alias(name)

            if not key:
                continue

            section = self._section_for_offset(
                original_start,
                section_boundaries,
            )

            context = self._context_for_span(
                text,
                doc,
                offset_map,
                normalized_start,
                normalized_end,
                section_boundaries,
            )

            source = candidate["source"]
            model_score = candidate["model_score"]

            skill = extracted_by_name.setdefault(
                key,
                {
                    "name": name,
                    "category": category,
                    "entity_type": _entity_type(category),
                    "evidence": [],
                    "sections": [],
                    "sources": [],
                },
            )

            # 4. Merge overlapping taxonomy and GLiNER evidence

            existing_evidence = next(
                (
                    item
                    for item in skill["evidence"]
                    if (original_start < item["end"] and original_end > item["start"])
                ),
                None,
            )

            if existing_evidence:
                merged_start = min(
                    original_start,
                    existing_evidence["start"],
                )
                merged_end = max(
                    original_end,
                    existing_evidence["end"],
                )

                existing_evidence["start"] = merged_start
                existing_evidence["end"] = merged_end
                existing_evidence["matched_text"] = text[merged_start:merged_end]

                if source not in existing_evidence["sources"]:
                    existing_evidence["sources"].append(source)

                if model_score is not None:
                    current_score = existing_evidence["model_score"]

                    if current_score is None or model_score > current_score:
                        existing_evidence["model_score"] = model_score

                # Keep the section and context consistent with the
                # merged evidence range.
                existing_evidence["section"] = self._section_for_offset(
                    merged_start,
                    section_boundaries,
                )

                existing_evidence["context"] = self._context_for_span(
                    text,
                    doc,
                    offset_map,
                    min(normalized_start, candidate["start"]),
                    max(normalized_end, candidate["end"]),
                    section_boundaries,
                )

            else:
                skill["evidence"].append(
                    {
                        "matched_text": matched_text,
                        "context": context,
                        "section": section,
                        "start": original_start,
                        "end": original_end,
                        "sources": [source],
                        "model_score": model_score,
                    }
                )

            if section not in skill["sections"]:
                skill["sections"].append(section)

            if source not in skill["sources"]:
                skill["sources"].append(source)

        # 5. Sort evidence but preserve section/document order

        extracted = list(extracted_by_name.values())

        for skill in extracted:
            skill["evidence"].sort(key=lambda item: item["start"])

        # Preserve the order in which skills first appeared.
        extracted.sort(
            key=lambda item: min(evidence["start"] for evidence in item["evidence"])
        )

        known_count = sum(skill["category"] != "unclassified" for skill in extracted)

        unclassified_count = len(extracted) - known_count

        elapsed = time.perf_counter() - started_at

        logger.info(
            "Skill extraction completed: %d known, %d unclassified, %.3f seconds",
            known_count,
            unclassified_count,
            elapsed,
        )

        return normalize_skills(extracted)
