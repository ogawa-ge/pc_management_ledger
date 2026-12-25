import os
from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_iam as iam,
    Duration,
    aws_dynamodb as dynamodb,
    aws_secretsmanager as secretsmanager,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as apigwv2_integrations,
    aws_events as events,
    aws_events_targets as targets,
    Annotations,
    CfnOutput,
)
import aws_cdk.aws_lambda_python_alpha as lambda_python
from constructs import Construct

class LambdaStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, 
                 users_table=None, pcs_table=None, return_records_table=None, 
                 pc_usage_histories_table=None, system_activity_table=None,
                 allowed_origins: str = "", **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ログインを許可するメールドメイン（デプロイ時の環境変数から取得）
        # 未設定でもデプロイは続行する（他のスタックのデプロイを妨げないため）。空の場合、Lambda はログイン時のユーザー登録を拒否する
        allowed_email_domain = os.environ.get("ALLOWED_EMAIL_DOMAIN", "").strip()
        if not allowed_email_domain:
            Annotations.of(self).add_warning(
                "ALLOWED_EMAIL_DOMAIN が未設定です。このままデプロイすると、ログイン時のユーザー登録が失敗し、ログインできません。"
            )

        internal_proxy_key_id = self.node.try_get_context("internalProxyKeyId") or "current"
        if internal_proxy_key_id not in {"current", "next"}:
            raise ValueError("internalProxyKeyId must be 'current' or 'next'")

        internal_proxy_secret = secretsmanager.Secret.from_secret_name_v2(
            self, "InternalProxySecret", "InternalProxySigningSecret"
        )

        # Lambda関数を作成
        # プロジェクトルートからのパスを解決
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        lambda_src_dir = os.path.join(base_dir, "backend", "lambda")

        api_lambda = lambda_python.PythonFunction(
            self, "ApiLambda",
            entry=lambda_src_dir,  # lambda フォルダを指定。直下に requirements.txt がある
            index="src/main.py",   # エントリポイントのファイル
            handler="lambda_handler",
            runtime=_lambda.Runtime.PYTHON_3_12,
            timeout=Duration.seconds(30),
            environment={
                "USERS_TABLE_NAME": users_table.table_name if users_table else "Users",
                "PCS_TABLE_NAME": pcs_table.table_name if pcs_table else "PCs",
                "ALLOWED_EMAIL_DOMAIN": allowed_email_domain,
                "ALLOWED_ORIGINS": allowed_origins,
                "SYSTEM_ACTIVITY_TABLE_NAME": system_activity_table.table_name if system_activity_table else "SystemActivity",
                "ECS_CLUSTER_NAME": "PCManagementCluster",
                "ECS_SERVICE_NAME": "PCManagementService",
                "IDLE_TIMEOUT_SECONDS": "7200",
                "START_LOCK_SECONDS": "180",
                "RETRY_MAX_SECONDS": "180",
                "INTERNAL_PROXY_SECRET_ARN": internal_proxy_secret.secret_arn,
                "INTERNAL_PROXY_KEY_ID": internal_proxy_key_id,
            }
        )

        # シークレットへの読み取り権限を追加
        internal_proxy_secret.grant_read(api_lambda)

        # DynamoDBへのアクセス権限を追加
        if users_table:
            users_table.grant_read_write_data(api_lambda)
        if pcs_table:
            pcs_table.grant_read_write_data(api_lambda)
        if return_records_table:
            return_records_table.grant_read_write_data(api_lambda)
        if pc_usage_histories_table:
            pc_usage_histories_table.grant_read_write_data(api_lambda)
        if system_activity_table:
            system_activity_table.grant_read_write_data(api_lambda)

        # ECS 起動・停止および ENI 情報取得のための IAM 権限を追加
        api_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "ecs:ListTasks",
                    "ecs:DescribeTasks",
                    "ecs:DescribeServices",
                    "ecs:UpdateService",
                ],
                resources=["*"]
            )
        )

        api_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "ec2:DescribeNetworkInterfaces",
                ],
                resources=["*"]
            )
        )

        api_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:DescribeLogGroups",
                ],
                resources=["*"]
            )
        )

        # API Gateway (HTTP API) の作成
        http_api = apigwv2.HttpApi(
            self, "HttpApi",
            api_name="PCManagementHttpApi",
            description="HTTP API Gateway for Lambda FastAPI Integration"
        )

        # Lambda 統合の定義
        lambda_integration = apigwv2_integrations.HttpLambdaIntegration(
            "LambdaIntegration",
            handler=api_lambda
        )

        # デフォルトルート（すべてのパスとメソッド）を Lambda 統合へ向ける
        http_api.add_routes(
            path="/{proxy+}",
            methods=[apigwv2.HttpMethod.ANY],
            integration=lambda_integration
        )

        # API のベースパス（/）も Lambda 統合へ向ける（ヘルスチェックやルート用）
        http_api.add_routes(
            path="/",
            methods=[apigwv2.HttpMethod.ANY],
            integration=lambda_integration
        )

        # ECS自動スリープのためのタイムアウトチェック Lambda
        timeout_check_lambda = lambda_python.PythonFunction(
            self, "TimeoutCheckLambda",
            entry=lambda_src_dir,
            index="src/services/ecs_manager.py",
            handler="lambda_handler_cloudwatch_timeout_check",
            runtime=_lambda.Runtime.PYTHON_3_12,
            timeout=Duration.seconds(30),
            environment={
                "SYSTEM_ACTIVITY_TABLE_NAME": system_activity_table.table_name if system_activity_table else "SystemActivity",
                "ECS_CLUSTER_NAME": "PCManagementCluster",
                "ECS_SERVICE_NAME": "PCManagementService",
                "IDLE_TIMEOUT_SECONDS": "7200",
            },
        )

        # IAM権限の付与
        if system_activity_table:
            system_activity_table.grant_read_write_data(timeout_check_lambda)
        
        timeout_check_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "ecs:ListTasks",
                    "ecs:DescribeTasks",
                    "ecs:DescribeServices",
                    "ecs:UpdateService",
                ],
                resources=["*"]
            )
        )
        timeout_check_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["logs:DescribeLogGroups", "logs:CreateLogGroup"],
                resources=["*"]
            )
        )

        # 最大15分以内にアイドル条件を反映する EventBridge ルール
        rule = events.Rule(
            self, "EcsTimeoutCheckRule",
            schedule=events.Schedule.rate(Duration.minutes(15))
        )
        rule.add_target(targets.LambdaFunction(timeout_check_lambda))

        # デプロイ後にAPIのパブリックURLを出力する
        CfnOutput(
            self, "ApiUrl",
            value=http_api.api_endpoint,
            description="The URL of the API Gateway",
            export_name="PCManagementApiUrl"
        )

