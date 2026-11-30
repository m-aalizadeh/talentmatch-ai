from pathlib import Path

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


class ResumeExtractionError(Exception):
    pass


def extract_text(file_path: str) -> str:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise ResumeExtractionError("Resume file not found")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ResumeExtractionError(f"Unsupported file format: {extension}")

    try:
        if extension == ".pdf":
            text = _extract_pdf(path)
        else:
            text = _extract_docx(path)

        text = text.strip()

        if not text:
            raise ResumeExtractionError("No text could be extracted from the resume")

        return text

    except ResumeExtractionError:
        raise
    except Exception as error:
        raise ResumeExtractionError(
            f"Failed to extract resume text: {error}"
        ) from error


def _extract_pdf(path: Path) -> str:
    reader = PdfReader(str(path))

    pages = []

    for page in reader.pages:
        page_text = page.extract_text() or ""
        pages.append(page_text)

    return "\n".join(pages)


def _extract_docx(path: Path) -> str:
    document = Document(str(path))

    paragraphs = [
        paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()
    ]

    table_rows = []

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]

            if cells:
                table_rows.append(" | ".join(cells))

    return "\n".join(paragraphs + table_rows)
