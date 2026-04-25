# processing/chunker.py
#Purpose of this file is to split a text into smaller overlapping pieces
#So teh embedding model can understand each piece
#and nothing important gets cut off at the edges

def chunk_text(text: str,chunk_size:int=512,overlap:int=50) -> list[str]:
    """
    Splits text into overlapping word-based chunks.
    
    Why 512 words?
    - small enough for the embedding model to grasp full meaning
    - large enough to contain a complete idea/policy/clause
    - 512 words = 700 tokens - fits well within model limits
    
    Why 50 word overlap?
        - Imagine a sentence split across two chunks
        - Without overlap: both chunks are missing half the sentence
        - With overlap: both chunks carry the full sentence → no lost meaning

    Why word-based and not character/token-based?
        - Words are human-readable for debugging
        - Close enough to token count without needing a tokenizer
        - Simpler, faster, no extra dependencies
        """
    
    #Split the full text into individual words
    words = text.split()

    chunks = [] 
    start = 0 #Index of the first word in the current chunk 

    while start < len(words):
        end = start + chunk_size #Index of the last word in this chunk 

        #Slice out this chunk's words and join back into a string
        chunk = " ".join(words[start:end])

        #Only add non-empty chunks (skip blank sections)
        if chunk.strip():
            chunks.append(chunk)

        #Move start forward by (chunk_size = overlap)
        #This is what creates the overlap with the next chunk 
        #e.g. chunk 1: words 0-511, chunk 2: words 462-973
        #Words 462 - 511 appear in BOTH chunks - that's the overlap
        start += chunk_size - overlap

    return chunks #List of text strings, ready for embedding