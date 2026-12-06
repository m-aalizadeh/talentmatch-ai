from app.services.skill_extractor import extract_skills


def test_extract_canonical_skill_names():
    text = "I have experience with Python, JavaScript, React and PostgreSQL."

    result = extract_skills(text)

    skill_names = [skill["name"] for skill in result]

    assert "Python" in skill_names
    assert "JavaScript" in skill_names
    assert "React" in skill_names
    assert "PostgreSQL" in skill_names


def test_extract_skill_aliases():
    text = "Experienced in JS, TS, NodeJS and Postgres."

    result = extract_skills(text)

    skill_names = [skill["name"] for skill in result]

    assert "JavaScript" in skill_names
    assert "TypeScript" in skill_names
    assert "Node.js" in skill_names
    assert "PostgreSQL" in skill_names


def test_java_does_not_match_javascript():
    text = "I am a JavaScript developer."

    result = extract_skills(text)

    skill_names = [skill["name"] for skill in result]

    assert "JavaScript" in skill_names
    assert "Java" not in skill_names


def test_extract_skill_category():
    text = "I work with Python and React."

    result = extract_skills(text)

    skills = {skill["name"]: skill["category"] for skill in result}

    assert skills["Python"] == "programming_language"
    assert skills["React"] == "frontend"


def test_empty_text_returns_empty_list():
    assert extract_skills("") == []
    assert extract_skills("   ") == []


def test_duplicate_skill_is_not_returned():
    text = "Python, Python and Python."

    result = extract_skills(text)

    python_skills = [skill for skill in result if skill["name"] == "Python"]

    assert len(python_skills) == 1


def test_short_alias_requires_uppercase():
    assert any(skill["name"] == "JavaScript" for skill in extract_skills("I know JS."))

    assert not any(
        skill["name"] == "JavaScript"
        for skill in extract_skills("The js variable is defined here.")
    )


def test_go_is_detected_through_golang():
    result = extract_skills("I have experience with Golang.")

    assert any(skill["name"] == "Go" for skill in result)
