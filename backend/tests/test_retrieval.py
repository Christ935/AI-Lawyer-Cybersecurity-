import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval import LegalIndex, current_article_excerpt, article_numbers_in
from app.analysis import validate_citations, demo_analysis


def test_ingestion_counts():
    idx = LegalIndex()
    assert len(idx.ahkam.rows) == 1607
    assert len(idx.mawad.rows) == 151
    assert len(idx.mawad.by_id) == 151


def test_legal_search_both_indexes():
    idx = LegalIndex()
    result = idx.search('تزوير اوراق رسمية واستعمال المزور', 5, 5)
    assert result['mawad'] and result['ahkam']
    assert any('تزوير' in r.get('current_text','') for r in result['mawad'])


def test_english_glossary_search():
    result = LegalIndex().search('forgery and using forged documents', 4, 4)
    assert result['mawad'] and result['ahkam']


def test_existing_reference():
    assert article_numbers_in('بموجب المادة 443/440 من قانون العقوبات') == {'443','440'}
    assert article_numbers_in('قضي في عام 2022') == set()


def test_historical_versions_not_passed_as_current():
    sample = 'النص الحالي. النص السابق للمادة كان مختلفاً.'
    assert current_article_excerpt(sample) == 'النص الحالي.'


def test_citation_anti_fabrication():
    x={'mawad':[{'id':'mawad-0001'}], 'ahkam':[{'id':'ahkam-0001'}]}
    v=validate_citations('Valid [mawad-0001] Invalid [mawad-9999]', x)
    assert v['citations_used'] == ['mawad-0001']
    assert v['invalid_citations'] == ['mawad-9999']
    assert '[mawad-9999]' not in v['answer']


def test_unbracketed_citations_only_count_retrieved_ids():
    x={'mawad':[{'id':'mawad-0001'}], 'ahkam':[{'id':'ahkam-1206'}]}
    text='See ruling ahkam-1206 and article mawad-0001; also ahkam-7777 and [ahkam-1206].'
    v=validate_citations(text, x)
    assert v['citations_used'] == ['ahkam-1206', 'mawad-0001']
    assert 'ahkam-7777' not in v['citations_used']
    assert v['invalid_citations'] == []
    assert v['answer'] == text
    assert set(v) == {'answer', 'citations_used', 'invalid_citations'}


def test_evidence_only_cites_real_ids():
    result = LegalIndex().search('تزوير', 3, 3)
    text=demo_analysis('تزوير', 'neutral', result)
    validated = validate_citations(text, result)
    assert not validated['invalid_citations']
