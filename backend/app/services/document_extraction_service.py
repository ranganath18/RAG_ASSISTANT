
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pymupdf
from docx import Document


MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB
MAX_PDF_PAGES = 100

DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)

SUPPORTED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": DOCX_CONTENT_TYPE,
    ".txt": "text/plain",
}


def validate_document_file(
    file_bytes: bytes,
    filename: str,
    content_type: str,
) -> None:
    """Validate file size, extension, MIME type and actual file content."""

    if not file_bytes:
        raise ValueError("Document file is empty.")

    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("Document exceeds the 100 MB file-size limit.")

    extension = Path(filename).suffix.lower()

    expected_content_type = SUPPORTED_TYPES.get(extension)

    if expected_content_type is None:
        raise ValueError("Unsupported document file extension.")

    if content_type != expected_content_type:
        raise ValueError(
            "Filename extension and MIME content type do not match."
        )

    if extension == ".pdf":
        if not file_bytes.startswith(b"%PDF-"):
            raise ValueError("File content is not a valid PDF.")

    elif extension == ".docx":
        try:
            with ZipFile(BytesIO(file_bytes)) as archive:
                required_files = {
                    "[Content_Types].xml",
                    "word/document.xml",
                }

                if not required_files.issubset(set(archive.namelist())):
                    raise ValueError("Invalid DOCX file content.")

        except (BadZipFile, OSError) as exc:
            raise ValueError("Invalid DOCX file content.") from exc

    elif extension == ".txt":
        try:
            file_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("TXT file must use UTF-8 encoding.") from exc


def extract_pdf_text(file_bytes: bytes) -> list[dict]:
    if not file_bytes:
        raise ValueError("PDF file is empty.")

    pages = []

    try:
        with pymupdf.open(
            stream=BytesIO(file_bytes),
            filetype="pdf",
        ) as pdf:

            if pdf.page_count == 0:
                raise ValueError("PDF contains no pages.")

            if pdf.page_count > MAX_PDF_PAGES:
                raise ValueError("PDF exceeds the 100-page limit.")

            for page_number, page in enumerate(pdf, start=1):
                text = page.get_text().strip()

                if text:
                    pages.append({
                        "page_number": page_number,
                        "text": text,
                    })

    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as exc:
        raise ValueError("Invalid or unreadable PDF file.") from exc

    if not pages:
        raise ValueError("No extractable text found in the PDF.")

    return pages


def extract_docx_text(file_bytes: bytes) -> list[dict]:
    if not file_bytes:
        raise ValueError("DOCX file is empty.")

    try:
        document = Document(BytesIO(file_bytes))
        text_parts = []

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()

            if text:
                text_parts.append(text)

        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                )

                if row_text:
                    text_parts.append(row_text)

    except Exception as exc:
        raise ValueError("Invalid or unreadable DOCX file.") from exc

    if not text_parts:
        raise ValueError("No extractable text found in the DOCX file.")

    return [{
        "page_number": None,
        "text": "\n".join(text_parts),
    }]


def extract_txt_text(file_bytes: bytes) -> list[dict]:
    if not file_bytes:
        raise ValueError("TXT file is empty.")

    try:
        text = file_bytes.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise ValueError("TXT file must use UTF-8 encoding.") from exc

    if not text:
        raise ValueError("No extractable text found in the TXT file.")

    return [{
        "page_number": None,
        "text": text,
    }]


def extract_document_text(
    file_bytes: bytes,
    content_type: str,
    filename: str,
) -> list[dict]:

    validate_document_file(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )

    extractors = {
        "application/pdf": extract_pdf_text,
        DOCX_CONTENT_TYPE: extract_docx_text,
        "text/plain": extract_txt_text,
    }

    return extractors[content_type](file_bytes)
