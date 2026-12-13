# Research Intelligence Agent

An intelligent scientific research assistant combining hybrid information retrieval, neural reranking, knowledge graphs, external research discovery and stateful AI workflow orchestration.

The system retrieves, connects and synthesizes scientific research evidence while providing traceable citations and measurable retrieval performance.

## Features

- Automated research paper discovery using arXiv.
- PDF text extraction and overlapping document chunking.
- Dense semantic retrieval using MiniLM embeddings and Qdrant.
- Sparse lexical retrieval using BM25.
- Hybrid retrieval using Reciprocal Rank Fusion.
- Cross-Encoder neural reranking.
- Scientific entity and relationship extraction using large language models.
- Neo4j knowledge graph with evidence provenance.
- Structured graph queries and graph-expanded retrieval.
- Rule-based and LLM-assisted query routing.
- MCP-based external academic research discovery.
- LangGraph conditional workflow orchestration.
- Citation syntax validation.
- Quantitative retrieval and routing benchmarks.

## Architecture

```mermaid
flowchart TD
    A[User Research Question] --> B[Query Router]

    B --> C[Hybrid Retrieval]
    B --> D[Structured Graph Retrieval]
    B --> E[GraphRAG]
    B --> F[External MCP Tools]

    C --> G[Dense and BM25 Retrieval]
    G --> H[Reciprocal Rank Fusion]
    H --> I[Cross-Encoder Reranking]

    D --> J[Neo4j Knowledge Graph]

    E --> K[Hybrid Seed Retrieval]
    K --> L[Graph Expansion]
    L --> M[Cross-Encoder Reranking]

    F --> N[arXiv API]

    I --> O[Evidence Collection]
    J --> O
    M --> O
    N --> O

    O --> P[Evidence Availability Check]
    P --> Q[LLM Answer Generation]
    Q --> R[Citation Syntax Validation]
    R --> S[Research Answer]
```

The executable workflow representation is available in `evaluation/agent_workflow.mmd`.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Research data | arXiv |
| PDF processing | PyMuPDF |
| Embeddings | all-MiniLM-L6-v2 |
| Vector database | Qdrant |
| Sparse retrieval | BM25 |
| Rank fusion | Reciprocal Rank Fusion |
| Reranking | ms-marco-MiniLM-L6-v2 |
| Graph database | Neo4j |
| Graph query language | Cypher |
| Language model | GPT-OSS-120B via Groq |
| Tool communication | Model Context Protocol |
| Workflow orchestration | LangGraph |
| Evaluation | NumPy, Python, Matplotlib |

## Research Corpus

- 20 scientific research papers.
- 1,765 indexed text chunks.
- 384-dimensional normalized embeddings.
- Research topics covering Transformers, deep learning, large language models and retrieval-augmented generation.

## Knowledge Graph

The Neo4j knowledge graph contains:

| Component | Count |
|---|---:|
| Total nodes | 2,125 |
| Total relationships | 2,418 |
| Scientific entities | 231 |
| Scientific relationships | 249 |
| Authors | 102 |
| Methods | 88 |
| Models | 72 |
| Topics | 44 |
| Datasets | 27 |

All 249 extracted scientific relationships include source chunk identifiers and evidence quotations.

## Retrieval Evaluation

Five retrieval architectures were evaluated using 15 research questions and pooled relevance labels generated through an LLM-as-a-judge approach.

| Method | Precision@5 | Recall@5 | MRR@5 | NDCG@5 | Latency |
|---|---:|---:|---:|---:|---:|
| Dense | 0.573 | 0.313 | 0.747 | 0.587 | 0.018 s |
| BM25 | 0.547 | 0.314 | 0.722 | 0.573 | 0.007 s |
| Hybrid RRF | 0.627 | 0.333 | 0.828 | 0.665 | 0.023 s |
| Hybrid + Reranking | 0.787 | 0.436 | 0.967 | 0.835 | 1.337 s |
| GraphRAG + Reranking | 0.787 | 0.436 | 0.967 | 0.835 | 2.309 s |

![Retrieval Quality](evaluation/v3_retrieval_quality.png)

![Retrieval Latency](evaluation/v3_retrieval_latency.png)

![Source Diversity](evaluation/v3_source_diversity.png)

Hybrid retrieval with neural reranking improved Precision@5 by approximately 37% and NDCG@5 by approximately 42% relative to the dense retrieval baseline.

Graph expansion maintained the same retrieval quality on the existing benchmark while increasing average retrieval latency. This motivates selective GraphRAG invocation rather than applying graph expansion to every research question.

## Query Routing Evaluation

