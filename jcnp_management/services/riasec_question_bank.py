"""Canonical RIASEC questions, copied verbatim from the original Excel headers."""
import json
from pathlib import Path

from jcnp_management.services.assessment_results import RIASEC_DOMAINS


def original_questions():
    source = Path(__file__).with_name('riasec_historical_columns.json')
    headers = json.loads(source.read_text(encoding='utf-8'))['headers'][3:]
    if len(headers) != 42 or len(set(headers)) != 42 or not all(headers):
        raise ValueError('The original RIASEC bank must contain 42 distinct questions')
    expected = [{'question': question, 'domain': RIASEC_DOMAINS[index // 7]}
                for index, question in enumerate(headers)]
    fixture = Path(__file__).parents[1] / 'fixtures' / 'riasec_assessment_item.json'
    rows = json.loads(fixture.read_text(encoding='utf-8'))
    questions = [{'question': row['question'], 'domain': row['domain']} for row in rows]
    if questions != expected:
        raise ValueError('The RIASEC question fixture must match the original Excel question bank')
    return questions


def populate_original_questions(assessment):
    # Saved attempts own their question/answer pairs; never replace them on resume.
    if assessment.assessment_items:
        return len(assessment.assessment_items)
    for question in original_questions():
        assessment.append('assessment_items', question)
    return len(assessment.assessment_items)
