"""Siteyi yerelde önizler: statik sayfalar (web/public) + model API'si (/api), oturum kapalı.

    cd web && npm install && npm run build
    TRIAGE_MODEL=/yol/model_triage_v1_3 python3 dev_server.py   # http://localhost:8080
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("REQUIRE_AUTH", "0")

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app.server import app as api  # noqa: E402

dev = FastAPI()
for r in api.routes:
    if getattr(r, "path", "").startswith("/api"):
        dev.router.routes.append(r)
dev.mount("/", StaticFiles(directory=HERE / "public", html=True), name="site")

if __name__ == "__main__":
    uvicorn.run(dev, host="127.0.0.1", port=int(os.environ.get("PORT", "8080")))
