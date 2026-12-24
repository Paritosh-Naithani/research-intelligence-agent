import time
import traceback
from typing import TypedDict, List, Dict, Any

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from research_agent import ResearchAgent

from external_retrieval import retrieve_external

from advanced_rag import validate_citations

from llm import generate_answer


class ResearchState(TypedDict, total=False):

    question: str

    route: str

    requested_route: str

    router: str

    sources: List[Dict[str, Any]]

    graph_records: List[Dict[str, Any]]

    answer: str

    citation_validation: Dict[str, Any]

    routing_time: float

    retrieval_time: float

    generation_time: float

    retrieval_error: str

    trace: List[str]


class ResearchWorkflow:

    def __init__(self):

        self.agent = ResearchAgent()

        self.workflow = self.build_workflow()


    def route_query(self, state):

        start = time.perf_counter()

        decision = self.agent.router.route(
            state["question"]
        )

        return {

            "route": decision["route"],

            "requested_route": decision["route"],

            "router": decision["router"],

            "routing_time": (
                time.perf_counter() - start
            ),

            "trace": [
                "route_query"
            ]
        }


    def select_route(self, state):

        return state["route"]


    def retrieve_local(self, state, route):

        start = time.perf_counter()

        try:

            result = self.agent.retrieve(
                state["question"],
                route
            )

            return {

                "sources": result["sources"],

                "graph_records": result["graph_records"],

                "route": result["route"],

                "retrieval_time": (
                    time.perf_counter() - start
                ),

                "trace": (
                    state.get("trace", [])
                    + ([route + "_to_" + result["route"]] if result["route"] != route else [])
                    + [result["route"] + "_retrieval"]
                )
            }

        except Exception as error:

            return {

                "sources": [],

                "graph_records": [],

                "retrieval_error": str(error),

                "retrieval_time": (
                    time.perf_counter() - start
                ),

                "trace": (
                    state.get("trace", [])
                    + ["retrieval_failed"]
                )
            }


    def hybrid_retrieval(self, state):

        return self.retrieve_local(
            state,
            "hybrid"
        )


    def graph_retrieval(self, state):

        return self.retrieve_local(
            state,
            "graph"
        )


    def graphrag_retrieval(self, state):

        return self.retrieve_local(
            state,
            "graphrag"
        )


    def external_retrieval(self, state):

        start = time.perf_counter()

        try:

            sources = retrieve_external(
                state["question"],
                top_k=5
            )

            return {

                "sources": sources,

                "graph_records": [],

                "retrieval_time": (
                    time.perf_counter() - start
                ),

                "trace": (
                    state.get("trace", [])
                    + ["external_mcp_retrieval"]
                )
            }

        except Exception as error:

            return {

                "sources": [],

                "graph_records": [],

                "retrieval_error": str(error),

                "retrieval_time": (
                    time.perf_counter() - start
                ),

                "trace": (
                    state.get("trace", [])
                    + ["external_retrieval_failed"]
                )
            }


    def check_evidence(self, state):

        return {

            "trace": (
                state.get("trace", [])
                + ["check_evidence"]
            )
        }


    def evidence_route(self, state):

        if state.get("sources"):

            return "generate"

        return "no_evidence"


    def no_evidence(self, state):

        error = state.get("retrieval_error")

        answer = (
            "No supporting research evidence "
            "was found."
        )

        if error:

            answer += (
                " Retrieval could not be completed."
            )

        return {

            "answer": answer,

            "generation_time": 0,

            "citation_validation": {},

            "trace": (
                state.get("trace", [])
                + ["no_evidence"]
            )
        }


    def generate(self, state):

        start = time.perf_counter()

        prompt = self.agent.build_prompt(
            state["question"],
            state["sources"],
            state.get("graph_records", []),
            state["route"]
        )

        if state["route"] == "external":

            prompt += """

IMPORTANT:
The external sources contain paper abstracts,
not complete papers.

Do not claim to have read full papers.

Distinguish claims made in abstracts from
independently established scientific facts.
"""

        answer = generate_answer(prompt)

        if not answer or not answer.strip():

            raise ValueError(
                "LLM returned an empty answer"
            )

        return {

            "answer": answer,

            "generation_time": (
                time.perf_counter() - start
            ),

            "trace": (
                state.get("trace", [])
                + ["generate_answer"]
            )
        }


    def verify_citations(self, state):

        validation = validate_citations(
            state["answer"],
            len(state["sources"])
        )

        return {

            "citation_validation": validation,

            "trace": (
                state.get("trace", [])
                + ["verify_citations"]
            )
        }


    def build_workflow(self):

        builder = StateGraph(ResearchState)

        builder.add_node(
            "route_query",
            self.route_query
        )

        builder.add_node(
            "hybrid",
            self.hybrid_retrieval
        )

        builder.add_node(
            "graph",
            self.graph_retrieval
        )

        builder.add_node(
            "graphrag",
            self.graphrag_retrieval
        )

        builder.add_node(
            "external",
            self.external_retrieval
        )

        builder.add_node(
            "check_evidence",
            self.check_evidence
        )

        builder.add_node(
            "generate",
            self.generate
        )

        builder.add_node(
            "no_evidence",
            self.no_evidence
        )

        builder.add_node(
            "verify_citations",
            self.verify_citations
        )

        builder.add_edge(
            START,
            "route_query"
        )

        builder.add_conditional_edges(
            "route_query",
            self.select_route,
            {
                "hybrid": "hybrid",
                "graph": "graph",
                "graphrag": "graphrag",
                "external": "external"
            }
        )

        for node in [
            "hybrid",
            "graph",
            "graphrag",
            "external"
        ]:

            builder.add_edge(
                node,
                "check_evidence"
            )

        builder.add_conditional_edges(
            "check_evidence",
            self.evidence_route,
            {
                "generate": "generate",
                "no_evidence": "no_evidence"
            }
        )

        builder.add_edge(
            "generate",
            "verify_citations"
        )

        builder.add_edge(
            "verify_citations",
            END
        )

        builder.add_edge(
            "no_evidence",
            END
        )

        return builder.compile()


    def run(self, question):

        start = time.perf_counter()

        result = self.workflow.invoke({
            "question": question
        })

        result["total_time"] = (
            time.perf_counter() - start
        )

        return result


    def close(self):

        self.agent.close()


