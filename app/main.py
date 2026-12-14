'''
Author: qifuxiao 867225266@qq.com
Date: 2026-02-14 02:10:45
FilePath: /alexqi/develop/nl2analysis-agent/app/main.py
'''
# app/main.py
from fastapi import FastAPI
from app.core.auth import configured_tokens
from app.core.config import settings
from app.router.nl2analysis import router

configured_tokens(settings.API_TOKENS)
app = FastAPI(title="NL2Analysis Agent")
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
