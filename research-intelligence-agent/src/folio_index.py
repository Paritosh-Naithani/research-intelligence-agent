"""V6 incremental, local-only paper store. All writes run on the model worker."""
from collections import OrderedDict
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 24 * 1024 * 1024


def norm(title):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", title).casefold())


def base_id(value):
    return re.sub(r"v\d+$", "", str(value))


def read_page(page):
    # Split likely two-column sections only if both sides have enough prose.
    w = page.rect.width
    blocks = [b for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
    blocks.sort(key=lambda b: (b[1], b[0]))
    left = [b for b in blocks if b[2] <= .52*w]
    right = [b for b in blocks if b[0] >= .48*w and b not in left]
    if min(sum(len(b[4]) for b in col) for col in (left,right)) < 300:
        return " ".join(page.get_text(sort=True).split())
    out, a, b = [], [], []
    for item in blocks:
        if item in left:
            a.append(item[4])
        elif item in right:
            b.append(item[4])
        else:
            out.extend(a+b+[item[4]])
            a, b = [], []
    return " ".join(" ".join(out+a+b).split())


def parse_pdf(raw, name):
    import pymupdf
    if not raw.startswith(b"%PDF-") or len(raw)>LIMIT:
        raise ValueError("Choose a PDF of at most 24 MiB.")
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass or not 1 <= len(doc) <= 150:
                raise ValueError("Use an unlocked document with 1 to 150 pages.")
            title = " ".join((doc.metadata.get("title") or "").split())[:300]
            if norm(title) in ("","untitled","document","microsoftword"):
                title = Path(name).stem[:200] or "Uploaded paper"
            author = (doc.metadata.get("author") or "")[:300]
            pages = []
            length = 0
            for number,page in enumerate(doc,1):
                text = read_page(page)
                length += len(text)
                if length>1500000:
                    raise ValueError("Too much text. Split this document into smaller PDFs.")
                if text:
                    pages.append((number,text))
    except (pymupdf.FileDataError, RuntimeError) as exc:
        raise ValueError("Unreadable PDF. Try exporting a fresh copy.") from exc
    if length < 80:
        raise ValueError("No usable text. Scanned pages require OCR before upload.")
    return title, author, pages


def windows(pages):
    for number,text in pages:
        words = text.split()
        for n in range(0,len(words),130):
            yield number," ".join(words[n:n+160])
            if n+160>=len(words):
                break


class Shelf:
    def __init__(self, root=ROOT):
        self.root=Path(root)
        self.folder=self.root/"data"/"folio_v6"
        self.folder.mkdir(parents=True,exist_ok=True)
        (self.folder/".gitignore").write_text("*\n",encoding="utf-8")
        self.db=sqlite3.connect(self.folder/"library.sqlite3")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS papers(
          id TEXT PRIMARY KEY, title_key TEXT UNIQUE, digest TEXT UNIQUE,
          meta TEXT NOT NULL, pdf BLOB);
        CREATE TABLE IF NOT EXISTS pieces(
          id TEXT PRIMARY KEY, pid TEXT, page, text TEXT NOT NULL, vector BLOB NOT NULL);
        CREATE INDEX IF NOT EXISTS by_paper ON pieces(pid);
        """)
        path=self.root/"data/metadata/papers.json"
        rows=json.loads(path.read_text(encoding="utf-8-sig"))
        self.original=list(rows.values()) if isinstance(rows,dict) else rows
        self.old={str(r["paper_id"]):dict(r,kind="Original") for r in self.original}
        self.old_titles={norm(p["title"]) for p in self.original}
        self.old_ids={base_id(k) for k in self.old}

    def added(self):
        return [json.loads(row[0]) for row in self.db.execute("SELECT meta FROM papers ORDER BY rowid DESC")]

    def all(self):
        return self.added()+list(self.old.values())

    def known(self, pid, title, digest=None):
        if base_id(pid) in self.old_ids or norm(title) in self.old_titles:
            return True
        return bool(self.db.execute("SELECT 1 FROM papers WHERE id=? OR title_key=? OR digest=?",
                                    (pid,norm(title),digest)).fetchone())

    def insert(self, model, meta, pages, raw=None, upgrade=False):
        pid=meta["paper_id"]
        digest=hashlib.sha256(raw).hexdigest() if raw else None
        if not upgrade and self.known(pid,meta["title"],digest):
            return False
        parts=list(windows(pages))
        if not parts:
            raise ValueError("Empty paper")
        vectors=np.asarray(model.encode([s for _,s in parts],batch_size=16,normalize_embeddings=True,
                                         convert_to_numpy=True,show_progress_bar=False),dtype="<f4")
        if vectors.ndim!=2 or vectors.shape[0]!=len(parts) or not np.isfinite(vectors).all():
            raise ValueError("Invalid embedding output")
        # Each paper commits atomically, including upgrades from abstract to PDF.
        with self.db:
            if upgrade:
                prev=self.db.execute("SELECT meta FROM papers WHERE id=?",(pid,)).fetchone()
                if not prev or json.loads(prev[0])["kind"]!="Abstract":
                    raise ValueError("Only an existing abstract can be upgraded.")
                self.db.execute("DELETE FROM pieces WHERE pid=?",(pid,))
                self.db.execute("DELETE FROM papers WHERE id=?",(pid,))
            self.db.execute("INSERT INTO papers VALUES(?,?,?,?,?)",
                            (pid,norm(meta["title"]),digest,json.dumps(meta),raw))
            self.db.executemany("INSERT INTO pieces VALUES(?,?,?,?,?)",(
                (f"v6:{pid}:{i}",pid,n,t,v.tobytes()) for i,((n,t),v) in enumerate(zip(parts,vectors))))
        return True

    def upload(self, model, raw, name):
        digest=hashlib.sha256(raw).hexdigest()
        pid="upload-"+digest
        if self.db.execute("SELECT 1 FROM papers WHERE digest=?",(digest,)).fetchone():
            return False
        title,author,pages=parse_pdf(raw,name)
        meta=dict(paper_id=pid,title=title,authors=[author] if author else [],
                  published="",abstract=pages[0][1][:1100],pdf_url="/api/pdf/"+digest,kind="Upload")
        return self.insert(model,meta,pages,raw)

    def remove(self, pid):
        with self.db:
            self.db.execute("DELETE FROM pieces WHERE pid=?",(pid,))
            return self.db.execute("DELETE FROM papers WHERE id=?",(pid,)).rowcount

    def rows(self):
        papers={p["paper_id"]:p for p in self.added()}
        for cid,pid,page,text,vec in self.db.execute("SELECT * FROM pieces ORDER BY rowid"):
            p=papers[pid]
            yield dict(chunk_id=cid,paper_id=pid,page=page,text=text,title=p["title"],
                       pdf_url=p["pdf_url"],authors=p["authors"],published=p["published"],
                       kind=p["kind"]),np.frombuffer(vec,dtype="<f4")

    def close(self):
        self.db.close()


class Search:
    """Share the existing encoder, Qdrant connection, RRF and cross-encoder."""
    def __init__(self, advanced, shelf):
        self.advanced=advanced
        self.base=advanced.hybrid_retriever
        self.shelf=shelf
        self.model=self.base.model
        self.cache=OrderedDict()
        self.cache_hit=False
        self.reload()
        advanced.hybrid_retriever=self

    def reload(self):
        self.cache.clear()
        self.cache_hit=False
        self.original=self.base.keyword_retriever.chunks
        self.rows=list(self.original)
        vectors=[]
        for row,vec in self.shelf.rows():
            self.rows.append(row)
            vectors.append(vec)
        self.extra=np.stack(vectors) if vectors else None
        self.groups={}
        for i,row in enumerate(self.rows):
            self.groups.setdefault(str(row["paper_id"]),[]).append(i)
        self.fts=getattr(self,"fts",None)
        if self.fts is not None:
            self.fts.close()
        self.fts=sqlite3.connect(":memory:",check_same_thread=False)
        try:
            self.fts.execute("CREATE VIRTUAL TABLE docs USING fts5(text)")
        except sqlite3.OperationalError:
            # Some Python installations omit the SQLite full-text extension.
            from rank_bm25 import BM25Okapi
            from keyword_search import tokenize
            self.fts.close()
            self.fts=None
            self.legacy_vectors=None
            self.bm=BM25Okapi([tokenize(r["text"]) for r in self.rows])
            return
        self.fts.executemany("INSERT INTO docs(rowid,text) VALUES(?,?)",
                             ((i+1,r["text"]) for i,r in enumerate(self.rows)))
        self.fts.commit()
        self.legacy_vectors=None

    def keyword(self,q,n):
        terms=list(dict.fromkeys(re.findall(r"\w+", q.lower())))[:40]
        if not terms:
            return []
        if self.fts is None:
            scores=self.bm.get_scores(terms)
            return [dict(self.rows[i],score=float(scores[i])) for i in np.argsort(-scores)[:n] if scores[i]>0]
        match=" OR ".join('"'+term+'"' for term in terms)
        return [dict(self.rows[i-1],score=-score) for i,score in self.fts.execute(
            "SELECT rowid,rank FROM docs WHERE docs MATCH ? ORDER BY rank LIMIT ?",(match,n))]

    def search(self,query,top_k=5,candidate_k=20):
        if self.extra is None:
            return self.base.search(query,top_k=top_k,candidate_k=candidate_k)
        from vector_db import COLLECTION_NAME
        vec=np.asarray(self.model.encode(query,normalize_embeddings=True),dtype=np.float32)
        hits=self.base.client.query_points(collection_name=COLLECTION_NAME,query=vec.tolist(),
                                           limit=candidate_k,with_payload=True)
        dense=[dict(pt.payload,score=float(pt.score)) for pt in hits.points]
        scores=self.extra @ vec
        for i in np.argsort(-scores)[:candidate_k]:
            dense.append(dict(self.rows[len(self.original)+i],score=float(scores[i])))
        dense.sort(key=lambda r:r["score"],reverse=True)
        return self.base.reciprocal_rank_fusion(dense[:candidate_k],self.keyword(query,candidate_k))[:top_k]

    def scoped(self,q,ids):
        vec=np.asarray(self.model.encode(q,normalize_embeddings=True),dtype=np.float32)
        groups=[]
        for pid in ids:
            ix=self.groups[pid]
            if ix[0]<len(self.original):
                path=self.shelf.root/"data/processed/embeddings.npy"
                if self.legacy_vectors is None and path.exists():
                    self.legacy_vectors=np.load(path,mmap_mode='r',allow_pickle=False)
                if self.legacy_vectors is not None and len(self.legacy_vectors)==len(self.original):
                    matrix=self.legacy_vectors[ix]
                else:
                    matrix=np.asarray(self.model.encode([self.rows[i]["text"] for i in ix],
                                      normalize_embeddings=True,convert_to_numpy=True))
            else:
                matrix=self.extra[np.array(ix)-len(self.original)]
            ranked=np.argsort(-(matrix @ vec))[:(8 if len(ids)==2 else 15)]
            docs=[self.rows[ix[i]] for i in ranked]
            groups.append(self.advanced.reranker.rerank(q,docs,top_k=3 if len(ids)==2 else 5,amp=True))
        return [item for group in groups for item in group]

    def retrieve(self,q,ids):
        key=(q,tuple(ids))
        self.cache_hit=key in self.cache
        if not self.cache_hit:
            self.cache[key]=self.scoped(q,ids) if ids else self.advanced.search(q)
            if len(self.cache)>64:
                self.cache.popitem(last=False)
        self.cache.move_to_end(key)
        return [row.copy() for row in self.cache[key]]

    def close(self):
        if self.fts is not None:
            self.fts.close()
        self.base.close()
