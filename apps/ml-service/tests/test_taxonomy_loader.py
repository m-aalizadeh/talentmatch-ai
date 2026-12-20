import json

import pytest
from app.data import taxonomy_loader


def write_json(directory, filename, data):
    directory.mkdir(parents=True, exist_ok=True)
    file_path = directory / filename

    if isinstance(data, str):
        file_path.write_text(data, encoding="utf-8")
    else:
        file_path.write_text(
            json.dumps(data),
            encoding="utf-8",
        )

    return file_path


def test_load_taxonomy_successfully(tmp_path, monkeypatch):
    taxonomy = {
        "Python": {
            "aliases": ["Py"],
            "category": "programming_language",
        }
    }

    write_json(tmp_path, "skills.json", taxonomy)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    result = taxonomy_loader.load_taxonomy("skills.json")

    assert result == taxonomy


def test_load_taxonomy_file_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(FileNotFoundError):
        taxonomy_loader.load_taxonomy("missing.json")


def test_load_taxonomy_invalid_json(tmp_path, monkeypatch):
    write_json(tmp_path, "skills.json", "{invalid json")
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(ValueError, match="Invalid JSON"):
        taxonomy_loader.load_taxonomy("skills.json")


def test_load_taxonomy_requires_json_object(tmp_path, monkeypatch):
    write_json(tmp_path, "skills.json", [])
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(TypeError, match="JSON object"):
        taxonomy_loader.load_taxonomy("skills.json")


def test_load_taxonomy_rejects_alias_collision(tmp_path, monkeypatch):
    taxonomy = {
        "Python": {
            "aliases": ["Py"],
            "category": "programming_language",
        },
        "Py": {
            "aliases": [],
            "category": "programming_language",
        },
    }

    write_json(tmp_path, "skills.json", taxonomy)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(ValueError, match="alias collision"):
        taxonomy_loader.load_taxonomy("skills.json")


def test_load_taxonomy_rejects_invalid_aliases(tmp_path, monkeypatch):
    taxonomy = {
        "Python": {
            "aliases": ["Py", 123],
            "category": "programming_language",
        }
    }

    write_json(tmp_path, "skills.json", taxonomy)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(ValueError, match="non-empty strings"):
        taxonomy_loader.load_taxonomy("skills.json")


def test_load_skill_extractor_config_successfully(tmp_path, monkeypatch):
    config = {
        "skill_labels": ["programming language"],
        "case_sensitive_terms": ["JS"],
        "ambiguous_canonical_terms": ["Go"],
        "entity_type_by_category": {"programming_language": "programming_language"},
    }

    write_json(tmp_path, "skill_extractor_config.json", config)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    result = taxonomy_loader.load_skill_extractor_config()

    assert result == config


def test_load_skill_extractor_config_rejects_invalid_lists(tmp_path, monkeypatch):
    config = {
        "skill_labels": ["programming language"],
        "case_sensitive_terms": "JS",
        "ambiguous_canonical_terms": ["Go"],
        "entity_type_by_category": {"programming_language": "programming_language"},
    }

    write_json(tmp_path, "skill_extractor_config.json", config)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(ValueError, match="case_sensitive_terms"):
        taxonomy_loader.load_skill_extractor_config()


def test_load_skill_extractor_config_rejects_invalid_mapping(tmp_path, monkeypatch):
    config = {
        "skill_labels": ["programming language"],
        "case_sensitive_terms": ["JS"],
        "ambiguous_canonical_terms": ["Go"],
        "entity_type_by_category": ["invalid"],
    }

    write_json(tmp_path, "skill_extractor_config.json", config)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(ValueError, match="entity_type_by_category"):
        taxonomy_loader.load_skill_extractor_config()


def test_load_job_role_taxonomy_successfully(tmp_path, monkeypatch):
    taxonomy = {
        "Backend Developer": {
            "aliases": ["Backend Engineer"],
            "category": "software_development",
        },
        "QA Engineer": {
            "aliases": ["Quality Assurance Engineer"],
            "category": "quality_assurance",
        },
    }

    write_json(tmp_path, "job_roles.json", taxonomy)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    result = taxonomy_loader.load_taxonomy("job_roles.json")

    assert result == taxonomy
    assert len(result) == 2


def test_load_job_role_taxonomy_rejects_alias_collision(tmp_path, monkeypatch):
    taxonomy = {
        "Backend Developer": {
            "aliases": ["Software Engineer"],
            "category": "software_development",
        },
        "Software Engineer": {
            "aliases": [],
            "category": "software_development",
        },
    }

    write_json(tmp_path, "job_roles.json", taxonomy)
    monkeypatch.setattr(taxonomy_loader, "TAXONOMY_DIR", tmp_path)

    with pytest.raises(ValueError, match="alias collision"):
        taxonomy_loader.load_taxonomy("job_roles.json")
