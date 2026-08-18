"""
Loads the fine-tuned flan-t5-small generator once (lru_cache) and produces
grounded, cited answers from retrieved chunks. This is the RAG demo's
"mini language model" -- fine-tuned locally by
app/ml/training/train_rag_generator.py, no hosted LLM API involved.
"""

from __future__ import annotations

from functools import lru_cache

from app.config import get_settings

SYSTEM_PREFIX = (
    "Answer the healthcare question using ONLY the numbered source excerpts below. "
    "Cite sources inline like [1]. If the excerpts do not answer the question, say the "
    "references do not cover it."
)


def format_input(question: str, context: list[dict]) -> str:
    blocks = [f"[{i + 1}] ({c['source']}) {c['text']}" for i, c in enumerate(context)]
    return f"{SYSTEM_PREFIX}\n\nSources:\n" + "\n".join(blocks) + f"\n\nQuestion: {question}"


@lru_cache(maxsize=1)
def _load():
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    settings = get_settings()
    tokenizer = AutoTokenizer.from_pretrained(settings.rag_generator_dir)
    model = AutoModelForSeq2SeqLM.from_pretrained(settings.rag_generator_dir)
    model.eval()
    return tokenizer, model


def generate(question: str, context: list[dict]) -> str:
    import torch

    tokenizer, model = _load()
    input_text = format_input(question, context)
    inputs = tokenizer(input_text, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        generated = model.generate(**inputs, max_new_tokens=160, num_beams=4)
    return tokenizer.decode(generated[0], skip_special_tokens=True)
