import pytest
from app.schemas.skill import SkillExtractionResponse
from app.services.skill_extractor import SKILL_LABELS, SkillExtractor
from pydantic import ValidationError


class FakeGLiNER:
    """Deterministic GLiNER substitute; no model weights or network are needed."""

    def __init__(self, entities=None):
        self.entities = entities or []
        self.received_labels = None
        self.received_threshold = None

    def predict_entities(self, text, labels, threshold):
        self.received_labels = labels
        self.received_threshold = threshold
        return self.entities


def make_entity(text: str, source_text: str, score: float = 0.91):
    start = source_text.index(text)
    return {
        "text": text,
        "start": start,
        "end": start + len(text),
        "label": "technical skill",
        "score": score,
    }


def create_extractor(text: str = "", *entity_texts: str):
    entities = [make_entity(item, text) for item in entity_texts]
    extractor = SkillExtractor()
    extractor._model = FakeGLiNER(entities)
    return extractor


def _by_name(results):
    return {item["name"]: item for item in results}


def test_known_taxonomy_skill_is_found_even_if_gliner_misses_it():
    text = "I build web applications using Next.js."
    result = create_extractor(text).extract_skills(text)

    assert [item["name"] for item in result] == ["Next.js"]
    assert result[0]["category"] == "frontend"
    assert result[0]["sections"] == ["Header"]


def test_pdf_line_wrapped_phrases_keep_original_evidence_offsets():
    text = "ABOUT\nExperienced in API\nintegration and software\narchitecture."
    result = create_extractor(text).extract_skills(text)
    skills = _by_name(result)

    assert set(skills) == {"API Integration", "Software Architecture"}
    api_evidence = skills["API Integration"]["evidence"][0]
    assert api_evidence["matched_text"] == "API\nintegration"
    assert api_evidence["section"] == "About"
    assert (
        text[api_evidence["start"] : api_evidence["end"]]
        == api_evidence["matched_text"]
    )


def test_api_integration_plural_is_normalized_with_evidence():
    text = "EXPERIENCE\nCollaborated on backend API integrations."
    result = create_extractor(text).extract_skills(text)
    item = result[0]

    assert item["name"] == "API Integration"
    assert item["evidence"][0]["matched_text"] == "API integrations"
    assert item["evidence"][0]["section"] == "Experience"


def test_aliases_are_normalized_by_taxonomy_matcher():
    text = "SKILLS\nOur stack includes JS, TS, NodeJS, Postgres, ReactJS, K8s."
    result = create_extractor(text).extract_skills(text)

    assert [item["name"] for item in result] == [
        "JavaScript",
        "TypeScript",
        "Node.js",
        "PostgreSQL",
        "React",
        "Kubernetes",
    ]
    assert all(item["sections"] == ["Skills"] for item in result)


def test_java_does_not_match_javascript():
    text = "ABOUT\nI am a JavaScript developer."
    names = [item["name"] for item in create_extractor(text).extract_skills(text)]
    assert "JavaScript" in names
    assert "Java" not in names


def test_short_ambiguous_alias_requires_expected_case():
    upper_text = "SKILLS\nI work with JS and TS."
    lower_text = "SKILLS\nThe js variable and tsconfig are used here."

    assert [
        item["name"] for item in create_extractor(upper_text).extract_skills(upper_text)
    ] == ["JavaScript", "TypeScript"]
    assert create_extractor(lower_text).extract_skills(lower_text) == []


def test_go_is_detected_through_golang_but_not_common_verb():
    golang_text = "SKILLS\nI have experience with Golang."
    ordinary_text = "ABOUT\nI want to go to the office."
    programming_text = "SKILLS\nGo programming and software development."

    assert create_extractor(golang_text).extract_skills(golang_text)[0]["name"] == "Go"
    assert create_extractor(ordinary_text).extract_skills(ordinary_text) == []
    assert create_extractor(programming_text).extract_skills(programming_text) == []


def test_gliner_candidate_is_normalized_and_model_score_is_preserved():
    text = "EXPERIENCE\nBuilt machine learning models with PyTorch."
    extractor = create_extractor(text, "PyTorch")
    result = _by_name(extractor.extract_skills(text))["PyTorch"]

    assert result["category"] == "ai_ml"
    assert result["entity_type"] == "technology"
    assert result["evidence"][0]["model_score"] == pytest.approx(0.91)
    assert result["evidence"][0]["sources"] == ["taxonomy_matcher", "gliner"]


def test_generic_gliner_extension_is_not_returned_as_an_extra_skill():
    text = "EXPERIENCE\nI develop machine learning models with PyTorch."
    extractor = create_extractor(text, "machine learning models", "PyTorch")
    result = extractor.extract_skills(text)

    assert [item["name"] for item in result] == ["Machine Learning", "PyTorch"]
    assert "machine learning models" not in [item["name"] for item in result]


