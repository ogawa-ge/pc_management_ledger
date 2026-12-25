import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


SERVICE = Path(__file__).resolve().parents[1]
SHARED = SERVICE.parent / 'tests'
CASES = json.loads((SHARED / 'cors-cases.json').read_text(encoding='utf-8'))


def run_probe(case):
    env = os.environ.copy()
    env.pop('ALLOWED_ORIGINS', None)
    if case['input'] is not None:
        env['ALLOWED_ORIGINS'] = case['input']
    subprocess.run(
        [sys.executable, str(SHARED / 'cors_probe.py'), json.dumps(case)],
        cwd=SERVICE, env=env, check=True, timeout=60,
    )


@pytest.mark.parametrize('case', CASES)
def test_origin_parser(case):
    from src.cors_config import parse_allowed_origins

    assert list(parse_allowed_origins(case['input'])) == case['expected']


@pytest.mark.parametrize('case', CASES)
def test_startup(case):
    run_probe(case)


def test_cors_contract_preserves_signature_check():
    run_probe({'input': 'https://new.example', 'contract': True})
