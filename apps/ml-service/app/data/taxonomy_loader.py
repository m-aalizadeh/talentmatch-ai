import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TAXONOMY_DIR = Path(__file__).resolve().parent / "taxonomies"


def _normalize_alias(value: str) -> str:
    """Normalize an alias for collision detection."""
    value = unicodedata.normalize("NFKC", value)
    value = value.casefold().strip()
    return re.sub(r"[\s._-]+", "", value)


def load_taxonomy(filename: str) -> dict[str, dict[str, Any]]:
    """
    Load and validate a taxonomy JSON file.

    Expected structure:
    {
        "Canonical Name": {
            "aliases": ["Alias 1", "Alias 2"],
            "category": "category_name"
        }
    }
    """
    file_path = TAXONOMY_DIR / filename

    if not file_path.is_file():
        raise FileNotFoundError(f"Taxonomy file not found: {file_path}")

    try:
        with file_path.open("r", encoding="utf-8") as file:
            taxonomy = json.load(file)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in taxonomy file {filename}: {exc}") from exc

    if not isinstance(taxonomy, dict):
        raise TypeError(f"Taxonomy {filename} must contain a JSON object.")

    alias_owners: dict[str, str] = {}

    for canonical_name, metadata in taxonomy.items():
        if not isinstance(canonical_name, str) or not canonical_name.strip():
            raise ValueError(
                f"Invalid canonical name in {filename}: {canonical_name!r}"
            )

        if not isinstance(metadata, dict):
            raise TypeError(f"Metadata for {canonical_name!r} must be an object.")

        aliases = metadata.get("aliases")
        category = metadata.get("category")

        if not isinstance(aliases, list):
            raise TypeError(f"'aliases' for {canonical_name!r} must be a list.")

        if not all(isinstance(alias, str) and alias.strip() for alias in aliases):
            raise ValueError(
                f"All aliases for {canonical_name!r} must be non-empty strings."
            )

        if not isinstance(category, str) or not category.strip():
            raise ValueError(
                f"'category' for {canonical_name!r} must be a non-empty string."
            )

        names = [canonical_name, *aliases]

        for name in names:
            normalized = _normalize_alias(name)

            existing_owner = alias_owners.get(normalized)

            if existing_owner and existing_owner != canonical_name:
                raise ValueError(
                    f"Taxonomy alias collision in {filename}: "
                    f"{name!r} belongs to both "
                    f"{existing_owner!r} and {canonical_name!r}."
                )

            alias_owners[normalized] = canonical_name

    return taxonomy


SKILL_DICTIONARY = load_taxonomy("skills.json")
JOB_ROLE_TAXONOMY = load_taxonomy("job_roles.json")


def load_json_file(filename: str) -> Any:
    file_path = TAXONOMY_DIR / filename

    if not file_path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {file_path}")

    try:
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {filename}: {exc}") from exc


def load_skill_extractor_config() -> dict[str, Any]:
    config = load_json_file("skill_extractor_config.json")

    if not isinstance(config, dict):
        raise TypeError("Skill extractor config must be a JSON object.")

    list_fields = [
        "skill_labels",
        "case_sensitive_terms",
        "ambiguous_canonical_terms",
    ]

    for field in list_fields:
        values = config.get(field)

        if not isinstance(values, list) or not all(
            isinstance(value, str) and value.strip() for value in values
        ):
            raise ValueError(f"'{field}' must be a list of non-empty strings.")

    entity_types = config.get("entity_type_by_category")

    if not isinstance(entity_types, dict) or not all(
        isinstance(key, str)
        and key.strip()
        and isinstance(value, str)
        and value.strip()
        for key, value in entity_types.items()
    ):
        raise ValueError("'entity_type_by_category' must be a valid string mapping.")

    return config


SKILL_EXTRACTOR_CONFIG = load_skill_extractor_config()
