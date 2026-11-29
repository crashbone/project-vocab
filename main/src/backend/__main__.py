from dotenv import load_dotenv
load_dotenv("hidden/.env")

import uvicorn
from fastapi import FastAPI
from backend.api.get_pages import router as get_pages
from backend.api.get_initialData import router as get_initialData
from backend.api.post_postGoogleLogin import router as post_postGoogleLogin
from backend.api.post_addNewPageRequest import router as post_addNewPageRequest
from backend.api.post_deletePageRequest import router as post_deletePageRequest
from backend.api.put_updatePageRequest import router as put_updatePageRequest
from backend.api.get_admin_deployPreview import router as get_admin_deployPreview
from backend.api.post_admin_deploy import router as post_admin_deploy
from backend.api.post_logout import router as post_logout
from backend.api.ws_practiceSession import router as ws_practiceSession
from backend.api.get_practiceSessions import router as get_practiceSessions
from backend.api.post_encryptionEnable import router as post_encryptionEnable
from backend.api.post_encryptionDisable import router as post_encryptionDisable
from backend.os import get_ssl, get_host
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import sys, os


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://crashbone.com",
        "https://localhost:5173",  # dev frontend
        "https://192.168.178.26:5173",  # LAN access
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Create register APIs file
app.include_router(get_initialData)
app.include_router(get_pages)
app.include_router(post_postGoogleLogin)
app.include_router(post_addNewPageRequest)
app.include_router(post_deletePageRequest)
app.include_router(put_updatePageRequest)
app.include_router(get_admin_deployPreview)
app.include_router(post_admin_deploy)
app.include_router(post_logout)
app.include_router(ws_practiceSession)
app.include_router(get_practiceSessions)
app.include_router(post_encryptionEnable)
app.include_router(post_encryptionDisable)
# app.mount("/", StaticFiles(directory="src2/dist", html=True), name="frontend")

ssl_cert, ssl_key = get_ssl()
def main():
    uvicorn.run(app, host=get_host(), port=5174, ssl_certfile=ssl_cert, ssl_keyfile=ssl_key)


if __name__ == "__main__":
    main()
