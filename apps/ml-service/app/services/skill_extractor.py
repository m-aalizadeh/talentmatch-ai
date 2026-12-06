import re

from app.data.skill_dictionary import SKILL_DICTIONARY


def extract_skills(text: str) -> list[dict[str, str]]:
    if not text or not text.strip():
        return []

    extracted_skills = []
    normalized_text = text.casefold()

    for skillname, metadata in SKILL_DICTIONARY.items():
        terms = [skillname, *metadata["aliases"]]

        if skillname == "Go":
            terms = ["Golang"]

        for term in terms:
            is_short_alias = len(term) <= 3 and term != skillname

            search_text = text if is_short_alias else normalized_text
            search_term = term if is_short_alias else term.casefold()

            pattern = r"(?<![a-zA-Z0-9])" + re.escape(search_term) + r"(?![a-zA-Z0-9])"

            flags = 0 if is_short_alias else re.IGNORECASE

            if re.search(pattern, search_text, flags):
                extracted_skills.append(
                    {"name": skillname, "category": metadata["category"]}
                )
                break
    return extracted_skills
