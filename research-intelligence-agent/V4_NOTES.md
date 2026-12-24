# Research Intelligence Agent · V4 study guide

**What changed?** V4 made local hybrid retrieval faster and removed the dependency on a live Neo4j connection at startup. The clearest result is a 2.48× speedup for hybrid retrieval on the same GPU, including reranking. Generation and network time were outside that measurement.

## 1. What was saved

The two ZIPs were installers. They wrote Python files to the project's src directory. Running the agent later only needs the project and its original environment, data and services. The first ZIP saved old copies of replaced files under the Windows temporary directory. The startup fix does the same for its own changes. Temporary folders can be cleaned up. Git is the durable version history.

The first installer finished its check before the agent failed to start. That failure did not roll back V4. The second installer addressed the startup failure. Neither installer committed or pushed files, created a tag, changed the .env file, rebuilt the index or modified requirements.txt. The PyTorch GPU installation lives in the virtual environment. Someone reproducing the project needs a compatible GPU-enabled PyTorch build to reproduce GPU timings.

Run these commands inside the project with the virtual environment active.

~~~powershell
git branch --show-current
git status --short
git --no-pager diff v3.0 -- src/advanced_search.py src/reranker.py src/research_agent.py src/graph_retrieval.py src/agent_workflow.py
python src/agent_workflow.py
~~~

Git diff omits untracked files. They appear with ?? in git status. The last known branch was feature/v4-performance. No installer switches branches.

## 2. Follow one question through the code

Suppose the user asks “How can transformers be compressed?” and the router selects hybrid retrieval.

1. The existing embedding model turns the question into a vector. Qdrant returns up to 20 passages similar in meaning. BM25 independently ranks passages by keyword relevance and returns up to 20. The two searches still execute sequentially.
2. Reciprocal Rank Fusion combines the ranked lists. A passage gets credit for high positions in either list. A passage near the top of both lists can rank especially well. This avoids comparing raw BM25 scores directly with vector similarity scores.
3. V4 takes up to 15 passages from the fused list. The cross-encoder reads the question together with each passage and produces a relevance score. It does more work per pair than comparing a question vector with precomputed passage vectors.
4. The reranker sorts by score and returns the best five passages. The existing workflow checks evidence, generates an answer and checks citation references. The performance timer stops before generation. Citation checks do not prove every claim is supported.

### Why three different numbers?

| Argument | Default | Meaning |
|---|---:|---|
| candidate_k | 20 | Search depth for each retrieval method |
| rerank_k | 15 | Target number of fused passages scored by the cross-encoder |
| top_k | 5 | Number of final results requested |

The implementation computes keep = min(candidate_k, max(top_k, rerank_k)). If a caller asks for 18 results with the defaults, the reranker can score 18. The search depth is still an upper bound. Fewer results may exist.

## 3. Read these files in order

| File in src | What to look for |
|---|---|
| advanced_search.py | AdvancedRetriever.search separates search depth from reranking depth. Compare the defaults with rerank_k=20, amp=False. |
| reranker.py | Reranker.rerank builds question-passage pairs, selects precision, checks scores and sorts. Batch size stays 16 and maximum length stays 512 tokens. |
| check_v4.py | The final paired benchmark runs the previous and current configurations using one loaded retriever. |
| benchmark_v4.py | The original candidate and batch sweep. The bundled version explicitly requests FP32 and equal retrieval and reranking depth so the V4 defaults do not change the old experiment. |
| benchmark_precision.py | The second sweep varies depth, number kept and precision separately. It controls autocast outside the reranker. |
| research_agent.py | ResearchAgent.retrieve decides when to connect to Neo4j, when to fall back and when to retry. The original route handlers are in _retrieve. |
| graph_retrieval.py | GraphRetriever can share the already loaded AdvancedRetriever. Look for _owns_advanced and close. |
| agent_workflow.py | ResearchWorkflow.retrieve_local records the route actually used. The CLI banner now says V4. |

## 4. What made it faster?

### GPU acceleration

Windows detected the RTX 3050, but torch originally reported 2.15.0+cpu. The project already selected CUDA when available. Installing torch 2.15.0+cu132 in the Python 3.11 virtual environment enabled that existing logic. Matrix multiplication on cuda:0 succeeded, and both models logged CUDA. BM25 still runs on the CPU. No model was trained or fine-tuned.

### Less cross-encoder work

At 20 candidates and batch size 16, the model normally processes batches of 16 and 4. At 15 candidates, it processes a single batch. The new configuration scores 25% fewer pairs when both candidate sets are full. Increasing the batch size to 32 alone was slower in the first sweep. The experiment did not establish why.

### Automatic mixed precision

V4 applies torch.autocast to cross-encoder prediction on CUDA. Eligible operations can use FP16 while other operations retain higher precision. The model weights are not permanently converted to FP16. CPU execution uses the ordinary precision path. If mixed precision returns NaN or infinity, the reranker retries that prediction in FP32. A wrong number of scores or remaining non-finite values raises an error. This retry does not handle every possible GPU failure.

The low-level reranker defaults to amp=False. AdvancedRetriever.search requests AMP for hybrid retrieval. GraphRAG calls the low-level reranker separately and retains its original graph candidate merge and precision.

