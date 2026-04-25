#storage/db.py
#Purpose: Store metadata about every text chunk we extract
#         from Google Drive documents into a local SQLite DB

from sqlalchemy import create_engine,Column,String,Integer,Text
from sqlalchemy.orm import declarative_base,sessionmaker

#SQLite = a simple file saved on my computer 
#No server needed no setup - just a .db file in /data folder
engine = create_engine("sqlite:///data/metadata.db")

#Base is the parent class all database "tables inherit from"
Base = declarative_base()

#Sessionlocal = how we open and close DB connection safely
SessionLocal = sessionmaker(bind=engine)

class Chunk(Base):
    """
    One row in this table = one chunk of text from one document.
    If policy.pdf has 800 words and we chunk at 512 words,
    it becomes 2 rows in this table.
    """

    __tablename__ = "chunks"

    id = Column(Integer,primary_key=True,index=True) 
    # ↑ Auto number - 1,2,3 ... SQlite manages this for us

    chunk_id = Column(String,unique=True,index=True) 
    #↑ Our custom - ID - format: "file_0","fileID_1"
    #Unique = no duplicates even if we sync the same file twice

    doc_id = Column(String)   
    # ↑ Google drive's own file 1D- used for incremental sync
    #Skip files we already processed                  

    file_name = Column(String)     
    # ↑ Human readable name - "refund_policy.pdf"
    #This is what we return in "sources" in the /ask response                 

    source = Column(String,default='gdrive')  
    # ↑ Always "gdrive" for now - but if we add Notion, Slack
    #Later this column tells us where the doc came from       
    
    chunk_text = Column(Text)                        
    # ↑ The actual text content of this chunk 
    #This is what gets sent to the LLM as context

def init_db():
    """Run once at startup — creates the /data folder and
    the 'chunks' table if they don't already exist.
    Safe to call multiple times — won't delete existing data
    """
    import os
    os.makedirs("data",exist_ok=True) #Create /data folder if missing
    Base.metadata.create_all(engine) #Create all tabels defined above



