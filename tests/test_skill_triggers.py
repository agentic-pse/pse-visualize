from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "plugin/skills"
EVALS_PATH = Path(__file__).with_name("skill_trigger_evals.json")

SKILL_MAX_BYTES = 12_000
MIN_HIT_AT_1 = 0.70
MIN_HIT_AT_3 = 0.90

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "into",
    "is", "it", "of", "on", "or", "our", "that", "the", "their", "these", "this",
    "to", "with", "when", "use", "using", "we", "you", "your", "i", "my",
}
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        if raw in STOPWORDS or len(raw) <= 1:
            continue
        # Light plural normalization without external stemming libraries.
        if len(raw) > 4 and raw.endswith("ies"):
            tok = raw[:-3] + "y"
        elif len(raw) > 4 and raw.endswith("s") and not raw.endswith("ss"):
            tok = raw[:-1]
        else:
            tok = raw
        tokens.append(tok)
    return tokens


def load_skill_corpus() -> dict[str, dict[str, object]]:
    corpus: dict[str, dict[str, object]] = {}
    for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        raw = skill_md.read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(raw.split("---", 2)[1])
        name = frontmatter["name"]
        description = frontmatter["description"]
        # Keep the exact raw frontmatter name + description so scoring tests what hosts see.
        doc_tokens = tokenize(f"{name} {description}")
        corpus[name] = {
            "path": skill_md,
            "bytes": skill_md.stat().st_size,
            "description": description,
            "tokens": doc_tokens,
        }
    return corpus


class BM25Index:
    """Zero-dependency pure-Python Okapi BM25 scorer over skill frontmatters."""

    def __init__(self, documents: dict[str, list[str]], *, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_names = sorted(documents)
        self.doc_freqs: dict[str, Counter[str]] = {name: Counter(documents[name]) for name in self.doc_names}
        self.doc_lens: dict[str, int] = {name: len(documents[name]) for name in self.doc_names}
        self.avg_dl = sum(self.doc_lens.values()) / max(1, len(self.doc_names))
        self.n_docs = len(self.doc_names)
        df: Counter[str] = Counter()
        for counts in self.doc_freqs.values():
            for term in counts:
                df[term] += 1
        self.idf: dict[str, float] = {
            term: math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def rank(self, query: str) -> list[tuple[str, float]]:
        q_tokens = tokenize(query)
        scores: list[tuple[str, float]] = []
        for name in self.doc_names:
            dl = self.doc_lens[name]
            tf_map = self.doc_freqs[name]
            score = 0.0
            for term in q_tokens:
                tf = tf_map.get(term, 0)
                if not tf:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = tf + self.k1 * (1.0 - self.b + self.b * dl / self.avg_dl)
                score += idf * (tf * (self.k1 + 1.0)) / denom
            scores.append((name, score))
        scores.sort(key=lambda item: (-item[1], item[0]))
        return scores


def evaluate_trigger_routing() -> dict[str, object]:
    corpus = load_skill_corpus()
    evals = json.loads(EVALS_PATH.read_text(encoding="utf-8"))["skills"]
    index = BM25Index({name: meta["tokens"] for name, meta in corpus.items()})

    pos_total = 0
    hit1 = 0
    hit3 = 0
    misses_top3: list[tuple[str, str, list[str]]] = []

    neg_total = 0
    false_triggers: list[tuple[str, str, str]] = []

    for skill, case in sorted(evals.items()):
        for prompt in case["positives"]:
            pos_total += 1
            ranked = [name for name, _ in index.rank(prompt)]
            if ranked[0] == skill:
                hit1 += 1
            if skill in ranked[:3]:
                hit3 += 1
            else:
                misses_top3.append((skill, prompt, ranked[:3]))

        for neg in case["near_miss_negatives"]:
            neg_total += 1
            prompt = neg["prompt"]
            ranked = index.rank(prompt)
            top_skill = ranked[0][0]
            # A near miss must reach its intended neighbor when that neighbor is in this plugin's corpus.
            if top_skill == skill or (neg["expected_skill"] in corpus and top_skill != neg["expected_skill"]):
                false_triggers.append((skill, prompt, top_skill))

    return {
        "positive_total": pos_total,
        "hit_at_1": hit1 / max(1, pos_total),
        "hit_at_3": hit3 / max(1, pos_total),
        "hit_at_1_count": hit1,
        "hit_at_3_count": hit3,
        "misses_top3": misses_top3,
        "negative_total": neg_total,
        "false_triggers": false_triggers,
        "max_skill_bytes": max(meta["bytes"] for meta in corpus.values()),
        "skill_bytes": {name: meta["bytes"] for name, meta in corpus.items()},
    }


class SkillTriggerAndBudgetTests(unittest.TestCase):
    def test_every_skill_respects_byte_budget_and_description_cap(self) -> None:
        corpus = load_skill_corpus()
        packs = json.loads((ROOT / "plugin/packs.json").read_text(encoding="utf-8"))["packs"]
        expected = {skill for pack in packs.values() for skill in pack["skills"]}
        self.assertEqual(expected, set(corpus))
        for name, meta in sorted(corpus.items()):
            with self.subTest(skill=name):
                self.assertLessEqual(
                    meta["bytes"],
                    SKILL_MAX_BYTES,
                    f"{name}/SKILL.md is {meta['bytes']} bytes (cap {SKILL_MAX_BYTES})",
                )
                self.assertLessEqual(len(meta["description"]), 300)

    def test_eval_dataset_covers_every_skill(self) -> None:
        corpus = load_skill_corpus()
        evals = json.loads(EVALS_PATH.read_text(encoding="utf-8"))["skills"]
        self.assertEqual(set(corpus), set(evals))
        for name, case in evals.items():
            with self.subTest(skill=name):
                self.assertGreaterEqual(len(case["positives"]), 2)
                self.assertGreaterEqual(len(case["near_miss_negatives"]), 1)

    def test_offline_bm25_routing_accuracy_and_near_miss_rejection(self) -> None:
        metrics = evaluate_trigger_routing()
        self.assertGreaterEqual(
            metrics["hit_at_1"],
            MIN_HIT_AT_1,
            f"BM25 hit@1 {metrics['hit_at_1']:.3f} < {MIN_HIT_AT_1}; misses@3={metrics['misses_top3']}",
        )
        self.assertGreaterEqual(
            metrics["hit_at_3"],
            MIN_HIT_AT_3,
            f"BM25 hit@3 {metrics['hit_at_3']:.3f} < {MIN_HIT_AT_3}; misses@3={metrics['misses_top3']}",
        )
        self.assertEqual(
            [],
            metrics["false_triggers"],
            f"near-miss prompts missed their expected skill (owner, prompt, top): {metrics['false_triggers']}",
        )


if __name__ == "__main__":
    unittest.main()
