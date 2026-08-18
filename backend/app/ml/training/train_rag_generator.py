"""
Fine-tunes a small pretrained seq2seq model (flan-t5-small, ~77M params)
to generate grounded, cited answers from retrieved healthcare reference
excerpts. This is the RAG demo's "mini language model" -- no hosted LLM
API is called anywhere in this pipeline.

Usage:
    backend/.venv/Scripts/python -m app.ml.training.build_rag_dataset
    backend/.venv/Scripts/python -m app.ml.training.train_rag_generator

Produces a self-contained checkpoint (weights + tokenizer) in
app/ml/checkpoints/rag/generator/, so no HuggingFace download is needed
at deploy/serve time.
"""

from __future__ import annotations

import json
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

BASE_MODEL = "google/flan-t5-small"
PAIRS_PATH = Path(__file__).resolve().parents[2] / "ml" / "checkpoints" / "rag" / "finetune_pairs.json"
OUTPUT_DIR = Path(__file__).resolve().parents[2] / "ml" / "checkpoints" / "rag" / "generator"

SYSTEM_PREFIX = (
    "Answer the healthcare question using ONLY the numbered source excerpts below. "
    "Cite sources inline like [1]. If the excerpts do not answer the question, say the "
    "references do not cover it."
)
RANDOM_STATE = 42


def format_input(question: str, context: list[dict]) -> str:
    blocks = [f"[{i + 1}] ({c['title']}) {c['excerpt']}" for i, c in enumerate(context)]
    return f"{SYSTEM_PREFIX}\n\nSources:\n" + "\n".join(blocks) + f"\n\nQuestion: {question}"


class PairsDataset(Dataset):
    def __init__(self, pairs, tokenizer, max_input=512, max_target=160):
        self.examples = []
        for pair in pairs:
            input_text = format_input(pair["question"], pair["context"])
            enc = tokenizer(input_text, truncation=True, max_length=max_input, padding="max_length", return_tensors="pt")
            target = tokenizer(pair["answer"], truncation=True, max_length=max_target, padding="max_length", return_tensors="pt")
            labels = target["input_ids"].squeeze(0).clone()
            labels[labels == tokenizer.pad_token_id] = -100
            self.examples.append({
                "input_ids": enc["input_ids"].squeeze(0),
                "attention_mask": enc["attention_mask"].squeeze(0),
                "labels": labels,
            })

    def __len__(self):
        return len(self.examples)

    def __getitem__(self, idx):
        return self.examples[idx]


def main():
    torch.manual_seed(RANDOM_STATE)
    pairs = json.loads(PAIRS_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(pairs)} fine-tuning pairs")

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSeq2SeqLM.from_pretrained(BASE_MODEL)

    dataset = PairsDataset(pairs, tokenizer)
    loader = DataLoader(dataset, batch_size=4, shuffle=True)

    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
    model.train()

    epochs = 30
    for epoch in range(epochs):
        total_loss = 0.0
        for batch in loader:
            optimizer.zero_grad()
            out = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"], labels=batch["labels"])
            out.loss.backward()
            optimizer.step()
            total_loss += out.loss.item()
        print(f"epoch {epoch + 1}/{epochs}  loss={total_loss / len(loader):.4f}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)
    print(f"Saved fine-tuned generator to {OUTPUT_DIR}")

    print("\nSpot checks:")
    model.eval()
    for sample in pairs[:3]:
        input_text = format_input(sample["question"], sample["context"])
        inputs = tokenizer(input_text, return_tensors="pt", truncation=True, max_length=512)
        with torch.no_grad():
            generated = model.generate(**inputs, max_new_tokens=160, num_beams=4)
        print("Q:", sample["question"])
        print("Generated:", tokenizer.decode(generated[0], skip_special_tokens=True))
        print("Reference:", sample["answer"])
        print()


if __name__ == "__main__":
    main()
