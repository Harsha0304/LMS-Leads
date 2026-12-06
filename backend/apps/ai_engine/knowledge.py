import io
import os
import re
import zipfile
import defusedxml.ElementTree as ET
from .models import AIAgentKnowledge


def extract_text_from_file(uploaded_file) -> str:
    """Extract readable text from TXT, MD, CSV, DOCX, or basic PDF files."""
    if not uploaded_file:
        return ""
    name = (getattr(uploaded_file, "name", "") or "").lower()
    ext = os.path.splitext(name)[1]
    raw_bytes = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    if ext in (".txt", ".md", ".csv", ".json", ""):
        return raw_bytes.decode("utf-8", errors="replace").strip()

    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                if "word/document.xml" in zf.namelist():
                    xml_content = zf.read("word/document.xml")
                    tree = ET.fromstring(xml_content)
                    texts = [elem.text for elem in tree.iter() if elem.text]
                    return "\n".join(texts).strip()
        except Exception:
            pass
        return raw_bytes.decode("utf-8", errors="ignore").strip()

    if ext == ".pdf":
        # Lightweight stdlib PDF text stream extraction fallback
        decoded = raw_bytes.decode("latin-1", errors="ignore")
        matches = re.findall(r"\(([^()]{2,200})\)", decoded)
        if matches:
            return " ".join(matches).strip()
        return decoded[:20000].strip()

    return raw_bytes.decode("utf-8", errors="replace").strip()


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[dict]:
    """Split document text into overlapping semantic chunks for retrieval."""
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return []

    chunks = []
    start = 0
    idx = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        snippet = clean[start:end].strip()
        if snippet:
            chunks.append({"index": idx, "text": snippet})
            idx += 1
        if end >= len(clean):
            break
        start = max(end - overlap, start + 1)
    return chunks


def index_knowledge_document(doc: AIAgentKnowledge) -> AIAgentKnowledge:
    """Build chunks from doc.raw_text (or uploaded file) and mark indexed."""
    if not doc.raw_text and doc.file:
        with doc.file.open("rb") as f:
            doc.raw_text = extract_text_from_file(f)
    doc.chunks = chunk_text(doc.raw_text)
    doc.is_indexed = bool(doc.chunks)
    doc.save(update_fields=["raw_text", "chunks", "is_indexed", "updated_at"])
    return doc


def retrieve_relevant_knowledge(*, organization, project, query: str, agent=None, top_k: int = 4) -> list[dict]:
    """
    Strictly project- and organization-isolated RAG retrieval.
    Never retrieves documents belonging to another organization or project.
    """
    if not query or not organization or not project:
        return []

    qs = AIAgentKnowledge.objects.filter(
        organization_id=organization.id,
        project_id=project.id,
        is_active=True,
        is_indexed=True,
    )
    if agent is not None:
        qs = qs.filter(agent__isnull=True) | qs.filter(agent=agent, organization_id=organization.id, project_id=project.id, is_active=True, is_indexed=True)

    query_tokens = {tok for tok in re.findall(r"[a-zA-Z0-9]{2,}", query.lower())}
    if not query_tokens:
        return []

    scored = []
    for doc in qs.distinct():
        for chunk in doc.chunks or []:
            text = chunk.get("text", "")
            chunk_tokens = set(re.findall(r"[a-zA-Z0-9]{2,}", text.lower()))
            overlap = len(query_tokens.intersection(chunk_tokens))
            if overlap > 0:
                score = overlap / max(1, len(query_tokens))
                scored.append(
                    {
                        "document_id": str(doc.id),
                        "title": doc.title,
                        "doc_type": doc.doc_type,
                        "version": doc.version_number,
                        "chunk_index": chunk.get("index", 0),
                        "score": round(score, 4),
                        "text": text,
                    }
                )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:top_k]
