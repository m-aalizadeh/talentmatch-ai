import re
from urllib.parse import urlparse

SECTION_ALIASES = {
    "professional_summary": {
        "summary",
        "professional summary",
        "profile",
        "about",
        "career summary",
    },
    "work_experience": {
        "work experience",
        "professional experience",
        "experience",
        "employment history",
        "work history",
    },
    "education": {"education", "academic background", "academic history"},
    "skills": {"skills", "technical skills", "core competencies"},
    "certifications": {"certifications", "certificates", "licenses", "courses"},
    "languages": {"languages", "language skills"},
    "projects": {"projects", "personal projects", "academic projects"},
}

DATE_PATTERN = re.compile(
    r"\b(?:"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
    r"\s+\d{4}|\d{1,2}/\d{4}|\d{4}"
    r")\s*(?:-|–|—|to)\s*"
    r"(?:present|current|now|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
    r"\s+\d{4}|\d{1,2}/\d{4}|\d{4})",
    re.IGNORECASE,
)

WORK_MODE_PATTERNS = [
    (re.compile(r"\bremote\b", re.IGNORECASE), "Remote"),
    (re.compile(r"\bhybrid\b", re.IGNORECASE), "Hybrid"),
    (re.compile(r"\bon[\s-]?site\b|\bonsite\b", re.IGNORECASE), "On-site"),
]

