"""Measure offline retrieval and exact repeat hits separately, without calling an LLM."""
from datetime import datetime
import json
import math
from statistics import mean,median
from time import perf_counter

import torch
from advanced_search import AdvancedRetriever
from folio_index import Shelf,Search,ROOT


def main():
    questions=json.loads((ROOT/"evaluation/questions.json").read_text(encoding="utf-8-sig"))
    engine=AdvancedRetriever()
    shelf=Shelf()
    try:
        search=Search(engine,shelf)
        sync=torch.cuda.synchronize if torch.cuda.is_available() else lambda:None
        timings={"uncached":[],"repeat":[]}
        search.retrieve(questions[0]["question"],[])
        for item in questions:
            search.cache.clear()
            for key in timings:
                sync()
                start=perf_counter()
                rows=search.retrieve(item["question"],[])
                sync()
                timings[key].append((perf_counter()-start)*1000)
                if not rows or search.cache_hit!=(key=="repeat"):
                    raise RuntimeError("Unexpected retrieval or cache result")
                ids=[r["chunk_id"] for r in rows]
                if key=="uncached":
                    expected=ids
                elif ids!=expected:
                    raise RuntimeError("Repeat changed the results")
        report=dict(papers=len(search.groups),chunks=len(search.rows),timings_ms=timings)
        for name,t in timings.items():
            print(f"{name} mean {mean(t):.3f} ms, median {median(t):.3f} ms, P95 {sorted(t)[math.ceil(.95*len(t))-1]:.3f} ms")
        path=ROOT/"evaluation"/datetime.now().strftime("v6_timing_%Y%m%d_%H%M%S.json")
        path.write_text(json.dumps(report,indent=2),encoding="utf-8")
        print("Saved",path)
    finally:
        engine.close()
        shelf.close()


if __name__=="__main__":
    main()
