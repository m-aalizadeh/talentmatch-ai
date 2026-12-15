from app.services.skill_normalizer import normalize_skills


def make_evidence(start, end, source, section="experience"):
    return {
        "matched_text": "React.js",
        "context": "Built applications using React.js",
        "section": section,
        "start": start,
        "end": end,
        "sources": [source],
        "model_score": 0.9 if source == "gliner" else None,
    }


def test_aliases_are_merged_into_canonical_skill():
    skills = [
        {
            "name": "React.js",
            "category": "frontend",
            "entity_type": "technology",
            "evidence": [make_evidence(10, 18, "taxonomy_matcher")],
            "sections": ["experience"],
            "sources": ["taxonomy_matcher"],
        },
        {
            "name": "React",
            "category": "frontend",
            "entity_type": "technology",
            "evidence": [make_evidence(30, 38, "gliner")],
            "sections": ["skills"],
            "sources": ["gliner"],
        },
    ]

    result = normalize_skills(skills)

    assert len(result) == 1
    assert result[0]["name"] == "React"
    assert len(result[0]["evidence"]) == 2
    assert set(result[0]["sources"]) == {
        "taxonomy_matcher",
        "gliner",
    }
    assert set(result[0]["sections"]) == {
        "experience",
        "skills",
    }


def test_same_evidence_span_merges_sources():
    skills = [
        {
            "name": "React.js",
            "category": "frontend",
            "entity_type": "technology",
            "evidence": [make_evidence(10, 18, "taxonomy_matcher")],
            "sections": ["experience"],
            "sources": ["taxonomy_matcher"],
        },
        {
            "name": "React",
            "category": "frontend",
            "entity_type": "technology",
            "evidence": [make_evidence(10, 18, "gliner")],
            "sections": ["experience"],
            "sources": ["gliner"],
        },
    ]

    result = normalize_skills(skills)

    assert len(result) == 1
    assert len(result[0]["evidence"]) == 1

    evidence = result[0]["evidence"][0]

    assert set(evidence["sources"]) == {
        "taxonomy_matcher",
        "gliner",
    }
    assert evidence["model_score"] == 0.9


def test_distinct_skills_are_not_merged():
    skills = [
        {
            "name": "JWT",
            "category": "security",
            "entity_type": "technology",
            "evidence": [],
            "sections": ["skills"],
            "sources": ["taxonomy_matcher"],
        },
        {
            "name": "RBAC",
            "category": "security",
            "entity_type": "technology",
            "evidence": [],
            "sections": ["skills"],
            "sources": ["taxonomy_matcher"],
        },
    ]

    result = normalize_skills(skills)

    assert len(result) == 2
    assert {skill["name"] for skill in result} == {"JWT", "RBAC"}


def test_unknown_skill_is_preserved():
    skills = [
        {
            "name": "SomeUnknownTool",
            "category": "unclassified",
            "entity_type": "unknown",
            "evidence": [],
            "sections": ["skills"],
            "sources": ["gliner"],
        }
    ]

    result = normalize_skills(skills)

    assert len(result) == 1
    assert result[0]["name"] == "SomeUnknownTool"
    assert result[0]["category"] == "unclassified"


def test_skills_without_evidence_keep_their_order():
    skills = [
        {
            "name": "JWT",
            "category": "security",
            "entity_type": "technology",
            "evidence": [],
            "sections": [],
            "sources": [],
        },
        {
            "name": "RBAC",
            "category": "security",
            "entity_type": "technology",
            "evidence": [],
            "sections": [],
            "sources": [],
        },
    ]

    result = normalize_skills(skills)

    assert [skill["name"] for skill in result] == ["JWT", "RBAC"]


def test_es6_plus_is_normalized_to_javascript():
    skills = [
        {
            "name": "JavaScript",
            "category": "programming_language",
            "entity_type": "skill",
            "evidence": [],
            "sections": ["Skills"],
            "sources": ["taxonomy_matcher"],
        },
        {
            "name": "ES6+",
            "category": "programming_language",
            "entity_type": "skill",
            "evidence": [],
            "sections": ["Skills"],
            "sources": ["gliner"],
        },
    ]

    result = normalize_skills(skills)

    assert len(result) == 1
    assert result[0]["name"] == "JavaScript"
    assert result[0]["sources"] == [
        "taxonomy_matcher",
        "gliner",
    ]
