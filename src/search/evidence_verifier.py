"""P4 Week 5: verify retrieval evidence, not the legal answer.

P3 remains the authority for temporal/legal facts. The SQLite read-only
lookup is used for identity, wording and provenance, never relevance.
"""
from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

from src.versions import versions, rules


def _url(value):
    return isinstance(value, str) and value.startswith(('https://', 'http://')) and bool(value.split('://', 1)[1].strip())


def _result(candidate, day, status, reason, **details):
    return dict(cite_id=candidate.get('cite_id'), article_id=candidate.get('article_id'),
                text_id=candidate.get('text_id'), number=candidate.get('number'),
                version_id=candidate.get('version_id'), as_of=day, status=status,
                reason=reason, eligible_for_grounding=False,
                legal_evidence_verified=False, human_review='not_established',
                relevance_verified=False, **details)


def _base_lookup(candidate, day):
    """Untracked P2 records never establish temporal validity."""
    path = Path(versions.DEFAULT_DB_PATH).resolve()
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute('SELECT * FROM articles WHERE article_id = ?',
                         (candidate['article_id'],)).fetchone()
        if row is None:
            return _result(candidate, day, 'rejected', 'article_not_in_corpus')
        if (row['text_id'], row['number']) != (candidate['text_id'], candidate['number']):
            return _result(candidate, day, 'rejected', 'identity_mismatch')
        if row['status'] == 'repealed' or db.execute(
            "SELECT 1 FROM relations WHERE target_id = ? AND type = 'repeals' LIMIT 1",
            (row['article_id'],)).fetchone():
            return _result(candidate, day, 'insufficient', 'repeal_requires_timeline')
        chunk = db.execute('SELECT text, source_url FROM chunks WHERE chunk_id = ? AND article_id = ?',
                           (candidate.get('chunk_id'), row['article_id'])).fetchone()
        stored_texts = [row['content']]
        sources = [row['source_url']]
        if chunk:
            stored_texts.append(chunk['text'])
            sources.append(chunk['source_url'])
        if not any(candidate['text'].strip() == (t or '').strip() for t in stored_texts):
            return _result(candidate, day, 'rejected', 'wording_mismatch')
        if not _url(candidate.get('source_url')) or candidate['source_url'] not in sources:
            return _result(candidate, day, 'insufficient', 'missing_or_mismatched_source')
        return _result(candidate, day, 'provisional', 'no_version_history',
                       source_url=candidate['source_url'], wording_matches=True)


def verify_candidate(candidate, on_date=None):
    """Return auditable status for one P4 candidate. Does not change it.

    `eligible_for_grounding` means corpus-backed wording and documented
    applicability, NOT entailment, independent human review or answer approval.
    Dates are ISO; None means today's date. Graph-only nodes are context only.
    """
    day = date.today().isoformat() if on_date is None else date.fromisoformat(str(on_date)).isoformat()
    if candidate.get('graph_expanded'):
        return _result(candidate, day, 'context_only', 'graph_is_not_article_wording')
    if not all(isinstance(candidate.get(k), str) and candidate[k].strip()
               for k in ('cite_id', 'article_id', 'text_id', 'number', 'text')):
        return _result(candidate, day, 'rejected', 'incomplete_candidate')
    if candidate['cite_id'] != candidate['article_id']:
        return _result(candidate, day, 'rejected', 'citation_identity_mismatch')
    vid = candidate.get('version_id')
    if vid is not None and (type(vid) is not int or vid < 1):
        return _result(candidate, day, 'rejected', 'invalid_version_id')
    try:
        history = versions.list_versions(candidate['text_id'], candidate['number'])
        if not history:
            if vid is not None:
                return _result(candidate, day, 'rejected', 'version_not_in_article_history')
            return _base_lookup(candidate, day)
        if not any(r['article_id'] == candidate['article_id'] for r in history):
            return _result(candidate, day, 'rejected', 'identity_mismatch')
        if vid is None:
            return _result(candidate, day, 'rejected', 'tracked_article_missing_version_id')
        row = next((r for r in history if r['version_id'] == vid and
                    r['article_id'] == candidate['article_id']), None)
        if row is None:
            return _result(candidate, day, 'rejected', 'version_not_in_article_history')
        # Ask P3 rather than reimplementing its temporal and repeal policy.
        facts = rules.article_facts(candidate['text_id'], candidate['number'], on_date=day)
        status = facts.get('status')
        details = dict(temporal_status=facts.get('temporal_status'),
                       valid_from=facts.get('valid_from'), valid_to=facts.get('valid_to'),
                       repeal_date=facts.get('repeal_date'),
                       verification_status=facts.get('verification_status'),
                       documentary_status=facts.get('documentary_status'),
                       citations=facts.get('citations', []))
        if status in ('repealed', 'not_yet_existing'):
            return _result(candidate, day, 'rejected', status, **details)
        if status != 'in_force':
            return _result(candidate, day, 'insufficient', facts.get('reason') or status or 'unknown_p3_status', **details)
        if facts.get('version') != vid or facts.get('article_id') != candidate['article_id']:
            return _result(candidate, day, 'rejected', 'version_not_applicable', **details)
        if any(candidate.get(k) != row[k] for k in ('valid_from', 'valid_to')):
            return _result(candidate, day, 'rejected', 'candidate_interval_mismatch', **details)
        for field, stored in (('version_status', 'status'), ('modifying_text_id', 'modifying_text_id'),
                              ('repealing_text_id', 'repealing_text_id')):
            if field in candidate and candidate[field] != row[stored]:
                return _result(candidate, day, 'rejected', 'candidate_version_metadata_mismatch', **details)
        if facts.get('wording_review_required') or not facts.get('wording'):
            return _result(candidate, day, 'insufficient', 'wording_review_required', **details)
        # Full P3 wording or an exact P3 paragraph; no fuzzy substring acceptance.
        paragraphs = row.get('paragraphs')
        parts = [facts['wording']]
        if isinstance(paragraphs, list):
            parts.extend(p for p in paragraphs if isinstance(p, str) and p.strip() and p.strip() in facts['wording'])
        if candidate['text'].strip() not in [p.strip() for p in parts]:
            return _result(candidate, day, 'rejected', 'wording_mismatch', **details)
        urls = {c.get('source_url') for c in details['citations'] if _url(c.get('source_url'))}
        if not urls or not _url(candidate.get('source_url')) or candidate['source_url'] not in urls | {row.get('source_url')}:
            return _result(candidate, day, 'insufficient', 'missing_or_mismatched_source', **details)
        if facts.get('verification_status') != 'verifie_jo_officiel' and facts.get('documentary_status') != 'VERIFIED':
            return _result(candidate, day, 'insufficient', 'official_documentary_evidence_not_established', **details)
        result = _result(candidate, day, 'source_backed', 'p3_applicable_wording_and_source_match', **details)
        result['eligible_for_grounding'] = True
        return result
    except (OSError, sqlite3.Error, ValueError, KeyError, IndexError, TypeError) as exc:
        return _result(candidate, day, 'insufficient', 'verification_unavailable', error_type=type(exc).__name__)
