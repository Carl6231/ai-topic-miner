"""Build the citation-compliant manuscript from the contract-gated Phase 4 draft.

This script performs only deterministic citation transformation:
author-year markers with verified citation keys become Vancouver numbers in
order of first appearance, and the reference list is rendered from the locked
CSL-JSON corpus. It does not alter scientific prose or analysis results.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DRAFT = (
    ROOT
    / "reports/ars_pipeline/stage2_writing/phase4_drafting/manuscript_v1.md"
)
CSL = (
    ROOT
    / "reports/ars_pipeline/stage2_writing/reference_corpus/references.csl.json"
)
OFFICIAL_CSL = (
    ROOT
    / "reports/ars_pipeline/stage2_writing/reference_corpus/"
    "official_web_sources.csl.json"
)
OUTPUT = (
    ROOT
    / "reports/ars_pipeline/stage2_writing/phase5_citations/"
    "manuscript_citation_compliant.md"
)
INDEX = (
    ROOT
    / "reports/ars_pipeline/stage2_writing/phase5_citations/"
    "vancouver_citation_index.json"
)


MARKER = re.compile(
    r"\((?P<visible>[^()\n]+)\)"
    r"<!--ref:(?P<key>[^>]+)-->"
    r"<!--anchor:(?P<anchor>[^>]+)-->"
)

TITLE_OVERRIDES = {
    "pmid33546363": (
        "A systematic review and appraisal of epidemiological studies on "
        "household fuel use and its health effects using Demographic and "
        "Health Surveys"
    ),
    "pmid32797105": (
        "Effects of indoor pollution on acute respiratory infections among "
        "under-five children in India: evidence from a nationally "
        "representative population-based study"
    ),
    "pmid35682268": (
        "Household microenvironment and under-fives health outcomes in "
        "Uganda: focusing on multidimensional energy poverty and women "
        "empowerment indices"
    ),
    "pmid34985305": (
        "Biodigester cookstove interventions and child diarrhea in semirural "
        "Nepal: a causal analysis of daily observations"
    ),
}


def initials(given: str) -> str:
    return "".join(
        part[0]
        for part in re.findall(r"[^\W\d_]+", given, flags=re.UNICODE)
    )


def author_text(entry: dict) -> str:
    authors = entry.get("author", [])
    rendered: list[str] = []
    for author in authors[:6]:
        if "literal" in author:
            rendered.append(author["literal"])
        else:
            rendered.append(
                f"{author.get('family', '').strip()} "
                f"{initials(author.get('given', ''))}".strip()
            )
    if len(authors) > 6:
        rendered.append("et al")
    return ", ".join(rendered)


def year(entry: dict) -> int:
    return int(entry["issued"]["date-parts"][0][0])


def journal_reference(number: int, entry: dict) -> str:
    journal = entry.get("container-title-short") or entry.get("container-title", "")
    volume = entry.get("volume", "")
    issue = entry.get("issue", "")
    pages = str(entry.get("page", "")).split(";")[0].strip().replace("-", "–")
    locator = volume
    if issue:
        locator += f"({issue})"
    if pages:
        locator += f":{pages}"
    doi = entry.get("DOI", "")
    suffix = f" doi:{doi}" if doi else ""
    title = TITLE_OVERRIDES.get(entry["id"], entry["title"]).rstrip(".")
    return (
        f"{number}. {author_text(entry)}. {title}. "
        f"{journal}. {year(entry)};{locator}.{suffix}"
    )


def webpage_reference(number: int, entry: dict) -> str:
    return (
        f"{number}. {author_text(entry)}. {entry['title']} [Internet]. "
        f"[cited 2026 Jul 25]. Available from: {entry['URL']}"
    )


def main() -> None:
    source = DRAFT.read_text(encoding="utf-8")
    body = source.split("## Draft Body", 1)[1].split("## Dimension Scores", 1)[0]
    entries = json.loads(CSL.read_text()) + json.loads(OFFICIAL_CSL.read_text())
    corpus = {entry["id"]: entry for entry in entries}

    order: list[str] = []
    anchors: dict[str, list[str]] = {}

    def replace(match: re.Match[str]) -> str:
        key = match.group("key")
        if key not in corpus:
            raise KeyError(f"Citation key is absent from corpus: {key}")
        if key not in order:
            order.append(key)
        anchors.setdefault(key, []).append(match.group("anchor"))
        return f"[{order.index(key) + 1}]"

    transformed = MARKER.sub(replace, body)
    while re.search(r"\[([\d,]+)\]\s+\[(\d+)\]", transformed):
        transformed = re.sub(
            r"\[([\d,]+)\]\s+\[(\d+)\]",
            lambda match: f"[{match.group(1)},{match.group(2)}]",
            transformed,
        )
    remaining_refs = re.findall(r"<!--ref:([^>]+)-->", transformed)
    remaining_anchors = re.findall(r"<!--anchor:([^>]+)-->", transformed)
    if remaining_refs or remaining_anchors:
        raise ValueError(
            "Unconverted citation markers remain: "
            f"refs={remaining_refs}, anchors={remaining_anchors}"
        )

    transformed = re.sub(
        r"### References\n\n"
        r"\[Vancouver reference list.*?\]\n",
        "### References\n\n",
        transformed,
        flags=re.DOTALL,
    )
    references = []
    for number, key in enumerate(order, start=1):
        entry = corpus[key]
        if entry["type"] == "webpage":
            references.append(webpage_reference(number, entry))
        else:
            references.append(journal_reference(number, entry))

    protected = ""
    protected_match = re.search(r"\n(<!--protected-hedges:.*?-->)\s*$", transformed)
    if protected_match:
        protected = protected_match.group(1)
        transformed = transformed[: protected_match.start()].rstrip()

    transformed = (
        transformed.rstrip()
        + "\n\n"
        + "\n\n".join(references)
        + ("\n\n" + protected if protected else "")
        + "\n"
    )

    OUTPUT.write_text(transformed, encoding="utf-8")
    INDEX.write_text(
        json.dumps(
            {
                "style": "Vancouver",
                "in_text_form": "bracketed numbers in order of first appearance",
                "citation_count": len(MARKER.findall(body)),
                "unique_reference_count": len(order),
                "order": [
                    {
                        "number": index,
                        "citation_key": key,
                        "anchors": anchors[key],
                    }
                    for index, key in enumerate(order, start=1)
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
