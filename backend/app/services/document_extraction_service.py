
from io import BytesIO

import pymupdf
from docx import Document



def extract_pdf_text(file_bytes: bytes) -> list[dict]:
    """
    Extract text from a PDF, preserving page numbers.

    Returns:
        A list containing extracted text and page numbers.
    """
    if not file_bytes:
        raise ValueError("PDF file is empty.")

    pages = []

    try:
        with pymupdf.open(stream=BytesIO(file_bytes), filetype="pdf") as pdf:
            if pdf.page_count == 0:
                raise ValueError("PDF contains no pages.")

            for page_number, page in enumerate(pdf, start=1):
                text = page.get_text().strip()

                if text:
                    pages.append({
                        "page_number": page_number,
                        "text": text,
                    })

    except pymupdf.FileDataError as exc:
        raise ValueError("Invalid or unreadable PDF file.") from exc

    if not pages:
        raise ValueError("No extractable text found in the PDF.")

    return pages
def extract_docx_text(file_bytes: bytes) -> list[dict]:
    """
    Extract text from a DOCX document.

    DOCX page numbers are not reliably available through python-docx.
    """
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
        raise ValueError(
            "Invalid or unreadable DOCX file."
        ) from exc

    if not text_parts:
        raise ValueError("No extractable text found in the DOCX file.")

    return [
        {
            "page_number": None,
            "text": "\n".join(text_parts),
        }
    ]

def extract_txt_text(file_bytes: bytes) -> list[dict]:
    """
    Extract text from a plain text file.
    """
    if not file_bytes:
        raise ValueError("TXT file is empty.")

    try:
        text = file_bytes.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise ValueError("TXT file must use UTF-8 encoding.") from exc

    if not text:
        raise ValueError("No extractable text found in the TXT file.")

    return [
        {
            "page_number": None,
            "text": text,
        }
    ]


def extract_document_text(
    file_bytes: bytes,
    content_type: str,
) -> list[dict]:
    """
    Select the appropriate document extraction function.
    """

    extractors = {
        "application/pdf": extract_pdf_text,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": (
            extract_docx_text
        ),
        "text/plain": extract_txt_text,
    }

    extractor = extractors.get(content_type)

    if extractor is None:
        raise ValueError(
            f"Unsupported document content type: {content_type}"
        )

    return extractor(file_bytes)
