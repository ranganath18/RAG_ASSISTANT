
from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_document(
    pages: list[dict],
    document_id: str,
    filename: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[dict]:

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be non-negative and smaller than chunk size."
        )

    if not document_id or not filename:
        raise ValueError("Document ID and filename are required.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        add_start_index=True,
    )

    chunks = []

    for page in pages:
        text = page.get("text", "").strip()

        if not text:
            continue

        page_number = page.get("page_number")

        page_chunks = splitter.create_documents(
            texts=[text],
            metadatas=[
                {
                    "document_id": document_id,
                    "filename": filename,
                    "page_number": page_number,
                }
            ],
        )

        for page_chunk in page_chunks:
            chunk_index = len(chunks)

            chunks.append(
                {
                    "chunk_id": f"{document_id}_{chunk_index + 1}",
                    "document_id": document_id,
                    "filename": filename,
                    "chunk_index": chunk_index,
                    "page_number": page_number,
                    "start_index": page_chunk.metadata["start_index"],
                    "text": page_chunk.page_content,
                }
            )

    return chunks
