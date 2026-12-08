import bisect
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

logger = logging.getLogger(__name__)

# GLiNER discovers open-vocabulary skill candidates. Its predicted labels are
# intentionally not used as final skill categories.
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
    "JS", "TS", "ML", "DL", "MUI", "JWT", "RBAC",
    "React", "Vue", "Express",
}
AMBIGUOUS_CANONICAL_TERMS = {"Go"}

GENERIC_SKILL_EXTENSIONS = {
    "algorithm", "algorithms", "application", "applications", "concept",
    "concepts", "experience", "expertise", "framework", "frameworks",
    "library", "libraries", "method", "methods", "model", "models",
    "platform", "platforms", "skill", "skills", "solution", "solutions",
    "system", "systems", "technology", "technologies", "technique",
    "techniques", "tool", "tools",
}

# Section names found in common resume layouts. Matching is exact after
# upper-casing and removing decorative punctuation, so body text is not
# accidentally interpreted as a section heading.
SECTION_HEADINGS = {
    "ABOUT": "About",
    "PROFILE": "About",
    "SUMMARY": "About",
    "PROFESSIONAL SUMMARY": "About",
    "SKILLS": "Skills",
    "TECHNICAL SKILLS": "Skills",
    "CORE SKILLS": "Skills",
    "EXPERIENCE": "Experience",
    "WORK EXPERIENCE": "Experience",
    "PROFESSIONAL EXPERIENCE": "Experience",
    "EMPLOYMENT HISTORY": "Experience",
    "PERSONAL PROJECTS": "Projects",
    "PROJECTS": "Projects",
    "EDUCATION": "Education",
    "ACADEMIC BACKGROUND": "Education",
    "CERTIFICATIONS": "Certifications",
    "CERTIFICATES": "Certifications",
}

ENTITY_TYPE_BY_CATEGORY = {
    "programming_language": "programming_language",
    "frontend": "technology",
    "backend": "technology",
    "database": "technology",
    "devops": "technology",
    "cloud": "technology",
    "ai_ml": "technology",
    "data_science": "technology",
    "tools": "tool",
    "security": "security_control",
    "engineering_practice": "engineering_practice",
    "methodology": "methodology",
    "api_standards": "api_standard",
    "unclassified": "unclassified",
}


def _normalize_alias(value: str) -> str:
    """Normalize common formatting differences while preserving C# and C++."""
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    return re.sub(r"[\s._-]+", "", normalized)