MEASURABLE_METRIC_PATTERN = re.compile(
    r"""
    (?<!\w)
    (?:
        \d+(?:[,.]\d+)?\s*(?:%|\bpercent\b)
        |
        \d+(?:[,.]\d+)?\s*\+
        |
        \d{1,3}(?:,\d{3})+(?:\+)?
        |
        \d+(?:[,.]\d+)?\s*
        (?:users?|projects?|hours?|hrs?|days?|weeks?|months?|
           stakeholders?|customers?|clients?|requests?|transactions?|
           records?|endpoints?|reports?|applications?|apps?|teams?)
        \b
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)


def _clean_lines(text: str) -> list[str]:
    cleaned = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^[\s•*\-\uF0B7]+", "", line)
        line = re.sub(r"^ٍ", "", line)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            cleaned.append(line)
    return cleaned


def _normalize_heading(line: str) -> str:
    return re.sub(r"[^a-z ]", "", line.lower()).strip()


def _split_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current_section = "header"

    aliases = {
        alias: section for section, names in SECTION_ALIASES.items() for alias in names
    }

    for line in text.splitlines():
        candidate = _normalize_heading(line.rstrip(":"))

        if candidate in aliases:
            current_section = aliases[candidate]
            sections.setdefault(current_section, [])
            continue

        sections.setdefault(current_section, []).append(line)

    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


def _extract_email(text: str) -> str | None:
    match = re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        text,
        re.IGNORECASE,
    )
    return match.group(0) if match else None


def _extract_phone(text: str) -> str | None:
    candidates = re.findall(r"(?<!\w)\+?[\d][\d\s()./-]{7,}\d", text)
    for candidate in candidates:
        digits = re.sub(r"\D", "", candidate)
        if 8 <= len(digits) <= 15:
            return candidate.strip()
    return None


def _extract_links(text: str) -> dict:
    # Accept links with or without a scheme (e.g. github.com/user).
    pattern = re.compile(
        r"(?:(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com)/[^\s,;·]+)"
        r"|(?:https?://|www\.)[^\s,;·]+",
        re.IGNORECASE,
    )
    links = pattern.findall(text)
    result = {"linkedin": None, "github": None, "website": None}

    for link in links:
        link = link.rstrip(".,)")
        normalized = (
            link if re.match(r"^https?://", link, re.IGNORECASE) else f"https://{link}"
        )
        host = urlparse(normalized).netloc.lower().removeprefix("www.")

        if host == "linkedin.com" and result["linkedin"] is None:
            result["linkedin"] = normalized
        elif host == "github.com" and result["github"] is None:
            result["github"] = normalized
        elif result["website"] is None:
            result["website"] = normalized

    return result


def _extract_personal_information(text: str) -> dict:
    lines = _clean_lines(text)

    name = None
    for line in lines[:8]:
        if (
            len(line) <= 70
            and not re.search(r"[@\d]|(?:https?://|www\.)", line, re.IGNORECASE)
            and _normalize_heading(line) not in {"resume", "curriculum vitae", "cv"}
        ):
            name = line
            break

    location = None
    for line in lines[:8]:
        if "open to remote" in line.lower():
            location = line.split("·", 1)[0].strip() or None
            break

    links = _extract_links(text)
    return {
        "full_name": name,
        "email": _extract_email(text),
        "phone": _extract_phone(text),
        "location": location,
        **links,
    }


def _extract_date_range(text: str) -> tuple[str | None, str | None, bool | None]:
    match = DATE_PATTERN.search(text)
    if not match:
        return None, None, None

    value = match.group(0)
    parts = re.split(r"\s*(?:-|–|—|to)\s*", value, maxsplit=1, flags=re.IGNORECASE)

    start_date = parts[0].strip() if parts else None
    end_date = parts[1].strip() if len(parts) > 1 else None
    is_current = end_date.lower() in {"present", "current", "now"} if end_date else None

    return start_date, end_date, is_current


def _split_header_and_dates(
    line: str,
) -> tuple[str, str | None, str | None, bool | None, str]:
    match = DATE_PATTERN.search(line)
    if not match:
        return line, None, None, None, ""

    prefix = line[: match.start()].strip(" ·|,;")
    start_date, end_date, is_current = _extract_date_range(match.group(0))
    suffix = line[match.end() :].strip(" ·|,;")
    return prefix, start_date, end_date, is_current, suffix


def _is_experience_header(line: str) -> bool:
    prefix, start_date, end_date, _, _ = _split_header_and_dates(line)
    return bool(start_date and end_date and re.search(r"\s+[—–-]\s+", prefix))


def _parse_title_company_location(
    prefix: str,
) -> tuple[str | None, str | None, str | None]:
    parts = re.split(r"\s+[—–-]\s+", prefix, maxsplit=1)
    if len(parts) != 2:
        return None, None, None
    title = parts[0].strip() or None
    company_location = [part.strip() for part in parts[1].split(",") if part.strip()]
    company = company_location[0] if company_location else None
    location = ", ".join(company_location[1:]) or None
    return title, company, location


def _join_wrapped_bullets(lines: list[str]) -> list[str]:
    result: list[str] = []
    for line in lines:
        if (
            result
            and not re.match(r"^[•*\-\uF0B7]", line)
            and not _is_experience_header(line)
        ):
            result[-1] = f"{result[-1]} {line}".strip()
        else:
            result.append(line)
    return result


def _extract_work_mode(text: str) -> str | None:
    for pattern, work_mode in WORK_MODE_PATTERNS:
        if pattern.search(text):
            return work_mode
    return None


def _extract_work_experience(section_text: str) -> list[dict]:
    if not section_text.strip():
        return []

    records: list[list[str]] = []
    current: list[str] | None = None

    for line in section_text.splitlines():
        raw_line = line.strip()
        if not raw_line:
            continue

        normalized = re.sub(r"^[\s•*\-\uF0B7]+", "", raw_line).strip()

        if _is_experience_header(normalized):
            if current:
                records.append(current)

            current = [normalized]

        elif current is not None:
            # Keep the original line so bullet markers are not lost.
            current.append(raw_line)

    if current:
        records.append(current)

    result = []

    bullet_pattern = re.compile(r"^\s*(?:[•▪◦‣∙\uF0B7*]|\-)\s+")

    for block in records:
        header, *body = block

        prefix, start_date, end_date, is_current, suffix = _split_header_and_dates(
            header
        )

        job_title, company, location = _parse_title_company_location(prefix)

        # Extract work arrangement from the header suffix.
        work_mode = _extract_work_mode(suffix or header)

        # Preserve each bullet as a separate item.
        body_lines: list[str] = []

        for raw_item in body:
            item = raw_item.strip()
            if not item:
                continue

            bullet_match = bullet_pattern.match(item)

            if bullet_match:
                item = bullet_pattern.sub("", item).strip()

                if item:
                    body_lines.append(item)

            elif body_lines:
                # A non-bullet line is treated as a wrapped continuation
                # of the previous bullet.
                body_lines[-1] = (f"{body_lines[-1]} {item}").strip()

            else:
                body_lines.append(item)

        responsibilities = []
        achievements = []

        for item in body_lines:
            if MEASURABLE_METRIC_PATTERN.search(item):
                achievements.append(item)
            else:
                responsibilities.append(item)

        result.append(
            {
                "company": company,
                "job_title": job_title,
                "location": location,
                "employment_type": None,
                "work_mode": work_mode,
                "start_date": start_date,
                "end_date": end_date,
                "is_current": is_current,
                "responsibilities": responsibilities,
                "achievements": achievements,
            }
        )

    return result


def _extract_education(section_text: str) -> list[dict]:
    result = []
    for line in _clean_lines(section_text):
        prefix, start_date, end_date, _, _ = _split_header_and_dates(line)
        parts = re.split(r"\s+[—–-]\s+", prefix, maxsplit=1)
        if len(parts) == 2:
            degree = parts[0].strip()
            institution_location = [
                part.strip() for part in parts[1].split(",") if part.strip()
            ]
            institution = institution_location[0] if institution_location else None
            location = ", ".join(institution_location[1:]) or None
        else:
            degree, institution, location = None, prefix or None, None

        field_of_study = None
        field_match = re.search(r"\b(?:of|in)\s+(.+)$", degree or "", re.IGNORECASE)
        if field_match:
            field_of_study = field_match.group(1).strip()

        result.append(
            {
                "institution": institution,
                "degree": degree,
                "field_of_study": field_of_study,
                "location": location,
                "start_date": start_date,
                "end_date": end_date,
                "description": None,
            }
        )
    return result


def _extract_certifications(section_text: str) -> list[dict]:
    result = []
    for line in _clean_lines(section_text):
        parts = re.split(r"\s+[—–-]\s+", line, maxsplit=1)
        result.append(
            {
                "name": parts[0].strip(),
                "issuer": parts[1].strip() if len(parts) > 1 else None,
                "issue_date": None,
                "expiration_date": None,
                "credential_url": None,
            }
        )
    return result


def _extract_languages(section_text: str) -> list[dict]:
    result = []

    for line in _clean_lines(section_text):
        parts = re.split(r"\s*[-–|:]\s*", line, maxsplit=1)
        result.append(
            {
                "name": parts[0],
                "proficiency": parts[1] if len(parts) > 1 else None,
            }
        )

    return result


def _extract_projects(section_text: str) -> list[dict]:
    if not section_text.strip():
        return []

    url_pattern = re.compile(
        r"(?:(?:https?://)?(?:www\.)?github\.com/[^\s,;·]+|https?://[^\s,;·]+)",
        re.IGNORECASE,
    )
    records: list[dict] = []
    current: dict | None = None

    for raw_line in section_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^[\s•*\-\uF0B7]+", "", line)
        line = re.sub(r"^[\u064B-\u065F\u0670]+", "", line).strip()
        match = url_pattern.search(line)
        if match and ("—" in line or "–" in line):
            if current:
                records.append(current)
            name_prefix = line[: match.start()].strip().rstrip("—–- ")
            name = name_prefix.strip()
            url = match.group(0).rstrip(".,)")
            if not url.lower().startswith(("http://", "https://")):
                url = f"https://{url}"
            role = line[match.end() :].strip(" ·|-") or None
            current = {
                "name": name or None,
                "description_parts": [],
                "role": role,
                "technologies": [],
                "url": url,
                "start_date": None,
                "end_date": None,
            }
        elif current:
            current["description_parts"].append(line)

    if current:
        records.append(current)

    known_technologies = [
        "NestJS",
        "TypeScript",
        "MongoDB",
        "JWT",
        "Next.js",
        "Tailwind CSS",
        "Node.js",
        "Express.js",
        "React",
        "Python",
        "MySQL",
        "PostgreSQL",
    ]
    result = []
    for record in records:
        description = " ".join(record.pop("description_parts")).strip() or None
        lower_description = (description or "").lower()
        record["description"] = description
        record["technologies"] = [
            tech for tech in known_technologies if tech.lower() in lower_description
        ]
        result.append(record)
    return result


def extract_structured_resume(
    cleaned_text: str,
    skill_extractor,
) -> dict:
    sections = _split_sections(cleaned_text)

    skills = skill_extractor.extract_skills(cleaned_text)

    return {
        "personal_information": _extract_personal_information(
            sections.get("header", "")
        ),
        "professional_summary": (
            re.sub(
                r"\s+",
                " ",
                sections.get("professional_summary", ""),
            ).strip()
            or None
        ),
        "work_experience": _extract_work_experience(
            sections.get("work_experience", "")
        ),
        "education": _extract_education(sections.get("education", "")),
        "skills": skills,
        "certifications": _extract_certifications(sections.get("certifications", "")),
        "languages": _extract_languages(sections.get("languages", "")),
        "projects": _extract_projects(sections.get("projects", "")),
    }