def test_unknown_gliner_candidate_has_evidence_and_unclassified_type():
    text = "PROJECTS\nI have used ExampleFrameworkX in a side project."
    result = create_extractor(text, "ExampleFrameworkX").extract_skills(text)
    item = result[0]

    assert item["name"] == "ExampleFrameworkX"
    assert item["category"] == "unclassified"
    assert item["entity_type"] == "unclassified"
    assert item["sections"] == ["Projects"]
    assert (
        item["evidence"][0]["context"]
        == "I have used ExampleFrameworkX in a side project."
    )


def test_repeated_skill_mentions_preserve_evidence_across_sections():
    text = (
        "ABOUT\nSenior engineer experienced with React.\n"
        "SKILLS\nReact, TypeScript.\n"
        "EXPERIENCE\nBuilt production applications using React.\n"
        "PERSONAL PROJECTS\nCreated a blog using React."
    )
    result = _by_name(create_extractor(text).extract_skills(text))["React"]

    assert result["sections"] == ["About", "Skills", "Experience", "Projects"]
    assert len(result["evidence"]) == 4
    assert all(item["matched_text"] == "React" for item in result["evidence"])
    assert all(item["start"] < item["end"] for item in result["evidence"])


def test_overlapping_gliner_and_taxonomy_matches_merge_provenance():
    text = "SKILLS\nJWT-based authentication"
    extractor = create_extractor(text, "JWT-based authentication")
    result = _by_name(extractor.extract_skills(text))["JWT"]
    evidence = result["evidence"]

    assert len(evidence) == 1
    assert evidence[0]["matched_text"] == "JWT-based authentication"
    assert set(evidence[0]["sources"]) == {"taxonomy_matcher", "gliner"}
    assert evidence[0]["model_score"] == pytest.approx(0.91)


def test_evidence_contains_exact_offsets_and_sentence_context():
    text = (
        "ABOUT\nExperienced in frontend engineering. "
        "Built reusable React components for large applications.\n"
        "SKILLS\nReact, TypeScript."
    )
    result = _by_name(create_extractor(text).extract_skills(text))["React"]

    experience_evidence = next(
        item for item in result["evidence"] if item["section"] == "About"
    )
    assert experience_evidence["matched_text"] == "React"
    assert "Built reusable React components" in experience_evidence["context"]
    assert text[experience_evidence["start"] : experience_evidence["end"]] == "React"


def test_entity_type_is_derived_from_taxonomy_category():
    text = "SKILLS\nPython, Redux, JWT, Agile, Code Review, TM Forum Open APIs."
    items = _by_name(create_extractor(text).extract_skills(text))

    assert items["Python"]["entity_type"] == "programming_language"
    assert items["Redux"]["entity_type"] == "technology"
    assert items["JWT"]["entity_type"] == "security_control"
    assert items["Agile"]["entity_type"] == "methodology"
    assert items["Code Review"]["entity_type"] == "engineering_practice"
    assert items["TM Forum Open APIs"]["entity_type"] == "api_standard"


def test_response_schema_accepts_rich_evidence_fields():
    text = "SKILLS\nI use Python."
    results = create_extractor(text).extract_skills(text)
    response = SkillExtractionResponse.model_validate({"skills": results})

    assert response.skills[0].name == "Python"
    assert response.skills[0].evidence[0].section == "Skills"


def test_response_schema_rejects_invalid_model_score():
    payload = {
        "skills": [
            {
                "name": "Python",
                "category": "programming_language",
                "entity_type": "programming_language",
                "evidence": [
                    {
                        "matched_text": "Python",
                        "context": "I use Python.",
                        "section": "Skills",
                        "start": 0,
                        "end": 6,
                        "sources": ["gliner"],
                        "model_score": 1.5,
                    }
                ],
                "sections": ["Skills"],
                "sources": ["gliner"],
            }
        ]
    }
    with pytest.raises(ValidationError):
        SkillExtractionResponse.model_validate(payload)


def test_empty_text_returns_empty_list_without_model():
    extractor = SkillExtractor()
    assert extractor.extract_skills("") == []
    assert extractor.extract_skills("   ") == []


def test_non_empty_text_requires_loaded_model():
    extractor = SkillExtractor()
    with pytest.raises(RuntimeError, match="not been loaded"):
        extractor.extract_skills("I know Python.")


def test_gliner_receives_expected_candidate_labels():
    text = "SKILLS\nI use Python."
    extractor = create_extractor(text, "Python")
    extractor.extract_skills(text)

    assert extractor._model.received_labels == SKILL_LABELS
    assert extractor._model.received_threshold == extractor.threshold
