import runpy
from pathlib import Path

import aws_cdk as cdk
from aws_cdk import aws_lambda, aws_lambda_python_alpha
import pytest


def synthesize(context, monkeypatch, tmp_path):
    app = cdk.App(context=context, outdir=str(tmp_path))

    def local_function(scope, name, *, entry, index, handler, **kwargs):
        # Docker のバンドルのみ省略し、実際の関数設定を合成する。
        return aws_lambda.Function(
            scope, name, handler=f"{index[:-3].replace('/', '.')}.{handler}",
            code=aws_lambda.Code.from_inline('pass'), **kwargs,
        )

    monkeypatch.setattr(cdk, 'App', lambda: app)
    monkeypatch.setattr(aws_lambda_python_alpha, 'PythonFunction', local_function)
    runpy.run_path(str(Path(__file__).resolve().parents[2] / 'app.py'))
    return app.synth()


@pytest.mark.parametrize('context', [
    {}, {'allowedOrigins': ''}, {'allowedOrigins': 'http://localhost:3000'},
    {'allowedOrigins': 'https://qa.example,https://preview.example'},
    {'allowedOrigins': 'https://prod.example'},
])
def test_origin_delivery(context, monkeypatch, tmp_path):
    assembly = synthesize(context, monkeypatch, tmp_path)
    expected = context.get('allowedOrigins', '')
    functions = assembly.get_stack_by_name('LambdaStack').template['Resources']
    settings = {
        resource['Properties']['Handler']: resource['Properties']['Environment']['Variables']
        for resource in functions.values() if resource['Type'] == 'AWS::Lambda::Function'
    }
    assert settings['src.main.lambda_handler']['ALLOWED_ORIGINS'] == expected
    assert 'ALLOWED_ORIGINS' not in settings['src.services.ecs_manager.lambda_handler_cloudwatch_timeout_check']
    resources = assembly.get_stack_by_name('EcsStack').template['Resources']
    assert [
        entry['Value'] for resource in resources.values()
        if resource['Type'] == 'AWS::ECS::TaskDefinition'
        for container in resource['Properties']['ContainerDefinitions']
        for entry in container.get('Environment', []) if entry['Name'] == 'ALLOWED_ORIGINS'
    ] == [expected]


def test_reject_non_string(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match='allowedOrigins'):
        synthesize({'allowedOrigins': ['*']}, monkeypatch, tmp_path)