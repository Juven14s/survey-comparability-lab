from __future__ import annotations

import argparse
import hashlib
import itertools
import re
import shutil
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import urlopen

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from survey_guard.data import dump_pairs  # noqa: E402
from survey_guard.rules import mechanical_assessments, parse_response_options  # noqa: E402
from survey_guard.schemas import (  # noqa: E402
    Dimension,
    DimensionAssessment,
    Evidence,
    Pair,
    Question,
    ResponseOption,
    Verdict,
)


WORKBOOK = ROOT / "data" / "raw" / "infra4nextgen-variable-database.xlsx"
OUTPUT = ROOT / "data" / "processed" / "pairs.jsonl"
EXPECTED_SHA256 = "f163599f10c4e538f1ff0de3da7703d3e252c2c3405ee9a4a03c246102bc6e3b"
WORKBOOK_URL = (
    "https://infra4nextgen.com/harmonisationgateway/vd/"
    "Infra4NextGen%20Variable%20Database.xlsx"
)

# One cross-programme pair per I4NG label, plus nine deliberately difficult
# alternatives. Candidate numbers are deterministic in workbook label/row order.
EXTRA_CANDIDATE_NUMBERS = {5, 6, 10, 13, 19, 22, 25, 45, 57}

TEST_LABELS = {
    "Climate Change Cause",
    "Energy Prices",
    "Ethical Product Purchase",
    "Global Warming Perception",
    "Most Important Environmental Problem",
    "Personal Responsibility for Climate Change",
    "Science Will Solve Environmental Problems",
    "Water Pollution Worries",
}

CONCEPT_DIFFERENCES = {
    "Energy Prices": "One item measures worry about affordability for people; the other rates how serious the price level is as a problem.",
    "Ethical Product Purchase": "One item records purchase behaviour in the last 12 months; the other asks how important such choices are to good citizenship.",
    "Importance of Environmental Protection": "The source items mix issue-selection tasks with agreement about environmental priority, which are different constructs.",
    "Most Important Environmental Problem": "Selecting four important issues is not the same response task as selecting the single most important problem.",
    "Science Will Solve Environmental Problems": "One proposition concerns reliance on science; the other adds the condition that little lifestyle change will be needed.",
    "Support for Ecology Movement": "Support for a named ecology movement and support for nature-protection associations overlap but do not name exactly the same object.",
}

IDENTICAL_PERIOD_LABELS = {
    "Climate Change Thought",
    "Energy Efficient Appliance Purchase",
    "Energy Reduction Practices",
}

