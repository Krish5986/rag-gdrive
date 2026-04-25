# api/routes.py
# PURPOSE of this file is the two API endpoints that power the whole system
# POST /sync-drive → pull docs from Drive, process, store
# POST /ask        → answer questions from stored docs
#This file is the BRAIN that connects all other files

from fastapi import APIRouter
from pydantic import BaseModel
from groq import Groq
from dotenv import load_dotenv
import os
from typing import Optional

# Import every module we built
from connectors.gdrive import get_drive_service, list_files, download_file
from processing.parser import extract_text
from processing.chunker import chunk_text
from embedding.embedder import embed_texts, embed_query
from search.vector_store import load_or_create_index, add_vectors, search
from storage.db import SessionLocal, Chunk, init_db

# Load GROQ_API_KEY from .env file into environment
load_dotenv()

router = APIRouter()

# Initialize Groq client once — reused for every /ask call
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ------ CACHING --------------------
# Simple in-memory dictionary that stores previous answers
# Key   = the exact question string
# Value = the full response dict {answer, sources}
#
# WHY: If someone asks the same question twice, we skip
# the entire FAISS search + LLM call and return instantly
# This saves ~2-3 seconds per repeated question
#
# LIMITATION: Cache resets when server restarts
#Production solution would use Redis for persistent cache
query_cache = {}

# ENDPOINT 1: POST /sync-drive
# What it does:
#   1. Connects to Google Drive
#   2. Lists all PDF/Doc/TXT files
#   3. Skips files already synced (incremental sync)
#   4. Downloads → extracts text → chunks → embeds → stores
#
# Returns:
#   {"synced": [{"file": "policy.pdf", "status": "synced", "chunks": 4}]}

@router.post("/sync-drive")
def sync_drive():
    #ensure DB tables exist before we try to write
    init_db()

    #step 1: Connect to Google Drive
    service = get_drive_service()

    # step 2: Get list of all supported files
    files = list_files(service)

    # load existing FAISS index (or create empty one if first run)
    index, chunk_ids = load_or_create_index()

    #open a database session
    db = SessionLocal()
    synced = []  # Track results for API response

    for file in files:
        file_id   = file["id"]     # Google Drive unique file ID
        file_name = file["name"]   # Human readable name
        mime_type = file["mimeType"]

        # -- INCREMENTAL SYNC CHECK ----------------------
        # Check if we already have chunks for this doc_id in SQLite
        #if yes → skip entirely (don't re-download or re-embed)
        # this is what makes /sync-drive safe to call multiple times
        existing = db.query(Chunk).filter(Chunk.doc_id == file_id).first()
        if existing:
            synced.append({"file": file_name, "status": "skipped (already synced)"})
            continue

        try:
            #step 3: Download file bytes from Drive
            raw_bytes = download_file(service, file_id, mime_type)

            # Step 4: Extract plain text from bytes
            text = extract_text(raw_bytes, mime_type)

            # Skip files with no extractable text (scanned PDFs etc.)
            if not text.strip():
                continue

            # Step 5: Split text into overlapping chunks
            chunks = chunk_text(text)

            # Step 6: Convert all chunks to vectors in one batch
            vectors = embed_texts(chunks)

            # Step 7: Save each chunk to SQLite + FAISS
            new_chunk_ids = []
            for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
                # Build unique chunk ID: "fileID_chunkIndex"
                cid = f"{file_id}_{i}"
                new_chunk_ids.append(cid)

                # Save text + metadata to SQLite
                db.add(Chunk(
                    chunk_id=cid,
                    doc_id=file_id,
                    file_name=file_name,
                    source="gdrive",
                    chunk_text=chunk
                ))

            # Add vectors to FAISS index
            index, chunk_ids = add_vectors(index, chunk_ids, vectors, new_chunk_ids)

            # Commit this file's chunks to SQLite
            db.commit()

            synced.append({
                "file": file_name,
                "status": "synced",
                "chunks": len(chunks)
            })

        except Exception as e:
            # Don't crash the whole sync if one file fails
            # Log the error and continue with next file
            synced.append({"file": file_name, "status": f"error: {str(e)}"})

    db.close()
    return {"synced": synced}


# ENDPOINT 2: POST /ask
# Request body:  {"query": "What is our refund policy?"}
# Response body: {"answer": "...", "sources": ["policy.pdf"]}
#
# What it does:
#   1. Embeds the user query into a vector
#   2. Searches FAISS for top 5 most similar chunks
#   3. Fetches chunk text from SQLite
#   4. Sends chunks as context to Groq LLM
#   5. Returns answer + source file names
# ================================================================

class AskRequest(BaseModel):
    # Pydantic validates incoming JSON automatically
    # If "query" is missing or not a string → FastAPI returns 422 error
    query: str
    file_name: Optional[str] = None

@router.post("/ask")
def ask(req: AskRequest):

    # CACHE CHECK
    #Build a cache key from both query AND file_nmae
    #So "refund policy" + no filter not equal "refund policy" + policy.txt filter
    cache_key = f"{req.query}||{req.file_name}"

    if cache_key in query_cache:
        # We've seen this exact question before — return saved answer
        # Skip FAISS search and LLM call entirely
        cached = query_cache[cache_key]
        return {
            "answer": cached["answer"],
            "sources": cached["sources"],
            "cached": True  # Tells the caller this was a cache hit
        }
    
    # Load FAISS index from disk
    index, chunk_ids = load_or_create_index()
    db = SessionLocal()
    # Step 1: Convert user question to a 384-dim vector
    q_vec = embed_query(req.query)

    #step 2: Find top 5 most similar chunks in FAISS
    results = search(index, chunk_ids, q_vec, top_k=5)

    # If no results index is empty — tell user to sync first
    if not results:
        return {
            "answer": "No documents synced yet. Run POST /sync-drive first.",
            "sources": [],
            "cached":False
        }

    # Step 3:Fetch actual text for each result from SQLite
    context_parts = []
    sources = []

    for r in results:
        chunk = db.query(Chunk).filter(
            Chunk.chunk_id == r["chunk_id"]
        ).first()

        if chunk:
            if req.file_name and chunk.file_name != req.file_name:
                continue

            context_parts.append(chunk.chunk_text)

            # Collect unique source file names
            if chunk.file_name not in sources:
                sources.append(chunk.file_name)

    db.close()

    if not context_parts:
        return {
            "answer": f"No relevant content found in '{req.file_name}'.Try without the file filter.",
            "sources": [],
            "cached": False
        }

    #join all chunks into one context block for the LLM
    # Separator makes it clear where one chunk ends and another begins
    context = "\n\n---\n\n".join(context_parts)

    #Step 4: Build prompt — explicitly grounded in context only
    # "ONLY on the provided context" → reduces hallucination
    prompt = f"""You are a helpful assistant. Answer the question based ONLY on the provided context.
If the answer is not in the context, say "I couldn't find this in the documents."

Context:
{context}

Question: {req.query}

Answer:"""

    # step 5: Send to Groq LLM (llama3-8b — free, fast)
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,  # Low temperature = factual, consistent answers
    )

    answer = response.choices[0].message.content.strip()

    query_cache[cache_key] = {
        "answer": answer,
        "sources": sources
    }

    # Return answer + list of source documents
    return {"answer": answer, "sources": sources,"cached":False}