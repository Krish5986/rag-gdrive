# embedding/embedder.py
#Purpose: convert text chunks into number (vectors)
#that capture the MEANING of text -
#not just the words, but the actual semantic idea

from sentence_transformers import SentenceTransformer
import numpy as np 

#Load teh embedding model once at module level 
#"all-MiniLM-L6-v2" is a 384-dimensional model 
#meaning every chunk becomes a list of 384 numbers

# Why this model?
#   - Free, no API key needed, runs on CPU
#   - 384 dimensions = small + fast (vs 1536 for OpenAI)
#   - Trained on 1B+ sentence pairs — excellent semantic understanding
#   - Top performer on semantic similarity benchmarks for its size
#
# Why load at module level and not inside the function?
#   - Loading a model takes 2-3 seconds
#   - If we loaded inside embed_texts(), every API call would be slow
#   - Module-level load = loaded once when server starts, reused forever
model = SentenceTransformer("all-MiniLM-L6-v2")

def embed_texts(texts:list[str]) -> np.ndarray:
    """ Converts a list of text chunks into a 2D array of vectors.

    Input:  ["Our refund policy is...", "Employees must..."]
    Output: numpy array of shape (2, 384)
            — 2 chunks, each represented by 384 numbers

    batch_size=32        → process 32 chunks at a time (memory efficient)
    normalize_embeddings → scale all vectors to length 1
                           REQUIRED for cosine similarity in FAISS
                           (cosine = dot product of normalized vectors)
    """
    return model.encode(
        texts,
        batch_size=32, #Don't load all chunks into RAM at once
        show_progress_bar= True, #Show progress for large documents
        normalize_embeddings=True #Normalize for cosine similiarity
    )

def embed_query(query:str) -> np.ndarray:
    """
    Converts a single user query into a vector.

    Same model, same normalization as embed_texts() —
    this is CRITICAL. If the query and chunks are embedded
    with different settings, similarity scores are meaningless.

    Input:  "What is our refund policy?"
    Output: numpy array of shape (384,) — one vector
    """
    return model.encode(
        [query], #Model expects a list not a string
        normalize_embeddings=True #Must match embed_Texts() noramlization
    )[0]  #[0] -> unwrap from list to single vector