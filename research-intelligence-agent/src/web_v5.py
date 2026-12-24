"""Local V5 interface. Run with python src/web_v5.py."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import socket
import threading
import time
import traceback
import webbrowser

import uvicorn
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.routing import Route
from starlette.middleware.base import BaseHTTPMiddleware

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).parent / "folio"
MODES = {"auto", "hybrid", "graph", "graphrag", "external"}
PORT = int(os.getenv("FOLIO_PORT", "8765"))
HOST = f"127.0.0.1:{PORT}"


def library():
    path = ROOT / "data/metadata/papers.json"
    if not path.exists():
        return []
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(rows, dict):
        rows = list(rows.values())
    return [public_source(row) for row in rows if isinstance(row, dict)]


def public_source(row):
    authors = row.get("authors") or []
    return dict(title=str(row.get("title") or "Untitled paper"),
                authors=", ".join(map(str, authors)) if isinstance(authors, list) else str(authors),
                page=str(row.get("page") or ""), url=str(row.get("pdf_url") or ""),
                text=str(row.get("text") or row.get("abstract") or "")[:9000],
                year=str(row.get("published") or "")[:4])


def load_engine():
    from agent_workflow import ResearchWorkflow

    class WebWorkflow(ResearchWorkflow):
        # Only one worker accesses this object, including mode changes.
        def route_query(self, state):
            if self.mode == "auto":
                return super().route_query(state)
            return dict(route=self.mode, requested_route=self.mode, router="manual",
                        routing_time=0., trace=["route_query"])

    engine = WebWorkflow()
    return engine, "CUDA" if engine.agent.hybrid_retriever.reranker.cuda else "CPU"


class Desk:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="folio")
        self.status = "loading"
        self.device = ""
        self.busy = False
        self.engine = None
        self.papers = []

    def start(self):
        try:
            self.engine, self.device = load_engine()
            self.status = "ready"
        except Exception:
            self.status = "failed"
            traceback.print_exc()

    def run(self, question, mode, emit, stopped):
        start = time.perf_counter()
        state = {}
        try:
            self.engine.mode = mode
            for update in self.engine.workflow.stream({"question": question}, stream_mode="updates"):
                if stopped.is_set():
                    return
                # Accept either raw node updates or a versioned LangGraph envelope.
                if update.get("type") == "updates":
                    update = update["data"]
                for node, delta in update.items():
                    if not isinstance(delta, dict):
                        continue
                    state.update(delta)
                    if node == "route_query":
                        emit(dict(stage="search", requested=state.get("route")))
                    if "sources" in delta:
                        emit(dict(stage="evidence", route=state.get("route"),
                                  sources=[public_source(x) for x in delta["sources"]],
                                  retrieval_ms=round(state.get("retrieval_time", 0)*1000, 1)))
            if not state.get("answer") and not state.get("retrieval_error"):
                raise ValueError("No final answer from workflow")
            if state.get("retrieval_error"):
                emit(dict(stage="error", message="Search failed. Try Library search or check the terminal for connection details."))
                return
            emit(dict(stage="done", answer=state.get("answer", ""),
                      validation=state.get("citation_validation", {}),
                      trace=state.get("trace", []),
                      generation_ms=round(state.get("generation_time", 0)*1000),
                      total_ms=round((time.perf_counter()-start)*1000)))
        except Exception:
            traceback.print_exc()
            msg = ("Answer generation failed. You can still read the retrieved passages. Check your provider key and quota."
                   if state.get("sources") else "The workflow failed. Check your VS Code terminal and retry.")
            emit(dict(stage="error", message=msg))
        finally:
            self.busy = False
            emit(None)

    def close(self):
        if self.engine:
            self.engine.close()


@asynccontextmanager
async def lifespan(app):
    app.state.desk = desk = Desk()
    try:
        desk.papers = library()
    except Exception:
        traceback.print_exc()
    desk.pool.submit(desk.start)
    yield
    desk.pool.submit(desk.close)
    await asyncio.to_thread(desk.pool.shutdown)


async def static(request):
    return FileResponse(STATIC / (request.url.path.strip("/") or "index.html"))


async def status(request):
    d = request.app.state.desk
    return JSONResponse(dict(status=d.status, device=d.device, busy=d.busy))


async def papers(request):
    return JSONResponse(request.app.state.desk.papers)


async def ask(request):
    d = request.app.state.desk
    if request.headers.get("content-type","").split(";")[0] != "application/json":
        return JSONResponse({"message":"JSON required"},415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>16384:
            return JSONResponse({"message":"Question too long"},413)
        body.extend(chunk)
    try:
        data = json.loads(body)
        q = data["question"].strip()
        mode = data.get("mode","auto")
        if not 1 <= len(q) <= 1200 or mode not in MODES:
            raise ValueError
    except (KeyError, AttributeError, TypeError, ValueError):
        return JSONResponse({"message":"Check your question and search mode."},400)
    if d.status != "ready" or d.busy:
        return JSONResponse({"message":"The engine is loading or busy. Try again shortly."},503)
    d.busy = True
    queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    stopped = threading.Event()

    def emit(event):
        if not stopped.is_set():
            loop.call_soon_threadsafe(queue.put_nowait, event)

    d.pool.submit(d.run, q, mode, emit, stopped)

    async def events():
        try:
            while True:
                event = await queue.get()
                if event is None:
                    return
                yield json.dumps(event, default=str)+"\n"
        finally:
            stopped.set()

    return StreamingResponse(events(), media_type="application/x-ndjson")


app = Starlette(lifespan=lifespan, routes=[
    Route("/", static), Route("/main.css", static), Route("/main.js", static),
    Route("/api/status", status), Route("/api/papers", papers),
    Route("/api/ask", ask, methods=["POST"])
])


async def local_only(request, call_next):
    if request.headers.get("host") != HOST or request.headers.get("origin", "http://"+HOST) != "http://"+HOST:
        return JSONResponse({"message":"Local requests only"},403)
    response = await call_next(request)
    response.headers.update({
        "Cache-Control":"no-store",
        "Content-Security-Policy":"default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        "Referrer-Policy":"no-referrer",
        "X-Content-Type-Options":"nosniff"
    })
    return response


app.add_middleware(BaseHTTPMiddleware, dispatch=local_only)


if __name__ == "__main__":
    os.chdir(ROOT)
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", PORT))
        except OSError:
            raise SystemExit(f"Port {PORT} is busy. Close the previous server or change FOLIO_PORT.")
        print(f"Open http://{HOST}   |   Ctrl+C to stop", flush=True)
        if os.getenv("FOLIO_NO_BROWSER") != "1":
            threading.Timer(1, webbrowser.open, args=["http://"+HOST]).start()
        uvicorn.Server(uvicorn.Config(app, access_log=False, workers=1)).run(sockets=[sock])