IDENTICAL_POPULATION_LABELS = {
    "Air Pollution Complaints",
    "Energy Prices",
    "Importance of Environmental Protection",
    "Water Quality Complaints",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_workbook(path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as temporary:
        candidate = Path(temporary.name)
    try:
        try:
            with urlopen(WORKBOOK_URL, timeout=45) as response, candidate.open("wb") as handle:
                shutil.copyfileobj(response, handle)
        except URLError as exc:
            raise ValueError(
                f"Download failed ({exc.reason}). Save the official workbook to {path}."
            ) from exc
        actual = sha256(candidate)
        if actual != EXPECTED_SHA256:
            raise ValueError(
                f"The official workbook has changed (SHA-256 {actual}). "
                "Review the new edition before rebuilding the pilot corpus."
            )
        candidate.replace(path)
    finally:
        candidate.unlink(missing_ok=True)


def hyperlink_url(formula: object) -> str | None:
    if not isinstance(formula, str):
        return None
    match = re.search(r'HYPERLINK\("([^"]+)"', formula, flags=re.IGNORECASE)
    return match.group(1) if match else None


def stable_id(*parts: object, prefix: str) -> str:
    material = "\x1f".join(str(part or "").strip() for part in parts)
    return f"{prefix}_{hashlib.sha1(material.encode('utf-8')).hexdigest()[:12]}"


def short_quote(text: str, limit: int = 220) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    return normalized if len(normalized) <= limit else normalized[: limit - 1].rstrip() + "…"


def load_questions() -> list[Question]:
    if not WORKBOOK.exists():
        raise FileNotFoundError(
            f"Missing {WORKBOOK}. Run this script with --download or obtain it from {WORKBOOK_URL}"
        )
    actual_hash = sha256(WORKBOOK)
    if actual_hash != EXPECTED_SHA256:
        print(
            f"Warning: workbook SHA-256 changed ({actual_hash}); rebuilding from the new public version.",
            file=sys.stderr,
        )

    formula_book = openpyxl.load_workbook(WORKBOOK, data_only=False, read_only=False)
    value_book = openpyxl.load_workbook(WORKBOOK, data_only=True, read_only=False)

    link_sheet = formula_book["Download Links"]
    source_urls: dict[str, str] = {}
    for row in range(2, link_sheet.max_row + 1):
        reference = link_sheet.cell(row, 1).value
        url = hyperlink_url(link_sheet.cell(row, 3).value)
        if reference and url:
            source_urls[str(reference).strip()] = url

    sheet = value_book["Variable Database"]
    headers = [str(cell.value) for cell in sheet[1]]
    questions: list[Question] = []
    for values in sheet.iter_rows(min_row=2, values_only=True):
        record = dict(zip(headers, values, strict=True))
        if record.get("Pillar") != "Green":
            continue
        doi_field = str(record.get("DOI_Links") or "").partition(":")[2].strip()
        reference_match = re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+", doi_field)
        doi_reference = reference_match.group(0) if reference_match else doi_field
        source_url = source_urls.get(
            doi_reference,
            "https://infra4nextgen.com/harmonisationgateway/db_green.html",
        )
        raw_responses = str(record.get("Response_Categories") or "").strip()
        responses = [
            ResponseOption(code=code, label=label)
            for code, label in parse_response_options(raw_responses)
        ]
        identity = (
            record.get("Label"),
            record.get("Survey_Programme"),
            record.get("Repeated_Years_Wave"),
            record.get("Item_Name_Source"),
            record.get("Question_Text"),
        )
        questions.append(
            Question(
                id=stable_id(*identity, prefix="q"),
                concept=str(record.get("Concept") or ""),
                label=str(record.get("Label") or ""),
                survey_programme=str(record.get("Survey_Programme") or ""),
                year=str(record.get("Repeated_Years_Wave") or record.get("Year") or ""),
                item_name_source=(
                    str(record["Item_Name_Source"])
                    if record.get("Item_Name_Source") is not None
                    else None
                ),
                text=str(record.get("Question_Text") or "").strip(),
                responses_raw=raw_responses,
                responses=responses,
                source_url=source_url,
            )
        )
    return questions


def candidate_pairs(questions: list[Question]) -> list[tuple[Question, Question]]:
    grouped: dict[str, list[Question]] = {}
    for question in questions:
        grouped.setdefault(question.label, []).append(question)
    candidates: list[tuple[Question, Question]] = []
    for label in sorted(grouped):
        for a, b in itertools.combinations(grouped[label], 2):
            if a.survey_programme != b.survey_programme:
                candidates.append((a, b))
    return candidates


def semantic_gold(a: Question, b: Question) -> list[DimensionAssessment]:
    if a.label in CONCEPT_DIFFERENCES:
        concept_verdict = Verdict.different
        concept_explanation = CONCEPT_DIFFERENCES[a.label]
    else:
        concept_verdict = Verdict.identical
        concept_explanation = (
            f"Both instruments operationalise ‘{a.label}’; no construct-level mismatch "
            "was identified in this first-pass annotation."
        )

    if a.label in IDENTICAL_POPULATION_LABELS:
        population_verdict = Verdict.identical
        population_explanation = "Both wordings name the same geographic or social referent."
    else:
        population_verdict = Verdict.indeterminate
        population_explanation = (
            "The item wording does not state enough sampling-population information for a safe comparison."
        )

    if a.label in IDENTICAL_PERIOD_LABELS:
        period_verdict = Verdict.identical
        period_explanation = "Both wordings use the same explicit temporal or hypothetical frame."
    else:
        period_verdict = Verdict.indeterminate
        period_explanation = (
            "At least one wording lacks an explicit reference period; the annotation therefore abstains."
        )

    evidence = [
        Evidence(side="a", quote=short_quote(a.text)),
        Evidence(side="b", quote=short_quote(b.text)),
    ]
    return [
        DimensionAssessment(
            dimension=Dimension.concept,
            verdict=concept_verdict,
            explanation=concept_explanation,
            evidence=evidence,
            provenance="gold",
        ),
        DimensionAssessment(
            dimension=Dimension.population,
            verdict=population_verdict,
            explanation=population_explanation,
            evidence=evidence,
            provenance="gold",
        ),
        DimensionAssessment(
            dimension=Dimension.reference_period,
            verdict=period_verdict,
            explanation=period_explanation,
            evidence=evidence,
            provenance="gold",
        ),
    ]


def build_pairs() -> list[Pair]:
    candidates = candidate_pairs(load_questions())
    first_per_label: set[str] = set()
    selected: list[tuple[int, Question, Question]] = []
    for number, (a, b) in enumerate(candidates, start=1):
        if a.label not in first_per_label or number in EXTRA_CANDIDATE_NUMBERS:
            selected.append((number, a, b))
            first_per_label.add(a.label)

    if len(selected) != 50:
        raise ValueError(f"Selection policy yielded {len(selected)} pairs instead of 50")

    pairs: list[Pair] = []
    for candidate_number, a, b in selected:
        mechanical = []
        for assessment in mechanical_assessments(a, b):
            mechanical.append(
                assessment.model_copy(update={"provenance": "gold"})
            )
        pair_id = stable_id(a.id, b.id, prefix="pair")
        pairs.append(
            Pair(
                id=pair_id,
                label=a.label,
                split="test" if a.label in TEST_LABELS else "development",
                question_a=a,
                question_b=b,
                gold=semantic_gold(a, b) + mechanical,
            )
        )
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild the Make it Green pilot corpus.")
    parser.add_argument("--download", action="store_true", help="Download the official workbook if missing.")
    args = parser.parse_args()
    if args.download:
        try:
            download_workbook(WORKBOOK)
        except ValueError as exc:
            parser.error(str(exc))
    built = build_pairs()
    dump_pairs(built, OUTPUT)
    test_count = sum(pair.split == "test" for pair in built)
    print(f"Wrote {len(built)} pairs to {OUTPUT} ({test_count} test).")