A balanced 40-question benchmark was used to evaluate four retrieval intents.

| Metric | Rule-based | LLM-assisted |
|---|---:|---:|
| Overall accuracy | 77.5% | 90.0% |
| Hybrid | 100% | 100% |
| Graph | 70% | 100% |
| GraphRAG | 70% | 60% |
| External | 70% | 100% |
| Mean routing latency | 0.069 ms | 1.181 s |

![Rule-Based Router](evaluation/router_rules_confusion.png)

![LLM-Assisted Router](evaluation/router_llm_confusion.png)

The LLM-assisted router improved overall routing accuracy by 12.5 percentage points at the expense of additional inference latency.

## Installation

Create and activate a Python virtual environment.

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

The implementation uses MCP 1.x APIs. The tested MCP version is 1.30.0.

## Environment Variables

Create a `.env` file in the project directory.

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b

NEO4J_URI=your_neo4j_uri
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password

ROUTER_MODE=rules
```

Never commit API keys or database credentials.

## Data Preparation

```bash
python src/collector.py
python src/ingestion.py
python src/embeddings.py
python src/vector_db.py
```

Construct the knowledge graph:

```bash
python src/build_graph.py
python src/entity_extraction.py
python src/enrich_graph.py
```

## Run the Research Agent

```bash
python src/agent_workflow.py
```

Example questions:

- How does quantization reduce model size?
- Which papers discuss knowledge distillation?
- Compare pruning and knowledge distillation.
- Find the latest papers about retrieval augmented generation.

## Run Evaluation

```bash
python src/evaluate_graph.py
python src/evaluate_router.py --mode rules
python src/evaluate_router.py --mode llm
python src/plot_graph_results.py
python src/graph_statistics.py
```

The evaluation dataset corresponds to the original indexed corpus. Recollecting research papers may produce a different corpus, requiring regeneration of relevance labels for valid comparisons.

## Project Structure

```text
research-intelligence-agent/
├── src/
│   ├── collector.py
│   ├── ingestion.py
│   ├── embeddings.py
│   ├── retrieval.py
│   ├── vector_db.py
│   ├── llm.py
│   ├── rag.py
│   ├── keyword_search.py
│   ├── hybrid_search.py
│   ├── reranker.py
│   ├── advanced_search.py
│   ├── advanced_rag.py
│   ├── graph_db.py
│   ├── build_graph.py
│   ├── entity_extraction.py
│   ├── enrich_graph.py
│   ├── graph_retrieval.py
│   ├── graph_queries.py
│   ├── query_router.py
│   ├── research_agent.py
│   ├── research_tools.py
│   ├── mcp_server.py
│   ├── mcp_client.py
│   ├── external_retrieval.py
│   └── agent_workflow.py
├── evaluation/
├── data/
├── requirements.txt
├── .gitignore
└── README.md
```

## Experimental Limitations

- The current corpus contains only 20 research papers.
- Relevance labels are generated by an LLM rather than independent human annotators.
- The relevance pool was originally constructed from pre-GraphRAG retrieval methods, potentially disadvantaging newly discovered graph evidence.
- Graph expansion introduces additional reranking candidates and computational overhead.
- Entity extraction uses selected passages rather than complete papers.
- Entity matching relies on basic normalization and exact-name matching.
- Some scientific PDF passages contain reading-order artifacts.
- External research discovery currently uses abstracts rather than complete paper content.
- Citation validation checks reference syntax, not semantic entailment.
- Routing evaluation uses a small, manually constructed benchmark.
- The workflow supports conditional execution but does not yet implement autonomous iterative research.

## Version History

### V1.0 — Baseline Vector RAG

- Research paper collection and ingestion.
- Embedding generation.
- Qdrant vector retrieval.
- Evidence-grounded answer generation.

### V2.0 — Advanced Hybrid RAG

- BM25 retrieval.
- Reciprocal Rank Fusion.
- Cross-Encoder reranking.
- Automated relevance labelling.
- Quantitative retrieval evaluation.

### V3.0 — Knowledge Graph and Agentic Research Workflow

- Neo4j knowledge graph.
- Scientific entity and relationship extraction.
- Evidence provenance.
- Graph-expanded retrieval.
- Structured graph queries.
- Intelligent query routing.
- MCP external research tools.
- LangGraph workflow orchestration.
- Comparative retrieval and routing benchmarks.

## Future Work

- Interactive frontend and backend API.
- Larger research corpus.
- Semantic entity linking.
- Confidence-aware query routing.
- Expanded graph retrieval evaluation.
- Iterative research workflows.
- Semantic citation verification.
- Deployment and performance optimization.

## Author

Paritosh Naithani