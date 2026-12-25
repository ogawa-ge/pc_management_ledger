import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient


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


def test_public_contract_without_waking_ecs():
    run_probe({'input': 'https://new.example', 'contract': True})


@pytest.mark.parametrize('allowed', [False, True])
def test_proxy_only_uses_public_policy(monkeypatch, allowed):
    from src import main

    origin = 'https://old.example'
    manager = Mock()
    manager.get_ecs_public_ip.return_value = '192.0.2.1'
    monkeypatch.setattr(main, 'get_ecs_manager', lambda: manager)
    downstream = Mock(status=202, data=b'accepted', headers={
        'Access-Control-Allow-Origin': origin,
        'aCcEsS-CoNtRoL-Expose-Headers': 'X-Private',
        'Access-Control-Allow-Credentials': 'true',
        'Vary': 'Accept-Encoding, Origin',
        'X-Result': 'ok',
    })
    app = FastAPI()
    app.add_api_route('/api/{path:path}', main.proxy_to_ecs, methods=['GET'])
    app.add_middleware(CORSMiddleware, allow_origins=[origin] if allowed else [], allow_credentials=True)
    with patch.object(main, 'InternalRequestSigner') as signer, patch.object(main.urllib3, 'PoolManager') as pool:
        signer.return_value.sign.return_value = {}
        pool.return_value.request.return_value = downstream
        result = TestClient(app).get('/api/pcs', headers={'Origin': origin})
        signer.return_value.sign.assert_called_once()
    assert result.status_code == 202 and result.content == b'accepted'
    assert result.headers['x-result'] == 'ok'
    assert 'Accept-Encoding' in result.headers['vary']
    assert result.headers.get_list('access-control-allow-origin') == ([origin] if allowed else [])
    assert 'access-control-expose-headers' not in result.headers
