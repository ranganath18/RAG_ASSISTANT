
def chunk_document(
    pages: list[dict],
    document_id: str,
    filename: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[dict]:
    """
    Split extracted document text into overlapping chunks.

    Each chunk preserves its source document and page number.
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be non-negative and smaller than chunk size."
        )

    if not document_id or not filename:
        raise ValueError("Document ID and filename are required.")

    chunks = []
    chunk_id = 0

    step = chunk_size - chunk_overlap

    for page in pages:
        text = page["text"].strip()

        if not text:
            continue

        page_number = page.get("page_number")

        for start in range(0, len(text), step):
            chunk_text = text[start:start + chunk_size].strip()

            if not chunk_text:
                continue

            chunk_id += 1

            chunks.append({
                "chunk_id": f"{document_id}_{chunk_id}",
                "document_id": document_id,
                "filename": filename,
                "page_number": page_number,
                "text": chunk_text,
            })

    return chunks
