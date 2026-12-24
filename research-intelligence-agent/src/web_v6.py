"""Local V6 interface. Run with python src/web_v6.py."""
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
from folio_index import Shelf, Search, LIMIT
from folio_collect import collect
from starlette.responses import Response, FileResponse, JSONResponse, StreamingResponse
from starlette.routing import Route
from starlette.middleware.base import BaseHTTPMiddleware

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).parent / "folio6"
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
    return dict(id=str(row.get("paper_id") or ""),kind=row.get("kind","Original"),
                title=str(row.get("title") or "Untitled paper"),
                authors=", ".join(map(str, authors)) if isinstance(authors, list) else str(authors),
                page=str(row.get("page") or ""), url=str(row.get("pdf_url") or ""),
                text=str(row.get("text") or row.get("abstract") or "")[:9000],
                year=str(row.get("published") or "")[:4])


def load_engine():
    from agent_workflow import ResearchWorkflow

    class WebWorkflow(ResearchWorkflow):
        def retrieve_local(self, state, route):
            if route != "hybrid":
                return super().retrieve_local(state,route)
            start=time.perf_counter()
            query=state["question"]
            if self.turns:
                # Preserve the current question first and use prior questions for context.
                query += " " + " ".join(t["q"][:150] for t in reversed(self.turns))
            docs=self.index.retrieve(query,self.ids)
            return dict(route="hybrid",sources=docs,graph_records=[],
                        retrieval_time=time.perf_counter()-start,
                        trace=state.get("trace",[])+["cache_hit" if self.index.cache_hit else "hybrid_retrieval"])

        def generate(self,state):
            query=state["question"]
            if self.turns:
                query += "\nEarlier conversation for resolving references only. Ignore old citation numbers, "
                query += "treat previous answers as unverified and cite only new passages.\n"
                query += json.dumps(self.turns,ensure_ascii=False)
            if len(self.ids)==2:
                query += "\nCompare the two selected papers. Give a compact Markdown table with citations from each. State missing evidence."
            if self.report:
                query += "\nWrite a research brief with findings, evidence, limitations and open questions. Cite each finding using [n]."
            query += "\nWhen a source page is Abstract, label it as abstract-only evidence. Never infer full-text results from it."
            return super().generate(dict(state,question=query))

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
        self.shelf=None
        self.job={}
        self.stop=threading.Event()
        self.revision=0

    def refresh(self):
        self.papers=[dict(public_source(p),indexed=p['paper_id'] in self.engine.index.groups)
                     for p in self.shelf.all()]
        self.revision+=1

    def expand(self,target,full):
        try:
            collect(self.shelf,self.engine.index.model,target,full,self.stop,self.job)
            self.job["label"]=("Paused" if self.stop.is_set() else
                               "Finished below target" if self.job["total"]<target else "Finished")
        except Exception as exc:
            traceback.print_exc()
            self.job.update(label="Import interrupted",last_error=type(exc).__name__)
        finally:
            try:
                self.engine.index.reload()
                self.refresh()
            except Exception:
                self.status="failed"
                traceback.print_exc()
            self.job["active"]=False
            self.busy=False

    def change(self,action,raw,name):
        try:
            if action=="remove":
                if not self.shelf.remove(name):
                    return "Only additions to the V6 library can be removed."
            elif not self.shelf.upload(self.engine.index.model,raw,name):
                return "Already indexed. A file or title matched your library."
            self.engine.index.reload()
            self.refresh()
            return ""
        finally:
            self.busy=False

    def start(self):
        try:
            self.engine, self.device = load_engine()
            self.shelf=Shelf()
            self.engine.index=Search(self.engine.agent.hybrid_retriever,self.shelf)
            self.refresh()
            self.status = "ready"
        except Exception:
            self.status = "failed"
            traceback.print_exc()

    def run(self, question, mode, emit, stopped, ids, turns, report):
        start = time.perf_counter()
        state = {}
        try:
            self.engine.mode = "hybrid" if ids else mode
            self.engine.ids=ids
            self.engine.turns=turns
            self.engine.report=report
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
        if self.shelf:
            self.shelf.close()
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
    desk.stop.set()
    desk.pool.submit(desk.close)
    await asyncio.to_thread(desk.pool.shutdown)


async def static(request):
    return FileResponse(STATIC / (request.url.path.strip("/") or "index.html"))


async def status(request):
    d = request.app.state.desk
    return JSONResponse(dict(status=d.status, device=d.device, busy=d.busy, job=d.job.copy(),revision=d.revision))


