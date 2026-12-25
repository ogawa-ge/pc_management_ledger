"""独立したプロセスで対象サービスの起動時設定と HTTP 応答を検証する。"""

import json
from pathlib import Path
import sys
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient


def check_contract(client):
    allowed = 'https://new.example'
    for origin in (allowed, 'https://old.example', 'null'):
        headers = {'Origin': origin}
        preflight = client.options('/api/pcs', headers={
            **headers,
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'authorization,content-type,idempotency-key',
        })
        response = client.get('/', headers=headers)
        if origin == allowed:
            assert preflight.status_code == 200
            assert 'POST' in preflight.headers['access-control-allow-methods']
            assert {'authorization', 'idempotency-key', 'content-type'} <= {
                item.strip().lower() for item in preflight.headers['access-control-allow-headers'].split(',')
            }
            for result in (response, preflight):
                assert result.headers.get_list('access-control-allow-origin') == [origin]
                assert result.headers['access-control-allow-credentials'] == 'true'
                assert 'Origin' in result.headers['vary']
        else:
            assert preflight.status_code == 400
            for result in (response, preflight):
                assert 'access-control-allow-origin' not in result.headers
    assert 'access-control-allow-origin' not in client.get('/').headers


def check_service(client, main):
    allowed = 'https://new.example'
    if Path.cwd().name == 'lambda':
        with patch.object(main, 'get_ecs_manager') as manager, patch('urllib3.PoolManager') as pool:
            check_contract(client)
            manager.assert_not_called()
            pool.assert_not_called()
        assert client.get('/api/auth/me', headers={'Origin': allowed}).status_code == 403
        with patch.object(main.jwt, 'decode', return_value={'sub': 'test'}):
            result = client.get('/api/auth/me', headers={
                'Origin': allowed, 'Authorization': 'Bearer dummy',
            })
            assert result.status_code == 200
            assert result.json() == {'user': 'test'}
            assert result.headers['access-control-allow-origin'] == allowed
    else:
        check_contract(client)
        with patch.object(main, 'InternalRequestVerifier') as verifier:
            verifier.return_value.enabled = True
            verifier.return_value.verify.return_value = Mock(valid=False, reason='invalid')
            result = client.get('/api/pcs', headers={'Origin': allowed})
            assert result.status_code == 403
            verifier.return_value.verify.assert_called_once()
            assert result.headers['access-control-allow-origin'] == allowed


def check_startup():
    case = json.loads(sys.argv[1])
    sys.path.insert(0, str(Path.cwd()))
    with patch('dotenv.load_dotenv'), patch('boto3.client'), patch('boto3.resource'):
        from src import main

        with TestClient(main.app) as client:
            if case.get('contract'):
                check_service(client, main)
                return
            origins = set(case['expected'] + case.get('reject', []))
            origins.update(['null', 'https://old.example', 'https://new.example',
                            'http://localhost:3000', 'https://prod.example'])
            for origin in sorted(origins):
                response = client.get('/', headers={'Origin': origin})
                assert response.status_code == 200
                expected = origin if origin in case['expected'] else None
                assert response.headers.get('access-control-allow-origin') == expected, origin


if __name__ == '__main__':
    check_startup()