#api/main.py
#Purpose of this file is the entry point of the entire application
#this is what uvicorn runs when you start the server
#think of it as the front door of our building -
#every request comes through here first

from fastapi import FastAPI
from api.routes import router
from fastapi.middleware.cors import CORSMiddleware

#Create the FastAPI application instance
#Title and version show up in the auto-generated API docs
#Visit http://localhost:8000/docs to see the interactive docs
app = FastAPI(
    title="Highwatch RAG API",
    version="1.0",
    description="A RAG system that answers question from Google Drive documents"
)

#Allow the HTML file to call our API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

#Register all routes from routes.py
#This is how FastAPI knows about /sync-drive and /ask
app.include_router(router)

#Health check endpoint
#Used to verify the server is running 
#Also useful for docker health checks in production
@app.get("/")
def root():
    return {
        "status":"running",
        "endpoint" : {
            "sync": "POST /sync-drive",
            "ask": "POST /ask"
        }
    }