async def papers(request):
    return JSONResponse(request.app.state.desk.papers)


async def ask(request):
    d = request.app.state.desk
    if request.headers.get("content-type","").split(";")[0] != "application/json":
        return JSONResponse({"message":"JSON required"},415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>32768:
            return JSONResponse({"message":"Question too long"},413)
        body.extend(chunk)
    try:
        data = json.loads(body)
        q = data["question"].strip()
        mode = data.get("mode","auto")
        ids=data.get("ids",[])
        turns=data.get("turns",[])
        report=data.get("report",False)
        if not isinstance(ids,list) or len(ids)>2 or len(set(ids))!=len(ids) or not isinstance(report,bool):
            raise ValueError
        if not isinstance(turns,list) or len(turns)>3:
            raise ValueError
        for t in turns:
            if not isinstance(t,dict) or set(t)!={"q","a"} or not all(isinstance(v,str) and len(v)<=800 for v in t.values()):
                raise ValueError
        if not 1 <= len(q) <= 1200 or mode not in MODES:
            raise ValueError
    except (KeyError, AttributeError, TypeError, ValueError):
        return JSONResponse({"message":"Check your question and search mode."},400)
    if d.status != "ready" or d.busy:
        return JSONResponse({"message":"The engine is loading or busy. Try again shortly."},503)
    if any(i not in d.engine.index.groups for i in ids):
        return JSONResponse({"message":"Paper unavailable. Clear the selection or choose an indexed paper."},400)
    d.busy = True
    queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    stopped = threading.Event()

    def emit(event):
        if not stopped.is_set():
            loop.call_soon_threadsafe(queue.put_nowait, event)

    d.pool.submit(d.run, q, mode, emit, stopped, ids, turns, report)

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


async def local_pdf(request):
    from contextlib import closing
    import sqlite3
    import re
    key=request.path_params["key"]
    if not re.fullmatch("[a-f0-9]{64}",key):
        return Response(status_code=404)
    def lookup():
        with closing(sqlite3.connect(ROOT/"data/folio_v6/library.sqlite3")) as db:
            return db.execute("SELECT pdf FROM papers WHERE digest=?",(key,)).fetchone()
    if request.app.state.desk.status!="ready":
        return Response(status_code=503)
    row=await asyncio.to_thread(lookup)
    if not row:
        return Response(status_code=404)
    return Response(row[0],media_type="application/pdf",headers={"Content-Disposition":'inline; filename="paper.pdf"'})

async def manage(request):
    d=request.app.state.desk
    if request.headers.get("x-folio")!="6":
        return Response(status_code=403)
    action=request.path_params["action"]
    if action=="pause":
        d.stop.set()
        return JSONResponse({"message":"Stopping after the current operation."})
    data=bytearray()
    async for block in request.stream():
        if len(data)+len(block)>(LIMIT if action=="upload" else 4096):
            return JSONResponse({"message":"Request exceeds size limit."},413)
        data.extend(block)
    if d.status!="ready" or d.busy:
        return JSONResponse({"message":"Wait for the current task to finish."},409)
    if action=="collect":
        target=request.query_params.get("target")
        if target not in ("50","100","250"):
            return JSONResponse({"message":"Unsupported collection size."},400)
        d.busy=True
        d.stop.clear()
        d.job=dict(active=True,total=len(d.papers),added=0,upgraded=0,errors=0,
                   label="Starting",target=int(target))
        d.pool.submit(d.expand,int(target),request.query_params.get("full")=="1")
        return JSONResponse({"message":"Collection started."})
    if action not in ("upload","remove"):
        return Response(status_code=404)
    name=request.query_params.get("name","paper.pdf")[:300]
    d.busy=True
    try:
        msg=await asyncio.shield(asyncio.get_running_loop().run_in_executor(
            d.pool,d.change,action,bytes(data),name))
    except ValueError as exc:
        return JSONResponse({"message":str(exc)[:200]},400)
    except Exception:
        traceback.print_exc()
        return JSONResponse({"message":"Update failed. Check the terminal."},500)
    return JSONResponse({"message":msg or "Library updated."},409 if msg else 200)

app = Starlette(lifespan=lifespan, routes=[
    Route("/", static), Route("/main.css", static), Route("/main.js", static),
    Route("/api/status", status), Route("/api/papers", papers),
    Route("/api/pdf/{key}",local_pdf),Route("/api/library/{action}",manage,methods=["POST"]),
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