def _clean_candidate(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value.strip(" \t\r\n,;:()[]{}")


def _clean_context(value: str) -> str:
    # Sentencizer may include a bare resume heading when the previous block
    # has no terminal punctuation. Remove heading-only lines from evidence.
    lines = [
        line.strip()
        for line in value.splitlines()
        if line.strip() and _normalize_heading(line) not in SECTION_HEADINGS
    ]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def _normalize_heading(line: str) -> str:
    value = unicodedata.normalize("NFKC", line).upper().strip()
    value = re.sub(r"[^A-Z0-9 ]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


class SkillExtractor:
    def __init__(self) -> None:
        self.model_name = os.getenv(
            "GLINER_MODEL_NAME",
            "urchade/gliner_small-v2.1",
        )
        self.threshold = float(os.getenv("GLINER_THRESHOLD", "0.5"))
        self.local_files_only = (
            os.getenv("GLINER_LOCAL_FILES_ONLY", "true").casefold() == "true"
        )

        self._model: GLiNER | None = None
        self._inference_lock = threading.Lock()
        self._alias_lookup = self._build_alias_lookup()

        # Tokenization, phrase matching, and sentence boundaries are enough for
        # this service; loading a statistical spaCy pipeline is unnecessary.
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
        self._phrase_metadata: dict[int, tuple[str, str]] = {}
        self._build_phrase_matchers()

    @staticmethod
    def _build_alias_lookup() -> dict[str, tuple[str, str]]:
        lookup: dict[str, tuple[str, str]] = {}

        for canonical_name, metadata in SKILL_DICTIONARY.items():
            category = metadata["category"]
            aliases = [canonical_name, *metadata.get("aliases", [])]

            for alias in aliases:
                if not alias or not alias.strip():
                    continue

                normalized_alias = _normalize_alias(alias)
                existing = lookup.get(normalized_alias)

                if existing and existing[0] != canonical_name:
                    raise ValueError(
                        f"Skill alias collision: {alias!r} maps to both "
                        f"{existing[0]!r} and {canonical_name!r}"
                    )

                lookup[normalized_alias] = (canonical_name, category)

        return lookup

    def _build_phrase_matchers(self) -> None:
        insensitive_patterns: dict[int, list[spacy.tokens.Doc]] = {}
        sensitive_patterns: dict[int, list[spacy.tokens.Doc]] = {}

        for canonical_name, metadata in SKILL_DICTIONARY.items():
            category = metadata["category"]
            match_key = f"SKILL::{canonical_name}"
            match_id = self._nlp.vocab.strings.add(match_key)
            self._phrase_metadata[match_id] = (canonical_name, category)

            aliases = [canonical_name, *metadata.get("aliases", [])]
            seen_patterns: set[tuple[str, ...]] = set()

            for alias in aliases:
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

                is_case_sensitive = alias in CASE_SENSITIVE_TERMS
                pattern_key = tuple(
                    token.text if is_case_sensitive else token.lower_
                    for token in pattern
                )
                if pattern_key in seen_patterns:
                    continue
                seen_patterns.add(pattern_key)

                if is_case_sensitive:
                    sensitive_patterns.setdefault(match_id, []).append(pattern)
                else:
                    insensitive_patterns.setdefault(match_id, []).append(pattern)

        for match_id, patterns in insensitive_patterns.items():
            self._case_insensitive_matcher.add(
                self._nlp.vocab.strings[match_id], patterns
            )
        for match_id, patterns in sensitive_patterns.items():
            self._case_sensitive_matcher.add(
                self._nlp.vocab.strings[match_id], patterns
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
        logger.info("GLiNER model loaded and ready for inference")

    @staticmethod
    def _normalize_whitespace_with_offsets(text: str) -> tuple[str, list[int]]:
        """Collapse whitespace runs and retain normalized-to-original offsets."""
        normalized_chars: list[str] = []
        normalized_to_original: list[int] = []
        index = 0

        while index < len(text):
            if text[index].isspace():
                normalized_chars.append(" ")
                normalized_to_original.append(index)
                index += 1
                while index < len(text) and text[index].isspace():
                    index += 1
                continue

            normalized_chars.append(text[index])
            normalized_to_original.append(index)
            index += 1

        return "".join(normalized_chars), normalized_to_original

    def _extract_taxonomy_matches(
        self,
        doc: spacy.tokens.Doc,
        offset_map: list[int],
    ) -> list[dict]:
        matches: list[dict] = []

        for matcher in (
            self._case_insensitive_matcher,
            self._case_sensitive_matcher,
        ):
            for match_id, start_token, end_token in matcher(doc):
                span = doc[start_token:end_token]
                canonical_name, category = self._phrase_metadata[match_id]
                original_start = offset_map[span.start_char]
                original_end = offset_map[span.end_char - 1] + 1

                matches.append(
                    {
                        "start": original_start,
                        "end": original_end,
                        "name": canonical_name,
                        "category": category,
                        "source": "taxonomy_matcher",
                        "model_score": None,
                    }
                )

        return matches

    @staticmethod
    def _is_generic_extension(
        text: str,
        candidate_start: int,
        candidate_end: int,
        known_matches: list[dict],
    ) -> bool:
        """Filter broad GLiNER spans that only add generic words to a known skill."""
        for known in known_matches:
            known_start = known["start"]
            known_end = known["end"]

            if candidate_start <= known_start and candidate_end >= known_end:
                prefix = text[candidate_start:known_start]
                suffix = text[known_end:candidate_end]
                extension_text = f"{prefix} {suffix}"
                extension_words = re.findall(r"[A-Za-z0-9+#.]+", extension_text)
                if extension_words and all(
                    word.casefold() in GENERIC_SKILL_EXTENSIONS
                    for word in extension_words
                ):
                    return True

        return False

    @staticmethod
    def _build_section_boundaries(text: str) -> list[tuple[int, str]]:
        boundaries: list[tuple[int, str]] = [(0, "Header")]
        offset = 0

        for line in text.splitlines(keepends=True):
            heading = _normalize_heading(line)
            section = SECTION_HEADINGS.get(heading)
            if section:
                boundaries.append((offset, section))
            offset += len(line)

        return boundaries

    @staticmethod
    def _section_for_offset(
        offset: int,
        section_boundaries: list[tuple[int, str]],
    ) -> str:
        section = "Header"
        for boundary_offset, boundary_section in section_boundaries:
            if boundary_offset > offset:
                break
            section = boundary_section
        return section

    @staticmethod
    def _context_for_span(
        text: str,
        doc: spacy.tokens.Doc,
        offset_map: list[int],
        start: int,
        end: int,
    ) -> str:
        """Return the sentence containing a mention, preserving original wording."""
        normalized_start = bisect.bisect_left(offset_map, start)
        if normalized_start >= len(doc.text):
            left = max(0, start - 120)
            right = min(len(text), end + 120)
            return _clean_context(text[left:right])

        for sentence in doc.sents:
            if sentence.start_char <= normalized_start < sentence.end_char:
                original_start = offset_map[sentence.start_char]
                original_end = offset_map[sentence.end_char - 1] + 1
                return _clean_context(text[original_start:original_end])

        left = max(0, start - 120)
        right = min(len(text), end + 120)
        return _clean_context(text[left:right])

    @staticmethod
    def _entity_type(category: str) -> str:
        return ENTITY_TYPE_BY_CATEGORY.get(category, "unclassified")

    def extract_skills(self, text: str) -> list[dict]:
        if not text or not text.strip():
            return []
        if self._model is None:
            raise RuntimeError("GLiNER model has not been loaded")

        started_at = time.perf_counter()
        normalized_text, offset_map = self._normalize_whitespace_with_offsets(text)
        doc = self._nlp(normalized_text)
        section_boundaries = self._build_section_boundaries(text)

        taxonomy_matches = self._extract_taxonomy_matches(doc, offset_map)

        with self._inference_lock, torch.inference_mode():
            entities = self._model.predict_entities(
                text,
                SKILL_LABELS,
                threshold=self.threshold,
            )

        candidates = list(taxonomy_matches)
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
                or candidate_end > len(text)
                or candidate_start >= candidate_end
            ):
                candidate_start = text.casefold().find(candidate.casefold())
                if candidate_start < 0:
                    continue
                candidate_end = candidate_start + len(candidate)

            normalized_candidate = _normalize_alias(candidate)
            if not normalized_candidate:
                continue

            taxonomy_entry = self._alias_lookup.get(normalized_candidate)
            score = entity.get("score")
            try:
                model_score = float(score) if score is not None else None
            except (TypeError, ValueError):
                model_score = None

            if taxonomy_entry:
                canonical_name, category = taxonomy_entry
                candidates.append(
                    {
                        "start": candidate_start,
                        "end": candidate_end,
                        "name": canonical_name,
                        "category": category,
                        "source": "gliner",
                        "model_score": model_score,
                    }
                )
                continue

            if self._is_generic_extension(
                text,
                candidate_start,
                candidate_end,
                taxonomy_matches,
            ):
                continue

            candidates.append(
                {
                    "start": candidate_start,
                    "end": candidate_end,
                    "name": candidate,
                    "category": "unclassified",
                    "source": "gliner",
                    "model_score": model_score,
                }
            )

        # Aggregate repeated mentions of each canonical skill. Overlapping
        # detections of the same mention are merged and retain both provenance
        # sources; separate mentions keep separate evidence records.
        grouped: dict[str, dict] = {}
        candidates.sort(
            key=lambda item: (
                item["start"],
                item["end"],
                0 if item["source"] == "taxonomy_matcher" else 1,
            )
        )

        for candidate in candidates:
            name = candidate["name"]
            category = candidate["category"]
            skill_key = _normalize_alias(name)
            if not skill_key:
                continue

            group = grouped.setdefault(
                skill_key,
                {
                    "name": name,
                    "category": category,
                    "entity_type": self._entity_type(category),
                    "evidence_by_span": {},
                },
            )

            start = candidate["start"]
            end = candidate["end"]
            overlapping_key = None
            for existing_start, existing_end in group["evidence_by_span"]:
                if start < existing_end and end > existing_start:
                    overlapping_key = (existing_start, existing_end)
                    break

            if overlapping_key is None:
                evidence_start, evidence_end = start, end
                evidence_item = {
                    "matched_text": text[start:end],
                    "context": self._context_for_span(
                        text, doc, offset_map, start, end
                    ),
                    "section": self._section_for_offset(start, section_boundaries),
                    "start": start,
                    "end": end,
                    "sources": [candidate["source"]],
                    "model_score": candidate["model_score"],
                }
                group["evidence_by_span"][(evidence_start, evidence_end)] = evidence_item
                continue

            evidence_item = group["evidence_by_span"].pop(overlapping_key)
            # Prefer the wider exact mention, e.g. "JWT-based authentication"
            # over the shorter nested "JWT", while keeping its own offsets.
            if (end - start) > (evidence_item["end"] - evidence_item["start"]):
                evidence_item["matched_text"] = text[start:end]
                evidence_item["start"] = start
                evidence_item["end"] = end
                evidence_item["section"] = self._section_for_offset(start, section_boundaries)
                evidence_item["context"] = self._context_for_span(
                    text, doc, offset_map, start, end
                )
            if candidate["source"] not in evidence_item["sources"]:
                evidence_item["sources"].append(candidate["source"])
            score = candidate["model_score"]
            if score is not None:
                previous_score = evidence_item["model_score"]
                evidence_item["model_score"] = (
                    score if previous_score is None else max(previous_score, score)
                )
            new_key = (evidence_item["start"], evidence_item["end"])
            group["evidence_by_span"][new_key] = evidence_item

        extracted: list[dict] = []
        for group in grouped.values():
            evidence = sorted(
                group["evidence_by_span"].values(),
                key=lambda item: item["start"],
            )
            sections = list(dict.fromkeys(item["section"] for item in evidence))
            sources = list(
                dict.fromkeys(
                    source
                    for item in evidence
                    for source in item["sources"]
                )
            )

            extracted.append(
                {
                    "name": group["name"],
                    "category": group["category"],
                    "entity_type": group["entity_type"],
                    "evidence": evidence,
                    "sections": sections,
                    "sources": sources,
                }
            )

        known_count = sum(skill["category"] != "unclassified" for skill in extracted)
        unclassified_count = len(extracted) - known_count
        elapsed = time.perf_counter() - started_at
        # Never log resume text, evidence snippets, or extracted names.
        logger.info(
            "Skill extraction completed: %d known, %d unclassified, %.3f seconds",
            known_count,
            unclassified_count,
            elapsed,
        )

        return extracted
