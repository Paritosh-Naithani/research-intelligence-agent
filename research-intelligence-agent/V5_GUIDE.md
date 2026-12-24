# Folio · Research Intelligence Agent V5

Folio is a local web client for the V4 research workflow. It uses the same Python environment, index, routing, model settings and API credentials. The installer adds these files without editing V4.

| File | Purpose |
| --- | --- |
| src/web_v5.py | Local Starlette server, model lifecycle and streaming API |
| src/folio/index.html | Browser layout and accessible controls |
| src/folio/main.css | Responsive styles, themes and print layout |
| src/folio/main.js | Search, incremental results, inline citations, library and history |
| tests/test_folio_v5.py | Offline API test with a simulated workflow |
| V5_GUIDE.md | Setup, verification and design notes |

## Run

Close the previous agent or benchmark first. Local Qdrant needs exclusive access to the index. Use PowerShell in the folder containing src, data and .venv.

~~~powershell
.\.venv\Scripts\python.exe src/web_v5.py
~~~

The app opens at http://127.0.0.1:8765. Leave the terminal running. Stop with Ctrl+C. The interface can open before model loading finishes. Wait for CUDA ready or CPU ready. The configured provider, graph service and external search can still be unavailable even when the local models are ready. The project uses existing Starlette, Uvicorn and HTTPX dependencies. No frontend build, external fonts or additional service is required.

## First checks

1. Select Library search and ask how transformers can be compressed. The five numbered passages can include multiple excerpts from the same paper. Click a citation to expand its text and follow the PDF link. Page links depend on the PDF viewer. Timing includes a separate retrieval measurement.
2. Select GraphRAG and ask which compression methods the papers discuss. If V4 switches to hybrid retrieval, check the route indicators. A fallback answer cannot confirm the graph is online.
3. Select arXiv and ask for recent papers on retrieval augmented generation. Results are abstracts. This needs the V4 MCP server and external connectivity.
4. Open Paper library, filter by author, save a paper and reopen it under Saved papers. This list reads the collector metadata. Some metadata entries may lack a downloaded or indexed PDF.
5. Open a previous answer under Recent or export an answer with Markdown. Each submission is a standalone query. Previous messages are not injected into new questions.

## Architecture and limits

One loopback server serves a small static frontend and three API endpoints. GET /api/status reports engine readiness, GET /api/papers reads public metadata, and POST /api/ask accepts a JSON question and mode. It returns newline-delimited JSON with route, evidence and final answer events. These are workflow stages. Text arrives when the generation node finishes. The web adapter subclasses the existing workflow to support manual selection. Auto delegates to the existing query router.

A single dedicated worker holds one V4 workflow across requests. This avoids reloading models and opening duplicate Qdrant clients. A second active request returns HTTP 503. Stop disconnects the browser. An in-progress provider call may still run until it returns. The server accepts the next question once the worker is free. Retrieval timing excludes model startup, LLM generation and browser rendering. Total time is server-side workflow time. Measure this version on your laptop before making any speed claims.

History stores up to 20 completed responses, including passages, in this browser's local storage by default. Bookmarks are separate. Use Preferences to disable future history or clear saved data. Browser data is local to the current origin and may be lost if cleared or in private browsing. Switching ports changes the origin. Questions and passages still go to your configured LLM. External queries go through MCP. Check citations yourself. Validation checks reference numbers and formatting only.

This single-user build binds to 127.0.0.1. It has no user accounts or production authentication. Keep it local and keep .env private. Preserve your existing free-tier limits.

## Troubleshooting and verification

- Server unavailable or a blank tab during startup — visit the exact printed URL after startup finishes. Use 127.0.0.1, not a different hostname.
- Port busy — stop the other process or set `$env:FOLIO_PORT = "8766"` before launch.
- Model startup failed — read the terminal traceback. Close other V4 sessions, verify the active environment and ensure data/qdrant and data/processed are available. Restart after fixing the cause.
- Generation failed — check the provider key and quota. Retrieved passages remain visible when available.
- To run the offline API test use `python tests/test_folio_v5.py`. It does not make any paid calls. Then test all live routes above.
- To use the previous CLI, stop the web server and run `python src/agent_workflow.py`.

## Save in Git after testing

~~~powershell
git status --short
git add -- src/web_v5.py src/folio/index.html src/folio/main.css src/folio/main.js tests/test_folio_v5.py V5_GUIDE.md
git --no-pager diff --cached --stat
~~~

Review the six files before committing. The installer does not commit, tag, or push anything.
