"""Offline tests for SQLite persistence, PDF parsing, scoped retrieval and V6 API."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

import httpx
import numpy as np
import pymupdf

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import web_v6 as w
from folio_index import Shelf, Search
import folio_collect as collector


def make_pdf(title):
    with pymupdf.open() as doc:
        doc.set_metadata({"title":title})
        for i in range(2):
            page=doc.new_page()
            page.insert_text((54,90),("Data efficient compression of transformer models.\n"
                                      "This test compares pruning and quantization on text.\n")*3)
        return doc.tobytes()


def setup(root):
    path=root/"data"/"metadata"
    path.mkdir(parents=True)
    (path/"papers.json").write_text("[]")


class Encoder:
    def encode(self,texts,**kwargs):
        if isinstance(texts,str):
            return np.array([1.,0.])
        return np.array([[1.,0.] for _ in texts])


class Agent:
    def __init__(self):
        self.hybrid_retriever=SimpleNamespace(model=Encoder(),keyword_retriever=SimpleNamespace(chunks=[]),
            client=SimpleNamespace(query_points=lambda **kw:SimpleNamespace(points=[])),
            reciprocal_rank_fusion=lambda a,b:a,close=lambda:None)
        self.reranker=SimpleNamespace(rerank=lambda q,rows,top_k,amp:rows[:top_k])
    def search(self,q):
        return self.hybrid_retriever.search(q)


class Stub:
    def __init__(self):
        self.workflow=self
        self.agent=SimpleNamespace(hybrid_retriever=Agent())
    def stream(self,inputs,stream_mode):
        yield {"route_query":{"route":self.mode}}
        hits=self.index.retrieve(inputs['question'],self.ids)
        yield {"hybrid":{"sources":hits,"route":"hybrid","retrieval_time":.04}}
        yield {"generate":{"answer":"Evidence [1].","generation_time":.2}}
        yield {"verify_citations":{"citation_validation":{"valid":True},"trace":["test"]}}
    def close(self):
        self.index.close()


class TestStore(unittest.TestCase):
    def test_restart_and_cache(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            setup(root)
            db=Shelf(root)
            raw=make_pdf("A")
            self.assertTrue(db.upload(Encoder(),raw,"a.pdf"))
            self.assertFalse(db.upload(Encoder(),raw,"b.pdf"))
            self.assertFalse(db.upload(Encoder(),make_pdf("A"),"c.pdf"))
            db.close()
            db=Shelf(root)
            index=Search(Agent(),db)
            pid=db.all()[0]["paper_id"]
            self.assertTrue(index.keyword("pruning",5))
            self.assertEqual(len(index.retrieve("Test",[pid])),2)
            self.assertFalse(index.cache_hit)
            index.retrieve("Test",[pid])
            self.assertTrue(index.cache_hit)
            with patch.dict(sys.modules,vector_db=SimpleNamespace(COLLECTION_NAME="mock")):
                self.assertEqual(len(index.retrieve("compression",[])),2)
            db.remove(pid)
            index.reload()
            self.assertFalse(index.groups)
            self.assertFalse(index.cache)
            index.close()
            db.close()

    def test_collect(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            setup(root)
            db=Shelf(root)
            paper=SimpleNamespace(title="Test", summary="Summary",get_short_id=lambda:"2301.12345v2",
                published=SimpleNamespace(isoformat=lambda:"2023"),authors=[],doi="",categories=[])
            progress=dict(added=0,total=0,upgraded=0,errors=0)
            with patch.object(collector,'discover',return_value=[paper,paper]):
                collector.collect(db,Encoder(),50,False,threading.Event(),progress)
            self.assertEqual(progress['added'],1)
            meta=db.added()[0]
            self.assertEqual(meta['kind'],'Abstract')
            db.insert(Encoder(),dict(meta,kind="Full text"),[(3,"Example")],upgrade=True)
            self.assertEqual(next(db.rows())[0]['page'],3)
            db.close()


class TestAPI(unittest.IsolatedAsyncioTestCase):
    async def test_upload_and_scoping(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            setup(root)
            engine=Stub()
            with patch.object(w,'ROOT',root),patch.object(w,'Shelf',lambda:Shelf(root)),patch.object(w,'load_engine',lambda:(engine,'CPU')):
                async with w.lifespan(w.app):
                    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=w.app),base_url="http://"+w.HOST) as c:
                        for _ in range(100):
                            if w.app.state.desk.status=='ready':
                                break
                            await asyncio.sleep(.02)
                        self.assertEqual(w.app.state.desk.status,"ready")
                        headers={"x-folio":"6"}
                        url="/api/library/upload"
                        self.assertEqual((await c.post(url)).status_code,403)
                        self.assertEqual((await c.post(url,headers=headers,content=b"bad")).status_code,400)
                        for title in ("Quantization","Attention"):
                            r=await c.post(url,headers=headers,content=make_pdf(title))
                            self.assertEqual(r.status_code,200,r.text)
                        rows=(await c.get("/api/papers")).json()
                        ids=[x['id'] for x in rows]
                        self.assertEqual(len(ids),2)
                        self.assertTrue((await c.get(rows[0]['url'])).content.startswith(b"%PDF"))
                        params={"ids":ids,"mode":"auto","question":"Compare","turns":[{"q":"Earlier","a":"OK"}],"report":True}
                        result=await c.post("/api/ask",json=params)
                        data=[json.loads(line) for line in result.text.splitlines()]
                        self.assertEqual(data[0]["requested"],"hybrid")
                        self.assertEqual({x["id"] for x in data[1]["sources"]},set(ids))
                        self.assertTrue(engine.report and engine.turns)
                        self.assertEqual(data[-1]["stage"],"done")
                        await c.post("/api/library/remove?name="+ids[0],headers=headers)
                        self.assertEqual((await c.get(rows[0]["url"])).status_code,404)
                        self.assertEqual((await c.post("/api/ask",json=params)).status_code,400)


if __name__=="__main__":
    unittest.main()
