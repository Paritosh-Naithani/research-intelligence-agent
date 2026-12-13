from pathlib import Path

from agent_workflow import ResearchWorkflow


BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "evaluation"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def main():

    workflow = ResearchWorkflow()

    try:

        mermaid = (
            workflow.workflow
            .get_graph()
            .draw_mermaid()
        )

        print(mermaid)

        output_path = (
            OUTPUT_DIR
            / "agent_workflow.mmd"
        )

        output_path.write_text(
            mermaid,
            encoding="utf-8"
        )

        print(
            "\nWorkflow saved to:",
            output_path
        )

    finally:

        workflow.close()


if __name__ == "__main__":

    main()