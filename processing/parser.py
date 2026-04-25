#processing/parser.py
#Purpose of this file is to extract clean plain text from different file types
#Think of this as a universal translator
#PDF,Docx,TXT all go in,clean text comes out
# ---------------------------------------------------

import fitz #PyMuPDF - best PDF parser available in Python
import docx  #python-docx - for word documents
import io 

def extract_text(files_bytes:bytes,mime_type:str) -> str:
    """
    Takes raw files bytes + its mime type.
    Returns clean plain text string.
    
    Supported:
      - application/pdf              → PyMuPDF
      - text/plain                   → direct decode
      - application/vnd.google-apps.document → already exported as text by gdrive.py
      - application/vnd.openxmlformats... → python-docx (Word files)
      """
    
    # --- PDF ------------------------------------------
    if mime_type == "application/pdf":
        #Open PDF from bytes (not from file path)
        doc = fitz.open(stream=files_bytes,filename="pdf")

        #Extract text from every page and join with newlines
        #get_text() handles multi-column layouts better than most parsers
        return "\n".join(page.get_text() for page in doc)
    
    # -- plain text or exported Google Doc -----------------------
    elif mime_type in ("text/plain", "application/vnd.google-apps.document"):
        #Google Docs were already exported as plain text in gdrive.py
        #So we just decode the bytes to string here
        return files_bytes.decode("utf-8",errors="ignore")
        #erros = "ignore" -> skip any weird character instead of crashing

    # ---- Word Document (.docx) ---------------------------
    elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        #Python-docs needs a file-like object not raw bytes
        #io.BytesIO wraps bytes so it looks like a file to docx
        doc = docx.Document(io.BytesIO(files_bytes))

        #Each paragraph is a separate text block in a Word doc
        #Join them all with new lines
        return "\n".join(p.text for p in doc.paragraphs)
    
    # ----- Unsupported type ---------------------------
    #Return empty string - routes.py will skip empty text
    return ""