"""Build the unlabelled CRONOS-3 holdout from the public source questionnaires."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://stessrelpubprodwe.blob.core.windows.net/data/cronos3"
SNAPSHOTS = {
    1: (range(8, 14), "a8b07a4926258ff9eb83e6836007ee8259e57934a7bdbff6b0c5b97f5330e977"),
    2: (range(2, 8), "baef6003a47539f121c7286e7c5dbe794e02c73a892a973b18f69eea06ac4c19"),
    4: (range(19, 27), "3b0d5afbd39533eb859ec95685298d6385c11621897afc36d07ad4ec7d4841d5"),
    5: (range(22, 32), "19dd4da3378514b68c0cc27d0edee0a0d5e3fa0649e0c80352ff7c83a4ebdec9"),
}
CASES = [
    ("responsabilite-et-confiance", "w1gq10", "w2gq13"),
    ("responsabilite-et-confiance", "w1gq11", "w2gq14"),
    ("responsabilite-et-confiance", "w1gq10", "w4gq4"),
    ("responsabilite-et-confiance", "w1gq11", "w4gq5"),
    ("responsabilite-et-confiance", "w2gq12", "w4gq3"),
    ("responsabilite-et-confiance", "w1gq10", "w4gq1"),
    ("generations", "w4gq2", "w5gq11"),
    ("equite-des-politiques", "w4gq7", "w5gq12_B"),
    ("equite-des-politiques", "w4gq8", "w5gq13_A"),
    ("equite-des-politiques", "w4gq9", "w5gq16_B"),
    ("impacts-climatiques", "w1gq4", "w5gq9"),
    ("impacts-climatiques", "w1gq4", "w5gq10"),
    ("impacts-climatiques", "w1gq4", "w5gq7"),
    ("jugements-sur-une-meme-politique", "w4gq10_A", "w5gq12_A"),
    ("jugements-sur-une-meme-politique", "w4gq11_B", "w5gq13_B"),
    ("jugements-sur-une-meme-politique", "w4gq12_A", "w5gq14_A"),
    ("jugements-sur-une-meme-politique", "w4gq13_B", "w5gq15_B"),
    ("jugements-sur-une-meme-politique", "w4gq14_A", "w5gq16_A"),
    ("jugements-sur-une-meme-politique", "w4gq15_A", "w5gq17_A"),
    ("jugements-sur-une-meme-politique", "w4gq16_A", "w5gq18_A"),
]
ITEM = re.compile(r"^(w[1245]gq\d+(?:_[AB])?)[ \t]+", re.MULTILINE)
OPTION = re.compile(r"^(?:o|•)\s+(.+?)\s+\((\d+)\)(?:\s|$)")
NOTES = re.compile(r"^(?:source\s*:|translation note\s*:|programming note\s*:|or$)", re.I)


def normalized(text: str) -> str:
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def source_items(source_dir: Path) -> dict[str, dict]:
    wanted = {code for _, left, right in CASES for code in (left, right)}
    questions = {}
    for wave, (pages, digest) in SNAPSHOTS.items():
        filename = f"CRONOS3_w{wave}_questionnaires.pdf"
        path = source_dir / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source checksum mismatch: {path}")
        reader = PdfReader(path)
        parts = []
        offsets = []
        for page in pages:
            extracted = unicodedata.normalize("NFKC", reader.pages[page - 1].extract_text())
            lines = [line.strip() for line in extracted.splitlines()]
            lines = [
                line for line in lines
                if line != str(page) and "Source Questionnaire" not in line
            ]
            offsets.append(sum(len(part) + 1 for part in parts))
            parts.append("\n".join(lines))
        full_text = "\n".join(parts)
        matches = list(ITEM.finditer(full_text))
        for index, match in enumerate(matches):
            code = match[1]
            if code not in wanted:
                continue
            end = matches[index + 1].start() if index + 1 < len(matches) else len(full_text)
            lead = []
            responses = []
            for line in full_text[match.end():end].splitlines():
                if NOTES.match(line):
                    break
                option = OPTION.match(line)
                if option:
                    responses.append({"code": option[2], "label": option[1].strip()})
                elif not responses and line:
                    lead.append(line)
            expected = 11 if code in {
                "w1gq10", "w1gq11", "w2gq12", "w2gq13", "w2gq14", "w4gq1", "w4gq2",
            } else {"w1gq4": 7, "w5gq7": 6, "w5gq9": 6, "w5gq11": 6}.get(code, 5)
            start = 0 if expected == 11 else 1
            if code in questions or [int(item["code"]) for item in responses] != list(
                range(start, start + expected)
            ) or not lead:
                raise ValueError(f"Ambiguous or incomplete extraction: {code}")
            page = pages[sum(offset <= match.start() for offset in offsets) - 1]
            questions[code] = {
                "id": f"cronos3_{code}",
                "concept": "Make it Green",
                "label": code,
                "survey_programme": "CRONOS-3",
                "year": "2024 (Wave 1)" if wave == 1 else "2024 (Wave 2)" if wave == 2 else f"2025 (Wave {wave})",
                "item_name_source": code,
                "text": " ".join(lead).replace("cycle-to- work", "cycle-to-work"),
                "responses_raw": "\n".join(f"({item['code']}) = {item['label']}" for item in responses),
                "responses": responses,
                "source_url": f"{SOURCE}/{filename}#page={page}",
            }
    if questions.keys() != wanted:
        raise ValueError(f"Missing source questions: {sorted(wanted - questions.keys())}")
    return questions


def prepare(source_dir: Path, pilot_path: Path, output: Path) -> None:
    questions = source_items(source_dir)
    pilot = [json.loads(line) for line in pilot_path.read_text(encoding="utf-8").splitlines()]
    old_texts = {normalized(row[side]["text"]) for row in pilot for side in ("question_a", "question_b")}
    overlap = [item["id"] for item in questions.values() if normalized(item["text"]) in old_texts]
    if overlap:
        raise ValueError(f"Exact question overlap with pilot: {overlap}")
    random_order = random.Random(20261129)
    pairs = []
    for number, (group, left, right) in enumerate(CASES, 1):
        if left[1] == right[1]:
            raise ValueError(f"Same-wave pair: {left}, {right}")
        a, b = (left, right) if random_order.choice([False, True]) else (right, left)
        pairs.append({
            "id": f"CR-{number:02d}", "group": group,
            "question_a": questions[a], "question_b": questions[b],
        })
    random_order.shuffle(pairs)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(json.dumps(pair, ensure_ascii=False) + "\n" for pair in pairs),
        encoding="utf-8",
        newline="\n",
    )
    print(f"{len(pairs)} pairs, {len(questions)} unique questions, zero exact pilot duplicates.")
    print(f"SHA256 {hashlib.sha256(output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=ROOT / ".cache/holdout-sources")
    parser.add_argument("--output", type=Path, default=ROOT / "data/holdout/pairs.jsonl")
    args = parser.parse_args()
    prepare(args.source_dir, ROOT / "data/processed/pairs.jsonl", args.output)
