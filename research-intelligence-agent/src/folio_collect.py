"""Bounded, restartable arXiv collection. Imported only from the V6 worker."""
from itertools import zip_longest
import re
import time
from folio_index import base_id, parse_pdf, LIMIT

SEEDS = ("1706.03762 1810.04805 1512.03385 2010.11929 2106.09685 2305.14314 "
         "2005.11401 2210.03629 1406.2661 2006.11239 1609.02907 2103.00020 "
         "1701.06538 2005.14165 2302.13971 1511.06434 1312.6114 1503.02531").split()
TOPICS = ("machine learning","deep learning","transformer architecture","language models",
          "retrieval augmented generation","AI agents","computer vision","reinforcement learning",
          "diffusion models","graph neural networks","model compression","explainable AI",
          "multimodal learning")


def discover(stop, progress):
    import arxiv
    client=arxiv.Client(page_size=75,delay_seconds=3.5,num_retries=2)
    def fetch(**args):
        try:
            return list(client.results(arxiv.Search(**args)))
        except Exception as exc:
            progress['errors']+=1
            progress['last_error']=type(exc).__name__
            return []
    progress["label"]="Looking up foundational papers"
    yield from fetch(id_list=SEEDS,max_results=len(SEEDS))
    batches=[]
    for topic in TOPICS:
        if stop.is_set():
            return
        progress["label"]="Searching for "+topic
        query=f'(cat:cs.AI OR cat:cs.LG OR cat:cs.CL OR cat:cs.CV OR cat:stat.ML) AND all:"{topic}"'
        batches.append(fetch(query=query,max_results=55,sort_by=arxiv.SortCriterion.SubmittedDate))
    for row in zip_longest(*batches):
        for record in row:
            if record is not None:
                yield record


def collect(shelf,model,target,full,stop,progress):
    count=len(shelf.all())
    if count<target:
        for record in discover(stop,progress):
            if stop.is_set():
                return
            pid=base_id(record.get_short_id())
            if not re.fullmatch(r"\d{4}\.\d{4,5}",pid) or shelf.known(pid,record.title):
                continue
            abstract=" ".join(record.summary.split())
            if not abstract:
                continue
            p=dict(paper_id=pid, title=" ".join(record.title.split()), authors=[a.name for a in record.authors],
                   published=record.published.isoformat(), categories=record.categories, doi=record.doi or "",
                   abstract=abstract,pdf_url="https://arxiv.org/pdf/"+pid,kind="Abstract")
            progress["label"]="Indexing abstracts"
            if shelf.insert(model,p,[("Abstract",abstract)]):
                count+=1
                progress["added"]+=1
                progress["total"]=count
            if count>=target:
                break
    if full:
        import httpx
        with httpx.Client(timeout=30,headers={"User-Agent":"FolioResearch/6.0 (local academic reader)"}) as client:
            for p in reversed(shelf.added()):
                if p['kind']!='Abstract':
                    continue
                progress["label"]="Fetching PDF · "+p["title"][:65]
                if stop.wait(3.5):
                    return
                try:
                    data=bytearray()
                    with client.stream("GET",p["pdf_url"]) as response:
                        if response.status_code in (429,403,503):
                            progress['errors']+=1
                            progress['last_error']="arXiv HTTP "+str(response.status_code)+". Retry later."
                            return
                        response.raise_for_status()
                        for piece in response.iter_bytes(65536):
                            if stop.is_set():
                                return
                            data.extend(piece)
                            if len(data)>LIMIT:
                                raise ValueError("PDF exceeds size limit")
                    _,_,pages=parse_pdf(bytes(data),p["title"])
                    shelf.insert(model,dict(p,kind="Full text"),pages,upgrade=True)
                    progress["upgraded"]+=1
                except (httpx.HTTPError,ValueError) as exc:
                    progress["errors"]+=1
                    progress["last_error"]=type(exc).__name__


def sync_graph():
    # Explicit opt-in. Only publicly collected metadata and page identifiers leave this machine.
    from graph_db import GraphDB
    from build_graph import insert_papers, insert_chunks
    from folio_index import Shelf
    store=Shelf()
    graph=GraphDB()
    try:
        graph.verify_connection()
        papers=[p for p in store.added() if p["kind"]=="Full text"]
        ids={p["paper_id"] for p in papers}
        insert_papers(graph,papers)
        rows=[dict(chunk_id=cid,paper_id=pid,page=page) for cid,pid,page in
              store.db.execute("SELECT id,pid,page FROM pieces") if pid in ids]
        insert_chunks(graph,rows)
        print(f"Synced {len(papers)} public papers and {len(rows)} page references.")
    finally:
        graph.close()
        store.close()


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--sync-graph"]:
        sync_graph()
    else:
        print("Use the Expand library button in Folio. Optional Neo4j sync requires --sync-graph.")
