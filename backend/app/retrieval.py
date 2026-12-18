"""Local hybrid lexical retrieval over the user's Lebanese law datasets.

The default index runs fully offline. Optional multilingual dense embedding retrieval
can be enabled separately by installing requirements-embeddings.txt.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"

# Lightweight English-to-Arabic domain expansion is an offline fallback, not translation.
GLOSSARY = {
    "theft": "سرقة سرق", "stolen": "سرقة", "robbery": "سرقة بالعنف تهديد",
    "fraud": "احتيال مناورات احتيالية", "scam": "احتيال", "forgery": "تزوير مزور",
    "forged": "تزوير مزور", "fake document": "مستند مزور", "counterfeit": "تقليد تزييف عملة",
    "money laundering": "تبييض الأموال", "laundering": "تبييض اموال",
    "drug": "مخدرات تعاطي اتجار", "narcotic": "مخدرات", "cannabis": "حشيشة مخدرات",
    "murder": "قتل قصدي", "homicide": "قتل", "killing": "قتل", "assault": "ضرب ايذاء عنف",
    "violence": "عنف", "threat": "تهديد", "gun": "سلاح مسدس", "weapon": "سلاح",
    "evidence": "اثبات دليل ادلة شهادة", "witness": "شهادة الشهود", "confession": "اعتراف اقرار",
    "accomplice": "اشتراك جرمي", "self defense": "دفاع مشروع", "criminal": "جزائي جنائي",
    "criminal court": "محكمة الجنايات", "article": "المادة", "penal code": "قانون العقوبات",
    "sentence": "عقوبة حبس", "penalty": "عقوبة", "acquitted": "براءة عدم كفاية الدليل",
    "dismissal": "رد الدعوى", "corruption": "رشوة فساد", "extortion": "ابتزاز",
    "trafficking": "اتجار", "smuggling": "تهريب", "bribery": "رشوة",
    "property": "عقار ملكية", "document": "مستند اوراق وثيقة", "appeal": "استئناف",
    "kidnapping": "خطف", "intent": "قصد نية جرمية", "arrest": "توقيف القبض",
    "عدوان": "اعتداء عنف", "إثبات": "اثبات دليل", "المدعى": "المتهم المدعي",
}

ARABIC_MARKS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
ARABIC_REPLACEMENTS = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي", "ة": "ه",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
})


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).translate(ARABIC_REPLACEMENTS)
    text = ARABIC_MARKS.sub("", text)
    text = text.lower().replace("ـ", "")
    return re.sub(r"[^\w\s]", " ", text)


def expand_query(query: str) -> str:
    normalized = normalize(query)
    terms = [a for en, a in GLOSSARY.items() if en in normalized]
    return f"{query} {' '.join(terms)}" if terms else query


def article_numbers_in(text: str) -> set[str]:
    """Extract article-number references attached to 'article' phrases, including 459/454 and 459 و460."""
    t = normalize(text.replace("/", " و ").replace(",", " و ").replace("،", " و "))
    matches: set[str] = set()
    pattern = r"(?:الماده|المواد|المادتين|المادتان|article|art)\s+(\d{1,4}(?:(?:\s*(?:و|/|-|,)\s*)\d{1,4}){0,6})"
    for m in re.finditer(pattern, t):
        matches.update(str(int(n)) for n in re.findall(r"\d{1,4}", m.group(1)))
    return matches


def current_article_excerpt(text: str) -> str:
    # Mawad includes historical versions in the same cell; do not treat those as current.
    for separator in ("النص السابق للمادة", "النص السابق للماده", "النص السابق "):
        if separator in text:
            text = text.split(separator, 1)[0]
            break
    return text.strip()


class Corpus:
    def __init__(self, kind: str, rows: list[dict]):
        self.kind = kind
        self.rows = rows
        self.by_id = {r["id"]: r for r in rows}
        self.texts = [self._searchable(r) for r in rows]
        self.word = TfidfVectorizer(preprocessor=normalize, ngram_range=(1, 2), min_df=1,
                                    sublinear_tf=True, max_features=130000)
        self.char = TfidfVectorizer(preprocessor=normalize, analyzer="char_wb",
                                    ngram_range=(3, 5), sublinear_tf=True, min_df=1,
                                    max_features=110000)
        self.word_mat = self.word.fit_transform(self.texts)
        self.char_mat = self.char.fit_transform(self.texts)

    def _searchable(self, row: dict) -> str:
        if self.kind == "mawad":
            # Weights favor law name / article number while retaining content.
            title = f"{row['law_name']} المادة {row['article_number']} "
            return f"{title} {title} {row['current_text']}"
        keywords = row.get("clean_keywords", "")
        return f"{keywords} {keywords} {row.get('clean_text', '')}"

    def search(self, query: str, limit: int = 5) -> list[dict]:
        q = expand_query(query)
        w = linear_kernel(self.word.transform([q]), self.word_mat).ravel()
        c = linear_kernel(self.char.transform([q]), self.char_mat).ravel()
        scores = .60 * w + .40 * c
        if self.kind == "mawad":
            mentions = article_numbers_in(query)
            for i, doc in enumerate(self.rows):
                if doc["article_number"] in mentions:
                    scores[i] += 0.30
        order = np.argsort(-scores)[:min(limit, len(scores))]
        return [dict(self.rows[i], score=round(float(scores[i]), 4), kind=self.kind)
                for i in order if scores[i] > 0.004]


class LegalIndex:
    def __init__(self, data_dir: Path = DATA_DIR):
        ahkam = json.loads((data_dir / "ahkam.json").read_text(encoding="utf-8"))
        mawad = json.loads((data_dir / "mawad.json").read_text(encoding="utf-8"))
        for row in mawad:
            row["current_text"] = current_article_excerpt(row["full_text"])
        self.ahkam = Corpus("ahkam", ahkam)
        self.mawad = Corpus("mawad", mawad)
        self.all = {**self.ahkam.by_id, **self.mawad.by_id}
        self.dense = None
        self.dense_vectors = {}
        if os.getenv("ENABLE_DENSE", "0") == "1":
            self._load_dense()

    def _load_dense(self):
        # Optional; model downloading and indexing occur on first launch.
        from sentence_transformers import SentenceTransformer
        self.dense = SentenceTransformer(os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"))
        model_name = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
        cache_dir = DATA_DIR / 'cache'
        cache_dir.mkdir(exist_ok=True)
        for corpus in (self.ahkam, self.mawad):
            # Avoid expensive recomputation on every server restart. The filename
            # includes a stable digest of the corpus and embedding model.
            import hashlib
            texts = [t[:2800] for t in corpus.texts]
            digest = hashlib.sha256((model_name+'\n'+'\n'.join(texts)).encode('utf-8')).hexdigest()[:16]
            cache_path = cache_dir / f'{corpus.kind}-{digest}.npy'
            if cache_path.is_file():
                self.dense_vectors[corpus.kind] = np.load(cache_path, allow_pickle=False)
            else:
                vectors = self.dense.encode(texts, normalize_embeddings=True,
                                            batch_size=32, show_progress_bar=True)
                np.save(cache_path, vectors)
                self.dense_vectors[corpus.kind] = vectors

    def search(self, query: str, mawad_k: int = 5, ahkam_k: int = 5) -> dict[str, Any]:
        result: dict[str, Any] = {}
        # Retrieve rulings FIRST: references inside relevant judgments can enrich
        # legislation retrieval even when question phrasing differs from statute wording.
        ahkam_candidates = self._corpus_search(self.ahkam, query, max(ahkam_k, 8))
        referenced = Counter()
        for rank, ruling in enumerate(ahkam_candidates[:7]):
            for num in article_numbers_in(ruling.get('clean_text','')):
                referenced[num] += 1.0 / (1 + rank * .35)
        mawad_candidates = self._corpus_search(self.mawad, query, max(mawad_k * 3, mawad_k))
        by_id = {r['id']: r for r in mawad_candidates}
        for row in self.mawad.rows:
            number = row['article_number']
            if number not in referenced:
                continue
            record = by_id.get(row['id'], dict(row, kind='mawad', score=0.0))
            # Bounded cross-index reference boost. It improves discovery, but does
            # not imply a proven law identity or a verified legal relationship.
            boost = min(.24, .070 * referenced[number])
            record['score'] = round(float(record['score']) + boost, 5)
            by_id[row['id']] = record
        result['mawad'] = sorted(by_id.values(), key=lambda r: -r['score'])[:mawad_k]
        result['ahkam'] = ahkam_candidates[:ahkam_k]
        result['links'] = self.link_sources(result['mawad'], result['ahkam'])
        return result

    def _corpus_search(self, corpus: Corpus, query: str, k: int) -> list[dict]:
        lexical = corpus.search(query, limit=max(k * 3, k))
        if self.dense is None:
            return lexical[:k]
        v = self.dense.encode([query], normalize_embeddings=True)[0]
        dense_scores = self.dense_vectors[corpus.kind] @ v
        # Reciprocal rank fusion; no raw score calibration between vector models.
        dense_order = np.argsort(-dense_scores)[:max(k * 3,k)]
        fused: dict[str, float] = {}
        for rank, rec in enumerate(lexical):
            fused[rec['id']] = fused.get(rec['id'], 0) + 1.0 / (60 + rank)
        for rank, ix in enumerate(dense_order):
            key = corpus.rows[ix]['id']
            fused[key] = fused.get(key, 0) + 1.0 / (60 + rank)
        picked = sorted(fused,key=lambda key: -fused[key])[:k]
        return [dict(corpus.by_id[key],score=round(fused[key],5),kind=corpus.kind) for key in picked]

    @staticmethod
    def link_sources(mawad: list[dict], ahkam: list[dict]) -> list[dict]:
        links = []
        for a in ahkam:
            mentions = article_numbers_in(a.get('clean_text', ''))
            for m in mawad:
                if m['article_number'] not in mentions:
                    continue
                # Same article number in multiple laws: only label as explicit if law named,
                # or article number is unique across the selected legal sources.
                same_number = sum(x['article_number'] == m['article_number'] for x in mawad)
                law_identified = normalize(m['law_name']) in normalize(a.get('clean_text', ''))
                if same_number == 1 or law_identified:
                    links.append({"from": a['id'], "to": m['id'], "type": "article-number-mention",
                                  "note": "Possible reference by article number; verify the law identity"})
        return links

    def source(self, source_id: str) -> dict | None:
        rec = self.all.get(source_id)
        if not rec:
            return None
        return dict(rec, kind='mawad' if source_id.startswith('mawad-') else 'ahkam')

    def stats(self) -> dict:
        years = Counter(r.get('ruling_year', '') for r in self.ahkam.rows)
        laws = Counter(r['law_name'] for r in self.mawad.rows)
        return {"ahkam_count":len(self.ahkam.rows), "mawad_count":len(self.mawad.rows),
                "law_count":len(laws), "years":dict(sorted(years.items())),
                "laws":dict(laws.most_common()), "dense_enabled":self.dense is not None,
                "ahkam_court_scope":"محكمة الجنايات",
                "coverage_note":"Historical criminal court ruling summaries + selected statutes; not a comprehensive or verified-current legal corpus."}