## 5. Evidence behind the decision

### Initial measurements

The initial CPU mean was 1,494 ms. A separate first GPU run averaged 112 ms. Later GPU measurements were slower. Differences in timing procedure and laptop conditions make cross-run comparisons less reliable. Use the matched comparison below for a résumé.

### Precision sweep on the RTX 3050

Each setting used 15 questions, five rounds and batch size 16. This is 75 timed requests per setting, with only 15 unique questions.

| Depth | Keep | Mode | Mean ms | P95 ms | P@5 | R@5 | MRR@5 | NDCG@5 |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 20 | 20 | FP32 | 166.55 | 215.79 | .787 | .436 | .967 | .835 |
| 20 | 20 | AMP16 | 81.75 | 97.25 | .787 | .436 | .967 | .835 |
| 20 | 15 | FP32 | 134.61 | 171.61 | .800 | .442 | .967 | .845 |
| 20 | 15 | AMP16 | 65.42 | 79.94 | .800 | .442 | .967 | .845 |
| 15 | 15 | FP32 | 136.42 | 181.54 | .813 | .450 | .956 | .852 |
| 15 | 15 | AMP16 | 65.81 | 78.20 | .813 | .450 | .956 | .852 |
| 20 | 10 | FP32 | 95.91 | 123.04 | .733 | .391 | .967 | .786 |
| 20 | 10 | AMP16 | 51.41 | 61.91 | .733 | .391 | .967 | .786 |

**How to separate the effects.** At fixed 20/20, AMP reduced mean latency from 166.55 to 81.75 ms. Keeping AMP and reranking 15 reduced it further to 65.42 ms. The 15/15 setting had slightly better NDCG and precision but lower MRR. V4 chose 20/15 to preserve the original MRR while improving NDCG. The 0.39 ms mean difference between those two settings is too small to treat as decisive. Keeping only 10 was faster but lost relevant passages.

### Final paired check

| Metric | V3 settings on GPU | V4 settings on GPU |
|---|---:|---:|
| Mean latency | 150.974 ms | 60.798 ms |
| P50 | 137.497 ms | 59.019 ms |
| P95 | 223.359 ms | 77.574 ms |
| Precision@5 | .787 | .800 |
| Recall@5 | .436 | .442 |
| MRR@5 | .967 | .967 |
| NDCG@5 | .835 | .845 |

Speedup = 150.974 / 60.798 = 2.48×. Mean latency fell about 59.7%. The check used three rounds, 45 timed requests per setting, randomized order within each question, warm-up calls and CUDA synchronization before and after timing. Both settings used the same loaded model. The baseline recreates V3 settings inside V4.

- P50 is the median request latency. P95 gives a sense of slower requests. With 45 measurements it is sensitive to a few slow requests.
- Precision@5 is the fraction of the five returned chunks labeled relevant. A mean of .800 means four relevant chunks out of five on average.
- Recall@5 is the fraction of all known relevant chunks retrieved in the top five.
- MRR@5 rewards putting the first relevant chunk near the top. First place earns 1, second earns 1/2, and no hit earns 0.
- NDCG@5 rewards placing multiple relevant chunks high in the list, relative to the best possible ranking under the labels.

The relevance labels were automated. Repeating questions improves timing estimates but does not expand coverage. These measurements do not establish accuracy on new questions, correctness of generated answers or a 50× end-to-end improvement.

## 6. Why the agent crashed after the successful benchmark

The graph driver failed to resolve the configured Neo4j hostname. That happened before authentication. The traceback alone cannot establish whether the cause was local DNS, a stale URI or an unavailable cloud instance.

V3 connected to Neo4j at startup. V4 loads the hybrid retriever once, then creates the graph connection only on a graph or GraphRAG request. Missing configuration or a handled connection failure routes the question to hybrid search. The workflow records the effective route and retries the graph connection on the next graph question. Graph traversal still requires a reachable database. Hybrid search cannot guarantee answers to graph-specific questions. Authentication failures and unrelated code errors are not silently treated as a DNS outage.

The startup fix was tested with a simulated outage and recovery. To verify real graph availability, run python src/graph_db.py and check that the connection test returns 1. During agent use compare Selected route, Effective route and Workflow trace. External paper search still relies on MCP and network access.

## 7. Reproduce or present V4

Run only one project command at a time. Close the agent before running the benchmark.

~~~powershell
python src/check_v4.py
python src/agent_workflow.py
~~~

The check writes a new evaluation/v4_check_*.json. The recorded paired result was v4_check_20261225_000551_654737.json. Optional longer experiments are python src/benchmark_v4.py and python src/benchmark_precision.py.

**Interview summary.** I separated retrieval depth from reranking depth and used CUDA mixed precision for the cross-encoder. On 15 automatically labeled questions, a paired RTX 3050 benchmark reduced mean hybrid retrieval latency from 151 ms to 61 ms while MRR@5 stayed at 0.967. I also made graph connectivity optional at startup and exposed the actual fallback route.

**Outside V4.** No new cache, concurrent search, dynamic reranking policy, sequence-length reduction, website or deployment was added. The original 50× goal remains open.
