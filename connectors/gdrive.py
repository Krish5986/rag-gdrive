#connectors/grdrive.py
#Purpose of this file: Connect to Google Drive and download file
                    #  Think of this as the "hand" that reaches into 
                    #  my google drive(if you replace so it will work on the case of your drive) and pulls documnets out
#-----------------------------------------------------------------------------------------------------------------------

import os,io
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build 
from googleapiclient.http import MediaIoBaseDownload

#We only need READ access to Drive - not write/delete
#This is the minimum permission we ask the user to grant
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

#token.json is auto-created after first login 
#Next time the app runs, it reads this file instead of 
#asking you to login again via browser
TOKEN_FILE = "token.json"

#credentials.json is the file you downloaded from google cloud
#It proves to google that this app is allowed to request access
CREDS_FILE = "credentials.json"

def get_drive_service():
    """
    Handles Google OAuth2 Login and returns a Drive API client.
    
    First run -> Opens browser for you to approve access -> saves token.json
    later runs -> reads token.json directly (no browser needed)
    Expired -> auto refreshes the token silently
    """
    creds = None

    #Check if we already logged in before
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE,SCOPES)

    #If no valid credentials exist, get new ones
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            #Token expired but refresh token exists - sliently refresh
            creds.refresh(Request())
        else:
            #First time - open browser for Google login
            flow = InstalledAppFlow.from_client_secrets_file(CREDS_FILE,SCOPES)
            creds = flow.run_local_server(port=0)
            
        #Save token so next run doesn't need browser login 
        with open(TOKEN_FILE,"w") as f:
            f.write(creds.to_json())

    #Return a ready-to-use Drive API client
    return build("drive",'v3',credentials=creds)

def list_files(service):
    """
    Lists all PDFs, Google Docs, and TXT files in the Drive.
    Returns a list of dict like:
    [{ "id": "abc123","name":"policy.pdf","mimeType":"applicatoin/pdf}]
    
    md5Checksum is included for future hand-based sync checking.
    """
    query = (
        "mimeType='application/pdf' or "
        "mimeType='application/vnd.google-apps.document' or "
        "mimeType='text/plain'"
    )
    results = service.files().list(
        q=query,
        fields="files(id,name,mimeType,md5Checksum)"
    ).execute()

    return results.get("files",[])

def download_file(service,file_id:str,mime_type:str) -> bytes:
    """
    Downloads a file from drive and returns raw bytes.
    
    Google Docs (native format) cannot be downloaded directly -
    we must "export" them as plain text first.
    PDFs and Txt files can be downloaded as-is.
    """
    if mime_type == "application/vnd.google-apps.document":
        #Google DOC -> export as plain text
        request = service.files().export_media(
            fileId=file_id,
            mimeType="text/plain"
        )
    else:
        #PDF or TXT -> download directly
        request = service.files().get_media(fileId=file_id)

    #stream the download into memory (no temp files needed)
    buffer = io.BytesIO()
    downloader = MediaIoBaseDownload(buffer,request)
    done=False
    while not done:
        _, done = downloader.next_chunk()

    return buffer.getvalue() #Return raw bytes
