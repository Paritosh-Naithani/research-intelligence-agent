"""Offline smoke tests. No model loads, credentials or network connections."""
import asyncio
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import web_v5 as w


class Stub:
    def __init__(self):
        self.workflow = self
        self.closed = False

    def stream(self, inputs, stream_mode):
        assert stream_mode == "updates"
        yield {"route_query": {"route": self.mode}}
        if inputs["question"] == "fail":
            yield {"external": {"sources": [], "retrieval_error": "private diagnostic"}}
            return
        yield {"hybrid": {"sources": [{"title": "Paper", "local_path":"private"}],
                          "route":"hybrid", "retrieval_time":.063}}
        yield {"generate": {"answer":"Answer [1]", "generation_time":.05}}
        yield {"verify_citations":{"citation_validation":{"valid":True}}}

    def close(self):
        self.closed = True


class WebTest(unittest.IsolatedAsyncioTestCase):
    async def test_routes(self):
        model = Stub()
        with patch.object(w,"load_engine",return_value=(model,"CPU")), patch.object(w,"library",return_value=[]):
            async with w.lifespan(w.app):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=w.app),
                                             base_url="http://"+w.HOST) as client:
                    for _ in range(100):
                        if (await client.get("/api/status")).json()["status"]=="ready":
                            break
                        await asyncio.sleep(.01)
                    for path in ("/","/main.js","/main.css","/api/papers"):
                        self.assertEqual((await client.get(path)).status_code,200)
                    self.assertEqual((await client.get("/.env")).status_code,404)
                    self.assertEqual((await client.get("/",headers={"Origin":"https://other.example"})).status_code,403)
                    for data in ({"question":" "},{"question":"a"*1201},{"question":"hi","mode":"unknown"}):
                        self.assertEqual((await client.post("/api/ask",json=data)).status_code,400)
                    w.app.state.desk.busy=True
                    self.assertEqual((await client.post("/api/ask",json={"question":"x"})).status_code,503)
                    w.app.state.desk.busy=False
                    for mode in sorted(w.MODES):
                        r=await client.post("/api/ask",json={"question":"test","mode":mode})
                        rows=[json.loads(line) for line in r.text.splitlines()]
                        self.assertEqual([x["stage"] for x in rows],["search","evidence","done"])
                        self.assertEqual(rows[0]["requested"],mode)
                        self.assertEqual(rows[1]["retrieval_ms"],63)
                        self.assertEqual(rows[2]["answer"],"Answer [1]")
                        self.assertNotIn("private",r.text)
                    r=await client.post("/api/ask",json={"question":"fail","mode":"external"})
                    self.assertNotIn("private",r.text)
                    self.assertEqual(json.loads(r.text.splitlines()[-1])["stage"],"error")
        self.assertTrue(model.closed)


if __name__=="__main__":
    unittest.main()
