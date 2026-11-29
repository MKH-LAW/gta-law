"""Evidence-first source search. Answers are exact slices of stored text.

Two backends share one evidence format:

* ``LocalSourceSearch`` (default, no network) searches the extracted texts
  under ``wiki/extracted-sources`` and the registry cards in
  ``wiki/document-snapshots``.
* ``SourceSearch`` queries a Hindsight server read-only. It runs only with an
  explicit ``--hindsight --allow-network`` and is a non-canonical projection.

Recall facts are discovery hints only; index tags identify candidate
documents, never prove case membership. No legal conclusion is generated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from urllib.error import HTTPError
from urllib.parse import quote, urlencode

from . import hindsight_client
from .config import Config, from_env
from .hindsight_client import api

IDENTIFIER_RE = re.compile(
    r'DOC-\d{4}-\d{6}|\d{2}RS\d{4}-\d{2}-\d{4}-\d{6}-\d{2}'
    r'|(?:0*2[аa]|[мm][аa])[-\s]*0*\d+/\d{4}'
    r'|\d{5,}(?:/\d{2,}){2,}(?:-[иi][пp])?'
    r'|\b\d{8,}\b', re.I)
STOP = set('какой какая какие какое номер номера делу дела жалобы документ документа источнике покажи указано говорится когда было были этот этой этого как что есть нет при для или это по на об из ли не и в с о'.split())


def canonical_identifier(value):
    value = value.casefold().replace('ё', 'е').replace('a', 'а')
    m = re.fullmatch(r'(0*2а|[мm]а)[-\s]*0*(\d+)/(\d{4})', value)
    if m:
        return ('2а' if m[1].startswith(('0', '2')) else 'ма') + '-' + str(int(m[2])) + '/' + m[3]
    return value


def identifiers(text):
    return {canonical_identifier(m.group()) for m in IDENTIFIER_RE.finditer(text)}


def source_kind(doc):
    tags = set(doc.get('tags') or [])
    if 'record:source' in tags and 'record:registry' not in tags:
        return 'extracted_source'
    if 'record:registry' in tags and 'record:source' not in tags:
        return 'registry'
    return 'unknown'


def conflicts(text, kind):
    """Conservative warning, not automatic correction of a disputed number."""
    if kind != 'registry':
        return []
    m = re.search(r'^registration_number:\s*["\']?([^\s"\']+)', text, re.M)
    if not m:
        return []
    number = re.escape(m[1])
    if re.search(r'(?:на\s+постановлен\w*|обжалуем\w*\s+постановлен\w*|оспарива\w*\s+постановлен\w*)[^\n]{0,180}' + number, text, re.I):
        return [{'kind': 'registration_vs_challenged_act', 'number': m[1],
                 'status': 'requires_source_review'}]
    return []


def windows(text, query, maximum=6):
    """Select exact, bounded passages; offsets refer to unmodified stored text."""
    wanted = identifiers(query)
    words = {w[:6] for w in re.findall(r'[а-яёa-z]{3,}', query.casefold()) if w not in STOP}
    if re.search(r'\bкто\b|судь', query, re.I):
        words.update(['судь', 'вынес', 'пристав'])
    if re.search(r'решил|постановлен[оы]|решение', query, re.I):
        words.update(['постановил', 'отказ', 'удовлетвор', 'отмен', 'призн'])
    months = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
              'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
    date_terms = []
    for day, month in re.findall(r'\b(\d{1,2})\s+(' + '|'.join(months) + r')\b', query.casefold()):
        date_terms.append(f'{int(day):02d}.{months.index(month)+1:02d}.')
    candidates = []
    # Include paragraph-sized evidence, with bounded line windows for PDF text.
    for match in re.finditer(r'\S[\s\S]*?(?=\n\s*\n|\Z)', text):
        start, end = match.span()
        if end - start <= 2200:
            spans = [(start, end)]
        else:
            spans = []
            cursor = start
            while cursor < end:
                stop = min(cursor + 1800, end)
                if stop < end:
                    newline = text.rfind('\n', cursor + 600, stop)
                    if newline > cursor:
                        stop = newline
                spans.append((cursor, stop))
                cursor = stop
        for a, b in spans:
            fragment = text[a:b]
            found = identifiers(fragment) & wanted
            score = 4 * len(found) + 4 * sum(w in fragment.casefold() for w in words)
            score += 12 * sum(d in fragment for d in date_terms)
            if score:
                candidates.append((score, a, b, sorted(found)))
    # Keep the strongest identifier passage AND topical passages (fee/deadline
    # paragraphs often do not repeat the case number from the document header).
    ranked = sorted(candidates, reverse=True)
    anchored = next((x for x in ranked if x[3]), None)
    selected = ([anchored] if anchored else [])
    selected += [x for x in ranked if x != anchored][:maximum - len(selected)]
    return [{'quote': text[a:b], 'start': a, 'end': b,
             'line': text.count('\n', 0, a) + 1, 'matched_identifiers': ids}
            for score, a, b, ids in sorted(selected, key=lambda x: x[1])]


def build_evidence(docs, query, wanted, indexed_links, errors):
    """Quote-level evidence from candidate documents (shared by backends)."""
    evidence = []
    for doc_id, doc in docs.items():
        text = doc.get('original_text')
        if not isinstance(text, str) or not text.strip():
            errors.append('missing_source_text')
            continue
        kind = source_kind(doc)
        if kind == 'unknown':
            errors.append('unknown_source_kind')
            continue
        matches = wanted & identifiers(text + '\n' + doc_id)
        linked = set().union(*(indexed_links.get(t, set())
                               for t in doc.get('tags', []) if t.startswith('doc:')))
        if wanted and not matches and not (kind == 'extracted_source' and linked):
            continue
        passages = windows(text, query)
        if not passages:
            continue
        md = doc.get('document_metadata') or {}
        warnings = conflicts(text, kind)
        if wanted and not matches:
            warnings += [{'kind': 'identifier_only_in_index_link',
                          'status': 'requires_source_review'}]
        evidence.append({
            'document_id': doc_id, 'source_kind': kind,
            'source_path': md.get('original_path') or md.get('source_path')
            or md.get('snapshot_path'),
            'logical_document_id': md.get('source_document_id'),
            'sha256': hashlib.sha256(text.encode()).hexdigest(),
            'source_text_characters': len(text), 'passages': passages,
            'matched_identifiers': sorted(matches),
            'linked_identifiers_unverified':
                sorted(linked - matches) if kind == 'extracted_source' else [],
            'index_scope_hints': [t for t in doc.get('tags', [])
                                  if t.startswith(('case:', 'material:', 'process:'))],
            'case_membership': 'not_inferred_from_index_tags',
            'verification': 'quote_matches_stored_text_only',
            'warnings': warnings})
    evidence.sort(key=lambda x: (x['source_kind'] != 'extracted_source',
                                 -len(x['matched_identifiers']), x['document_id']))
    return evidence


LIMITS = ['Sources are excerpts, not a generated legal conclusion.',
          'A number mentioned in a source does not prove ownership or case membership.',
          'No result does not prove absence of a document or event.',
          'OCR and registry content remain unverified against original images.']


def assemble(query, mode, evidence, wanted, errors, discovery, exclusions):
    covered = {i for e in evidence for p in e['passages'] for i in p['matched_identifiers']}
    missing = wanted - covered
    if exclusions:
        errors.append('curation_hold')
    return {'query': query, 'mode': mode,
            'status': 'evidence_found' if evidence and not errors and not missing
            else 'needs_review',
            'requested_identifiers': sorted(wanted),
            'uncovered_identifiers': sorted(missing),
            'retrieval_errors': sorted(set(errors)),
            'discovery_documents': discovery, 'evidence': evidence,
            'limits': LIMITS}


class LocalSourceSearch:
    """Keyword and identifier search over local extracted text (no network)."""

    MAX_DOCUMENTS = 8

    def __init__(self, cfg: Config, curation_policy=None):
        from .curation import policy
        self.cfg = cfg
        self.curation_policy = (policy(cfg.work_root) if curation_policy is None
                                else curation_policy)
        self.curation_exclusions: set[str] = set()

    def documents(self) -> dict[str, dict]:
        docs: dict[str, dict] = {}
        extracted = self.cfg.extracted_dir
        if extracted.is_dir():
            for path in sorted(extracted.rglob('*.md')):
                if 'visual-review' in path.parts:
                    continue
                meta_path = path.with_suffix('.json')
                meta = json.loads(meta_path.read_text()) if meta_path.is_file() else {}
                docs[path.stem] = {
                    'tags': ['record:source'],
                    'original_text': path.read_text(encoding='utf-8'),
                    'document_metadata': {
                        'source_path': meta.get('path') or meta.get('logical_source_path')
                        or path.relative_to(self.cfg.vault_root).as_posix()}}
        snapshots = self.cfg.vault_root / 'wiki' / 'document-snapshots'
        if snapshots.is_dir():
            for path in sorted(snapshots.glob('*.md')):
                docs[path.stem] = {
                    'tags': ['record:registry'],
                    'original_text': path.read_text(encoding='utf-8'),
                    'document_metadata': {
                        'snapshot_path': path.relative_to(self.cfg.vault_root).as_posix()}}
        return docs

    def search(self, query: str) -> dict:
        from .curation import reason
        query = query.strip()
        if not query:
            raise ValueError('A nonempty question is required')
        wanted = identifiers(query)
        errors: list[str] = []
        candidates: dict[str, dict] = {}
        for doc_id, doc in self.documents().items():
            if reason(dict(doc, document_id=doc_id), self.curation_policy):
                self.curation_exclusions.add(doc_id)
                continue
            candidates[doc_id] = doc
        evidence = build_evidence(candidates, query, wanted, {}, errors)
        evidence = evidence[:self.MAX_DOCUMENTS]
        return assemble(query, 'source_excerpt_local', evidence, wanted, errors,
                        [e['document_id'] for e in evidence], self.curation_exclusions)




class SourceSearch:
    """Read-only Hindsight backend (needs ``allow_network``)."""

    def __init__(self, transport=api, max_candidates=8, curation_policy=None,
                 collection=None):
        from .curation import policy
        from .records import collection_tag_value
        self.curation_policy = policy() if curation_policy is None else curation_policy
        self.curation_exclusions = set()
        self.api = transport
        self.max_candidates = max_candidates
        self.collection = 'collection:' + (collection or collection_tag_value())
        self.cache = {}
        self.lookup_cache = {}

    def bank(self, suffix):
        return hindsight_client.bank_path(suffix)

    def lookup(self, path):
        if path not in self.lookup_cache:
            self.lookup_cache[path] = self.api('GET', path)
        return self.lookup_cache[path]

    def identifier_candidates(self, query):
        """Native exact-number discovery, independent of vector ranks.

        Full-text matching is only a candidate source. Every returned document
        is subsequently checked against exact normalized numbers in its text.
        """
        found, errors = [], []
        raw = {m.group() for m in IDENTIFIER_RE.finditer(query)}
        terms = raw | {canonical_identifier(v) for v in raw}
        wanted = identifiers(query)
        for term in sorted(terms):
            if term.upper().startswith('DOC-'):
                pattern = '*' + term + '*'
            else:
                # Suffix search accommodates leading-zero case number variants;
                # exact normalized comparison below excludes 1792 vs 792.
                case = re.fullmatch(r'(?:0*2[аa]|[мm][аa])[-\s]*0*(\d+/\d{4})', term, re.I)
                pattern = '*' + (case[1] if case else term) + '*'
            tags = self.lookup(self.bank('/tags?') + urlencode({'q': pattern, 'limit': 200}))
            if tags.get('total', 0) > len(tags.get('items', [])):
                errors.append('identifier_tags_truncated')
            for item in tags.get('items', []):
                tag = item['tag']
                if not identifiers(tag) & wanted:
                    continue
                listing = self.lookup(self.bank('/documents?') + urlencode([
                    ('tags', tag), ('tags', self.collection),
                    ('tags_match', 'all_strict'), ('limit', 100)]))
                items = listing.get('items', [])
                if listing.get('total', 0) > len(items):
                    errors.append('identifier_documents_truncated')
                found.extend(x['id'] for x in items)
            for offset in range(0, 1000, 100):
                matches = self.lookup(self.bank('/memories/list?') + urlencode({
                    'q': term, 'limit': 100, 'offset': offset, 'state': 'valid',
                    'tags': self.collection, 'tags_match': 'all_strict'}))
                items = matches.get('items', [])
                found.extend(x['document_id'] for x in items if x.get('document_id')
                             and self.collection in (x.get('tags') or []))
                if offset + len(items) >= matches.get('total', len(items)):
                    break
            else:
                errors.append('identifier_memories_truncated')
        return list(dict.fromkeys(found)), errors

    def document(self, doc_id):
        if doc_id not in self.cache:
            try:
                self.cache[doc_id] = self.api('GET', self.bank('/documents/') + quote(doc_id, safe=''))
            except HTTPError as e:
                if e.code != 404:
                    raise
                self.cache[doc_id] = None
            if self.cache[doc_id] is not None:
                from .curation import reason
                checked = dict(self.cache[doc_id], document_id=doc_id)
                if reason(checked, self.curation_policy):
                    self.curation_exclusions.add(doc_id)
                    self.cache[doc_id] = None
        return self.cache[doc_id]

    def search(self, query):
        query = query.strip()
        if not query:
            raise ValueError('A nonempty question is required')
        required = [self.collection]
        r = self.api('POST', self.bank('/memories/recall'), {
            'query': query, 'tags': required, 'tags_match': 'all_strict',
            'types': ['world', 'experience'], 'budget': 'mid', 'max_tokens': 6000,
            # Never feed extracted fact text or unrelated expanded chunks into answers.
            'include': {'chunks': None, 'entities': None}})
        exact, errors = self.identifier_candidates(query)
        discovery = []
        for fact in r.get('results', []):
            if not set(required).issubset(fact.get('tags') or []):
                errors.append('recall_scope_violation')
                continue
            doc_id = fact.get('document_id')
            if doc_id and doc_id not in discovery:
                discovery.append(doc_id)
        discovery = list(dict.fromkeys(exact + discovery[:self.max_candidates]))
        wanted = identifiers(query)
        docs = {}
        # Source expansion follows the explicit doc tag, not shared cases/IPs.
        logical_seen = set()
        for doc_id in discovery:
            doc = self.document(doc_id)
            if doc is None:
                errors.append('missing_document')
                continue
            docs[doc_id] = doc
            for tag in doc.get('tags', []):
                if not tag.startswith('doc:') or tag in logical_seen:
                    continue
                logical_seen.add(tag)
                for kind in ['source', 'registry']:
                    params = [('tags', tag), ('tags', 'record:' + kind),
                              ('tags', self.collection), ('tags_match', 'all_strict'),
                              ('limit', 100)]
                    listing = self.lookup(self.bank('/documents?') + urlencode(params))
                    items = listing.get('items', listing.get('documents', []))
                    if listing.get('total', len(items)) > len(items):
                        errors.append('document_expansion_truncated')
                    for item in items:
                        candidate = self.document(item['id'])
                        if candidate and {tag, 'record:' + kind, self.collection}.issubset(
                                candidate.get('tags') or []):
                            docs[candidate['id']] = candidate
        indexed_links = {}
        for doc in docs.values():
            found = wanted & identifiers((doc.get('original_text') or '') + '\n'
                                         + '\n'.join(doc.get('tags', [])))
            for tag in doc.get('tags', []):
                if tag.startswith('doc:') and found:
                    indexed_links.setdefault(tag, set()).update(found)
        in_scope = {}
        for doc_id, doc in docs.items():
            if self.collection not in (doc.get('tags') or []):
                errors.append('document_scope_violation')
                continue
            in_scope[doc_id] = doc
        evidence = build_evidence(in_scope, query, wanted, indexed_links, errors)
        return assemble(query, 'source_excerpt', evidence, wanted, errors,
                        discovery, self.curation_exclusions)


def render(result):
    out = ['# Поиск по источникам', '', result['query'], '',
           'Ниже точные выдержки из сохранённых текстов. Это найденные '
           'свидетельства; юридический вывод автоматически не сформирован.', '']
    if result['uncovered_identifiers']:
        out += ['Не все номера из запроса подтверждены показанными выдержками: '
                + ', '.join(result['uncovered_identifiers']), '']
    if result['retrieval_errors']:
        out += ['Поиск неполон или требует проверки: '
                + ', '.join(result['retrieval_errors']), '']
    if not result['evidence']:
        out += ['Подходящие фрагменты не найдены. Это не означает отсутствия '
                'документа или события.', '']
    for e in result['evidence']:
        title = ('Распознанный текст документа' if e['source_kind'] == 'extracted_source'
                 else 'Производная карточка / запись реестра')
        out += ['## ' + title + ' — ' + e['document_id'], '',
                'Источник: ' + str(e.get('source_path') or 'путь не указан'), '',
                'Номера, встречающиеся в тексте: ' + ', '.join(e['matched_identifiers']), '']
        if e['warnings']:
            out += ['**Реквизиты или связь с запросом требуют проверки по исходному '
                    'документу.**', '']
        if e.get('linked_identifiers_unverified'):
            out += ['Связь с этими номерами задана индексом и не подтверждена в тексте: '
                    + ', '.join(e['linked_identifiers_unverified']), '']
        for p in e['passages']:
            out += ['Строка ' + str(p['line']) + ':', '',
                    '\n'.join('> ' + line for line in p['quote'].splitlines()), '']
    return '\n'.join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('query')
    p.add_argument('--vault')
    p.add_argument('--work')
    p.add_argument('--hindsight', action='store_true',
                   help='Query a Hindsight server instead of local text.')
    p.add_argument('--allow-network', action='store_true',
                   help='Required with --hindsight: queries leave this machine.')
    a = p.parse_args(argv)
    cfg = from_env(vault=a.vault, work=a.work)
    if a.hindsight:
        if not a.allow_network:
            p.error('--hindsight sends your query to a server; pass --allow-network')
        hindsight_client.allow_network()
        result = SourceSearch().search(a.query)
    else:
        result = LocalSourceSearch(cfg).search(a.query)
    root = cfg.work_root / 'source-search'
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    stem = hashlib.sha256(a.query.encode()).hexdigest()[:16]
    (root / (stem + '.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2))
    output = root / (stem + '.md')
    output.write_text(render(result))
    print(json.dumps({'status': result['status'], 'sources': len(result['evidence']),
                      'report': str(output)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
