"""Small, transparent retrieval-only teaching benchmark; NOT a legal accuracy certification.

Run: python evaluate.py. It scores whether curated article numbers appear in the
retrieved top-5 Mawad results. Expert labels and a larger benchmark are needed
for scientifically meaningful claims.
"""
import json
from pathlib import Path
from app.retrieval import LegalIndex

QUESTIONS = [
    {"query":"تزوير مستند رسمي واستعماله مع العلم أنه مزور", "expected_articles":["454","459"]},
    {"query":"اتهام بسرقة بالعنف والتهديد بالسلاح", "expected_articles":["639","640"]},
    {"query":"الحصول على مال الغير عن طريق المناورات الاحتيالية", "expected_articles":["655"]},
    {"query":"عقوبات ترويج المخدرات والاتجار بها", "expected_articles":["125","126","146"]},
    {"query":"استخدام أوراق نقدية مزورة مع العلم بتزويرها", "expected_articles":["443","454"]},
    {"query":"A person used a forged official document", "expected_articles":["454","459"]},
    {"query":"Someone was accused of theft using a gun", "expected_articles":["639","640"]},
]


def evaluate():
    index = LegalIndex()
    rows=[]
    for item in QUESTIONS:
        baseline=[r['article_number'] for r in index.mawad.search(item['query'],5)]
        got=[r['article_number'] for r in index.search(item['query'],5,5)['mawad']]
        relevant=set(item['expected_articles'])
        hits=sorted(relevant & set(got))
        base_hits=sorted(relevant & set(baseline))
        rows.append({"query":item['query'],"retrieved":got,"baseline_retrieved":baseline,
                     "expected":sorted(relevant), "hits":hits,
                     "baseline_recall_at_5":len(base_hits)/len(relevant),
                     "recall_at_5":len(hits)/len(relevant)})
    overall=round(sum(x['recall_at_5'] for x in rows)/len(rows),3)
    base_overall=round(sum(x['baseline_recall_at_5'] for x in rows)/len(rows),3)
    result={"label":"Illustrative hand-crafted retrieval benchmark (not lawyer-certified)",
            "queries":len(rows),"baseline_article_recall_at_5":base_overall,
            "average_reference_recall_at_5":overall,"samples":rows}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return result


if __name__=='__main__':
    evaluate()
