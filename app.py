"""The web server. It can be opened only from this computer."""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

import answer
import config
import ingest
import ollama

URL = f"http://{config.HOST}:{config.PORT}"
OPEN_BROWSER = "--no-browser" not in sys.argv
update_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_):
    if OPEN_BROWSER:                       # a short wait, so the page is ready
        threading.Timer(1, webbrowser.open, [URL]).start()
    yield


# The built-in docs pages load files from the internet, so they are off.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def only_this_page(request: Request, call_next):
    """Stop other websites in the browser from reading or using this server."""
    hosts = {f"{config.HOST}:{config.PORT}", f"localhost:{config.PORT}"}
    origin = request.headers.get("origin")
    if request.headers.get("host") not in hosts or (origin and origin.removeprefix("http://") not in hosts):
        return JSONResponse({"error": "Not allowed."}, 403)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
        "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


class Question(BaseModel):
    question: str = Field(max_length=1000)


class Feedback(BaseModel):
    id: str = Field(pattern="^[0-9a-f]{32}$")
    verdict: Literal["good", "wrong"]


@app.get("/")
def page():
    return FileResponse(config.ROOT / "static" / "index.html")


@app.get("/api/status")
def status():
    files, notes = ingest.status()
    return {
        "app": "my-rag",
        "problem": ollama.problem(),
        "folder": str(config.FILES_DIR),
        "files": [{"name": n, "pieces": p} for n, p in files],
        "notes": [{"name": n, "note": note} for n, note in notes],
    }


@app.post("/api/update")
def update():
    if not update_lock.acquire(blocking=False):
        return JSONResponse({"error": "An update is already running. Please wait."}, 409)
    try:
        lines = []
        ingest.update(lines.append)
        return {"lines": lines}
    except (ollama.OllamaError, FileNotFoundError) as e:
        return JSONResponse({"error": str(e)}, 503)
    finally:
        update_lock.release()


@app.post("/api/ask")
def ask(body: Question):
    question = body.question.strip()

    def events():
        try:
            if not question:
                raise ollama.OllamaError("Please type a question first.")
            for event in answer.ask(question):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except ollama.OllamaError as e:
            yield json.dumps({"type": "error", "text": str(e)}) + "\n"
        except Exception as e:
            print(f"Error: {e!r}")
            yield json.dumps({"type": "error", "text": "Something went wrong. Please try again."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


@app.post("/api/feedback")
def feedback(body: Feedback):
    answer.write_log({"feedback_for": body.id, "verdict": body.verdict})
    return {"saved": True}


def already_running():
    try:
        with urllib.request.urlopen(URL + "/api/status", timeout=8) as reply:
            return json.load(reply).get("app") == "my-rag"
    except (OSError, ValueError):
        return False


def start_ollama():
    """Open Ollama quietly if it is installed but not running."""
    program = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama app.exe"
    if ollama.problem().startswith("Ollama is not running") and program.exists():
        print("Starting Ollama...")
        subprocess.Popen([str(program), "hidden"])
        for _ in range(20):
            time.sleep(1)
            if not ollama.problem().startswith("Ollama is not running"):
                break


def main():
    if already_running():
        if OPEN_BROWSER:
            webbrowser.open(URL)
        return
    start_ollama()
    print(f"\n  My Files is running at {URL}\n\n  Keep this window open. Close it to stop.\n")
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="error")


if __name__ == "__main__":
    main()
