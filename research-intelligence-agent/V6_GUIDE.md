# Folio V6 · Local research workspace

## Start

Stop V5 or other Qdrant processes before launching V6. In the activated V5 project, run the downloaded ZIP once. It adds nine files, checks existing dependencies and runs offline tests. On later launches use:

~~~powershell
python src/web_v6.py
~~~

Open http://127.0.0.1:8765 and wait for CUDA ready or CPU ready. If a previous tab is open, refresh it. Ctrl+C stops the server. The original V5 command still works after stopping V6, but V5 cannot search the new index.

## First session

1. In Paper library select two indexed papers, click Compare, edit the question if desired and click Ask. Each selected paper contributes up to three passages. The selected-paper search uses dense similarity followed by the cross-encoder. It bypasses graph and external routing.
2. Click Ask a follow-up on a completed answer. V6 uses up to three earlier turns, truncating each to 420 question characters and 750 answer characters. Library retrieval adds previous questions for context. The generator gets previous turns for interpreting references. It should cite fresh evidence. Follow-ups default to Library search. Clear the context with the X or New research.
3. Toggle Brief to request findings, limitations and open questions. Markdown export includes the answer and numbered references. Check factual support manually. Number validation cannot verify entailment.
4. Add papers → Upload PDFs handles up to ten documents per batch, each up to 24 MiB, 150 pages and 1.5 million extracted characters. Use trusted, text-based PDFs. There is no OCR. The two-column heuristic can still misread tables or mixed layouts. Open a paper and choose Ask this paper for a focused question. Remove deletes the V6 entry, including the stored upload. Original papers are protected.
5. Add papers → Expand library queries arXiv for foundational IDs and recent papers across 13 AI topics. Start at 50, then 250 if satisfied. Targets include existing metadata, including original entries with no indexed text. Actual coverage depends on the API, duplicates and available papers. This is a target, not a guaranteed number of full-text papers. The install itself fetches nothing.
6. By default new arXiv records contain searchable abstracts. Use Download and index full PDFs to upgrade existing V6 abstracts as well as new ones. This may take considerable time and bandwidth. Each paper commits separately. Pause waits for an active operation and retains completed additions. Start collection again to resume from stored papers. The search worker is busy during collection. The interface refreshes its index after completion or pause. Abstracts stay available if the PDF is inaccessible. No LLM credits are used for indexing.

## Data and privacy

The old Qdrant collection, papers.json and V4 source files are untouched. V6 stores new metadata, text, vectors and original uploaded PDFs in data/folio_v6/library.sqlite3. Full text fetched from arXiv is stored as text, with a link to the original online PDF. The new data folder contains a Git ignore rule. Back it up with the app stopped. Avoid committing personal data, .env or local databases.

Uploads are indexed on your machine. Asking questions can send matching passages, conversation context and questions to your configured LLM, including excerpts from uploaded PDFs in general searches. Use only material you are allowed to share with that provider. External search sends a query to arXiv. Removing an upload does not erase past answers, browser storage or exports. Preferences can clear local bookmarks and history. Run this single-user server on loopback only.

## Implementation and scope

- src/web_v6.py serves the UI and API and extends V4 LangGraph routing and generation. The existing model is loaded once.
- src/folio_index.py deduplicates using normalized titles, arXiv identifiers without revision suffixes and upload SHA-256 digests. Very similar titles can cause false matches. Each addition embeds only its new text. Extracted text is split within each page into 160-word windows with a 30-word overlap.
- The initial V4 search uses the original pipeline. After additions Qdrant still retrieves original vectors. NumPy computes cosine scores for normalized V6 vectors in memory. The combined keyword index uses SQLite FTS5 BM25 or a rank_bm25 fallback. RRF combines the rankings before the existing V4 reranker. Text search is rebuilt in memory when the library changes. Legacy paper-specific search assumes the original embeddings.npy matches chunks.json.
- Exact repeated library queries cache up to 64 retrieval results in memory. This cache clears on index changes and restart. Each answer still invokes the language model. Graph and external routes do not use this cache.
- src/folio_collect.py collects metadata and upgrades PDFs. If you explicitly want to write public full-text metadata to your configured Neo4j instance, stop the app and run python src/folio_collect.py --sync-graph. This merges paper, author, category and chunk identifiers. It excludes personal uploads and abstract-only records. It does not infer new entity relationships. Existing V4 entity graph queries retain their existing coverage. Removing local papers will not remove remote graph records.
- src/folio6 contains the V6 frontend. tests/test_folio_v6.py runs offline checks with simulated model and network results and real temporary SQLite and PDF files.

## Verification and versioning

With the web app stopped, run:

~~~powershell
python tests/test_folio_v6.py
python src/check_v6.py
~~~

The second command requires your real models, index and evaluation questions. It measures uncached and exact-repeat retrieval separately and verifies that a repeat returns the same IDs. It makes no generation calls. This is a timing check only. V4 relevance labels do not cover the new corpus. Do not carry V4 benchmark claims over to V6 without re-evaluation.

To stage just the code and guide after checking the app:

~~~powershell
git add -- V6_GUIDE.md src/web_v6.py src/check_v6.py src/folio_collect.py src/folio_index.py src/folio6/index.html src/folio6/main.js src/folio6/main.css tests/test_folio_v6.py
git --no-pager diff --cached --stat
~~~

The installer does not create branches, commit, tag or push.
