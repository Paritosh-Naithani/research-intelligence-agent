
import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq
from google import genai

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env", override=True)


def generate_with_groq(prompt):

    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing from .env")

    client = Groq(api_key=api_key)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2,
        max_completion_tokens=4096
    )

    return response.choices[0].message.content


def generate_with_gemini(prompt):

    client = genai.Client(
        api_key=os.getenv("GEMINI_API_KEY")
    )

    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL"),
        contents=prompt
    )

    return response.text


def generate_answer(prompt):

    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()

    print(f"LLM Provider: {provider}")

    if provider == "groq":
        return generate_with_groq(prompt)

    elif provider == "gemini":
        return generate_with_gemini(prompt)

    else:
        raise ValueError(f"Unknown provider: {provider}")


if __name__ == "__main__":

    print("Testing LLM integration...")

    answer = generate_answer(
        "Explain gradient descent in three sentences."
    )

    print(answer)
