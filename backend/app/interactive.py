import re
from pathlib import Path


def parse_claim_receipt(filename: str, content_type: str, content: bytes) -> dict:
    suffix = Path(filename).suffix.lower()
    is_text = content_type.startswith("text/") or suffix in {".txt", ".csv", ".json"}
    text = content.decode("utf-8", errors="ignore") if is_text else ""
    normalized = re.sub(r"\s+", " ", text)

    def number(pattern: str):
        match = re.search(pattern, normalized, flags=re.IGNORECASE)
        return float(match.group(1).replace(",", "")) if match else None

    extracted = {
        "age": number(r"(?:driver\s*)?age\s*[:#-]?\s*(\d{2})"),
        "deductible": number(r"deductible\s*[:#-]?\s*\$?([\d,]+)"),
        "amount": number(r"(?:total|claim|repair)\s*(?:amount|cost)?\s*[:$#-]?\s*\$?([\d,]+(?:\.\d{2})?)"),
        "policy": "All Perils" if re.search(r"all\s*perils", normalized, re.I) else "Collision" if re.search(r"collision", normalized, re.I) else "Liability" if re.search(r"liability", normalized, re.I) else None,
        "fault": "Third Party" if re.search(r"third\s*party", normalized, re.I) else "Policy Holder" if re.search(r"policy\s*holder|at[-\s]?fault", normalized, re.I) else None,
    }
    return {
        "filename": filename,
        "content_type": content_type,
        "size_bytes": len(content),
        "processed_as": "structured text" if is_text else "document preview",
        "extracted": extracted,
        "requires_confirmation": True,
        "notice": "Images and PDFs require a human to confirm the fields in this MVP; no OCR claim is made.",
    }
