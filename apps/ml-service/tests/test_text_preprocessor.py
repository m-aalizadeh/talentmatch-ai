import pytest
from app.services.text_preprocessor import normalize_text


def test_normalize_extra_spaces():
    text = "  Senior   Software    Engineer  "
    result = normalize_text(text)

    assert result == "Senior Software Engineer"


def test_normalize_multiple_newlines():
    text = "Name\n\n\n\nSkills"
    result = normalize_text(text)

    assert result == "Name\n\nSkills"


def test_normalize_line_endings():
    text = "Name\r\nSkills\rExperience"
    result = normalize_text(text)

    assert result == "Name\nSkills\nExperience"


def test_normalize_unicode():
    text = "Software Engineer \ufb01"
    result = normalize_text(text)

    assert result == "Software Engineer fi"


def test_preserve_tabs_and_newlines():
    text = "Name\tEngineer\nSkills"
    result = normalize_text(text)

    assert result == "Name Engineer\nSkills"


def test_empty_string():
    assert normalize_text("") == ""


def test_non_string_input():
    with pytest.raises(TypeError):
        normalize_text(123)