def main():

    workflow = ResearchWorkflow()

    print("\nResearch Intelligence Agent V4")

    print("LangGraph + GraphRAG + MCP")

    print("Type 'exit' to quit.")

    try:

        while True:

            question = input(
                "\nResearch question: "
            ).strip()

            if question.lower() in [
                "exit",
                "quit"
            ]:

                break

            if not question:

                continue

            try:

                result = workflow.run(question)

                print("\n" + "=" * 60)

                print("RESEARCH ANSWER")

                print("=" * 60)

                print(result["answer"])

                print("\nSOURCES")

                for index, source in enumerate(
                    result.get("sources", []),
                    start=1
                ):

                    print(
                        f"\n[{index}] "
                        f"{source['title']}"
                    )

                    print("Page:", source["page"])

                    print("URL:", source["pdf_url"])

                print("\nSYSTEM PERFORMANCE")

                print(
                    "Selected route:",
                    result.get("requested_route")
                )

                print(
                    "Effective route:",
                    result.get("route")
                )

                print(
                    "Workflow trace:",
                    " -> ".join(
                        result.get("trace", [])
                    )
                )

                print(
                    "Retrieval:",
                    round(
                        result.get(
                            "retrieval_time",
                            0
                        ),
                        3
                    )
                )

                print(
                    "Generation:",
                    round(
                        result.get(
                            "generation_time",
                            0
                        ),
                        3
                    )
                )

                print(
                    "Total:",
                    round(
                        result["total_time"],
                        3
                    )
                )

                print(
                    "Citation validation:",
                    result.get(
                        "citation_validation"
                    )
                )

                if result.get("retrieval_error"):

                    print(
                        "Retrieval error:",
                        result["retrieval_error"]
                    )

            except Exception as error:

                print("Workflow failed:", error)

    finally:

        workflow.close()


if __name__ == "__main__":

    main()
