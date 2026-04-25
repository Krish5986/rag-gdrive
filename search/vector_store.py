#search/vector_store.py
#Purpose of this file is to store and search through all document vector,
# FAISS is our search engine - given a query vector,
#it finds the most similar chunk vector in milliseconds

import faiss
import numpy as np 
import os,pickle

#Where we save the FAISS index and chunk ID list on disk 
#So vectors survive server restarts- we don't reembed every time 
INDEX_PATH = "data/faiss.index"
IDS_PATH = "data/chunk_ids.pkl"

#Must match the embedding model output size
#all-MiniLM-L6-v2 always produces 384-dimensional vectors
DIM=384

def load_or_create_index():
    """
    Loads existing FAISS index from disk if it exists.
    Creates a fresh empty index if this is the first run.
    Returns:
        index     → FAISS index object (holds all vectors)
        chunk_ids → Python list mapping FAISS position to chunk_id
                    e.g. chunk_ids[7] = "fileABC_3"
                    FAISS returns position 7 → we look up "fileABC_3"
                    → then query SQLite for that chunk's text
            """
    if os.path.exists(INDEX_PATH):
        #Load previously saved index from disk 
        index = faiss.read_index(INDEX_PATH)

        #Load the matching chunk_id list
        #pickle = Python's way of saving any object to a file 
        with open(IDS_PATH,"rb") as f:
            chunk_ids = pickle.load(f)

        return index,chunk_ids
    
    #First run - create empty index
    # IndexFlatIP = Flat index using Inner Product (dot product)
    # With normalized vectors, inner product = cosine similarity
    # "Flat" means exact search — checks every vector (no approximation)
    # Perfect for small-medium collections (up to ~1M vectors)
    return faiss.IndexFlatIP(DIM),[]

def save_index(index,chunk_ids):
    """
     Saves FAISS index and chunk_ids list to disk.
    Called after every sync so data survives restarts
    """

    os.makedirs("data",exist_ok=True)
    faiss.write_index(index,INDEX_PATH)

    #Save chunk_ids list using pickle 
    with open(IDS_PATH,"wb") as f:
        pickle.dump(chunk_ids,f)

def add_vectors(index,chunk_ids,vectors:np.ndarray,new_ids:list[str]):
    """
    Adds new vectors + their IDs to the index.

    FAISS stores vectors by position (0, 1, 2, 3...)
    We store matching chunk_ids in a parallel list
    So position 0 in FAISS = chunk_ids[0] in our list

    After adding, saves everything to disk immediately
    """

    #FAISS requires float32 - conert from float64 if needed
    index.add(vectors.astype("float32"))

    #Extend our ID list to match the new vectors
    chunk_ids.extend(new_ids)

    #Persist to disk immediately 
    save_index(index,chunk_ids)

    return index,chunk_ids

def search(index,chunk_ids,query_vec:np.ndarray,top_k: int = 5):
    """
     Returns a list of dicts:
    [
        {"chunk_id": "fileABC_3", "score": 0.92},
        {"chunk_id": "fileXYZ_1", "score": 0.87},
        ...
    ]

    Score = cosine similarity (0 to 1)
    Higher score = more relevant to the query
    """
    #Can't search an empty - index - return nothin 
    if index.ntotal == 0:
        return []
    
    #Reshape query to (1,384) - FAISS expects a 2D array
    #astype float32v - FAISS requirement
    scores,indices = index.search(
        query_vec.reshape(1,-1).astype("float32"),
        top_k
    )

    results = []
    for score, idx in zip(scores[0],indices[0]):
        # idx = -1 means FAISS couldn't find enough results
        #(happens when index has fewer than top_k vectors)
        if idx != -1:
            results.append({
                "chunk_id":chunk_ids[idx],  #Map position -> chunk_id
                "score":float(score)  #similarity score 0-1
            })

    return results
