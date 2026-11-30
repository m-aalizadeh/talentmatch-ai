import re
import unicodedata


def normalize_text(text: str) -> str:
    """
    Normalize extracted resume text.
    """

    if not isinstance(text, str):
        raise TypeError("Input must be a string")

    # Normalize Unicode characters
    text = unicodedata.normalize("NFKC", text)

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove unwanted control characters, preserving newlines and tabs
    text = "".join(
        char for char in text if char in "\n\t" or unicodedata.category(char) != "Cc"
    )

    # Normalize horizontal whitespace
    text = re.sub(r"[^\S\n]+", " ", text)

    # Remove spaces around newlines
    text = re.sub(r" *\n *", "\n", text)

    # Reduce excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
