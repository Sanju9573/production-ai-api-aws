"""LLM backend. Uses OpenAI when OPENAI_API_KEY is set; otherwise a deterministic echo
backend so the API (and CI) run without secrets."""
import os

SYSTEM = "You are a helpful assistant. Use the provided document excerpts when relevant."


def generate(history: list[dict], doc_snippets: list[str]) -> str:
    backend = os.getenv("LLM_BACKEND") or ("openai" if os.getenv("OPENAI_API_KEY") else "echo")
    if backend == "echo":
        last = history[-1]["content"] if history else ""
        return f"[echo] {last}"
    from openai import OpenAI

    context = "\n\n".join(doc_snippets)
    messages = [{"role": "system", "content": SYSTEM + (f"\n\nDocuments:\n{context}" if context else "")}]
    messages += history
    resp = OpenAI().chat.completions.create(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                                            messages=messages, timeout=30)
    return resp.choices[0].message.content
