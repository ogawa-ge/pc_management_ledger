import json
from unittest.mock import Mock, patch

import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException

from src.main import (
    RequestPrincipal,
    app,
    get_idempotency_service,
    get_request_principal,
)
from src.models.user import User
from src.services.idempotency_service import IdempotencyDecision
from src.services.pc_service import update_pc_info_transaction

KEY = "33333333-3333-4333-8333-333333333333"


def _make_pc_item(
    pc_id: str = "N-001",
    *,
    status: str = "InUse",
    owner_id: str | None = "user-001",
):
    item = {
        "pcId": pc_id,
        "type": "Notebook",
        "status": status,
        "pcName": "DEV-PC-01",
        "cpu": "Intel Core i7-13700H",
        "memory": "16.0",
        "storage": "512.0",
        "os": "Microsoft Windows 11 Pro",
        "manufacturer": "Lenovo",
        "model": "ThinkPad X1 Carbon",
        "gpu": "Intel Iris Xe",
        "serialNumber": "SN-0001",
        "createdAt": "2026-04-14T00:00:00",
        "updatedAt": "2026-11-19T00:00:00",
    }
    if owner_id is not None:
        item["ownerId"] = owner_id
    return item


def _valid_payload(**overrides):
    payload = {
        "pcName": "  DEV-PC-01-NEW  ",
        "os": "Microsoft Windows 11 Pro",
        "cpu": "Intel Core i7-13700H",
        "memory": "32.0",
        "storage": "1024.0",
        "model": "ThinkPad X1 Carbon Gen 11",
        "serialNumber": "SN-9999",
        "manufacturer": "LENOVO",
        "gpu": "NVIDIA RTX",
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize("status", ["InUse", "Unused", "PendingDisposal", "Disposed"])
def test_admin_can_update_any_pc_regardless_of_owner_or_status(
    api_client, ecs_aws_clients, user_repository_mock, idempotency_service_mock, monkeypatch, status
):
    pcs_table = ecs_aws_clients["tables"]["PCs"]
    pcs_table.get_item.return_value = {
        "Item": _make_pc_item("N-001", status=status, owner_id="other-user")
    }
    user_repository_mock.get_user_by_id.return_value = User(
        user_id="other-user", name="佐藤 花子", email="sato@example.com", role="User"
    )
    tx_mock = Mock(
        return_value={
            **_make_pc_item("N-001", status=status, owner_id="other-user"),
            "pcName": "DEV-PC-01-NEW",
            "ownerName": "佐藤 花子" if status == "InUse" else None,
            "updatedAt": "2026-12-03T00:00:00",
        }
    )
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    response = api_client.patch(
        "/api/pcs/N-001",
        json=_valid_payload(),
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 200
    assert response.json()["pcName"] == "DEV-PC-01-NEW"
    idempotency_service_mock.claim.assert_called_once()
    tx_mock.assert_called_once()
    kwargs = tx_mock.call_args.kwargs
    assert kwargs["is_admin"] is True
    assert kwargs["actor_user_id"] == "admin-001"
    assert kwargs["set_fields"]["pcName"] == "DEV-PC-01-NEW"
    assert kwargs["remove_fields"] == []


def test_general_user_can_update_own_in_use_pc_including_no_change_save(
    api_client, ecs_aws_clients, user_repository_mock, monkeypatch
):
    app.dependency_overrides[get_request_principal] = lambda: RequestPrincipal(
        user_id="user-001", role="User"
    )
    existing = _make_pc_item("N-001", status="InUse", owner_id="user-001")
    ecs_aws_clients["tables"]["PCs"].get_item.return_value = {"Item": existing}
    user_repository_mock.get_user_by_id.return_value = User(
        user_id="user-001", name="山田 太郎", email="yamada@example.com", role="User"
    )
    tx_mock = Mock(return_value={**existing, "ownerName": "山田 太郎", "updatedAt": "2026-12-03T01:00:00"})
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    no_change_payload = {
        "pcName": existing["pcName"],
        "os": existing["os"],
        "cpu": existing["cpu"],
        "memory": existing["memory"],
        "storage": existing["storage"],
        "model": existing["model"],
        "serialNumber": existing["serialNumber"],
        "manufacturer": existing["manufacturer"],
        "gpu": existing["gpu"],
    }
    response = api_client.patch(
        "/api/pcs/N-001",
        json=no_change_payload,
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 200
    assert response.json()["updatedAt"] == "2026-12-03T01:00:00"
    tx_mock.assert_called_once()
    assert tx_mock.call_args.kwargs["is_admin"] is False
    assert tx_mock.call_args.kwargs["actor_user_id"] == "user-001"


@pytest.mark.parametrize(
    ("owner_id", "status"),
    [
        ("other-user", "InUse"),
        (None, "Unused"),
        ("user-001", "Unused"),
        ("user-001", "PendingDisposal"),
        ("user-001", "Disposed"),
    ],
)
def test_general_user_cannot_update_other_or_non_in_use_pc(
    api_client, ecs_aws_clients, idempotency_service_mock, monkeypatch, owner_id, status
):
    app.dependency_overrides[get_request_principal] = lambda: RequestPrincipal(
        user_id="user-001", role="User"
    )
    ecs_aws_clients["tables"]["PCs"].get_item.return_value = {
        "Item": _make_pc_item("N-001", status=status, owner_id=owner_id)
    }
    tx_mock = Mock()
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    response = api_client.patch(
        "/api/pcs/N-001",
        json=_valid_payload(),
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 403
    tx_mock.assert_not_called()
    idempotency_service_mock.claim.assert_not_called()


def test_unauthenticated_update_is_rejected_with_401(unauthenticated_client, monkeypatch):
    tx_mock = Mock()
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    response = unauthenticated_client.patch(
        "/api/pcs/N-001",
        json=_valid_payload(),
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 401
    tx_mock.assert_not_called()


@pytest.mark.parametrize(
    ("field_name", "expected_label"),
    [
        ("pcName", "PC名"),
        ("os", "OS"),
        ("cpu", "CPU"),
        ("memory", "メモリ"),
        ("storage", "ストレージ"),
        ("model", "モデル"),
        ("serialNumber", "シリアル番号"),
    ],
)
@pytest.mark.parametrize("bad_value", ["", "   ", None])
def test_missing_or_blank_required_field_returns_400_without_db_or_claim(
    api_client, ecs_aws_clients, idempotency_service_mock, monkeypatch, field_name, expected_label, bad_value
):
    tx_mock = Mock()
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    response = api_client.patch(
        "/api/pcs/N-001",
        json=_valid_payload(**{field_name: bad_value}),
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 400
    assert expected_label in response.json()["detail"]
    ecs_aws_clients["tables"]["PCs"].get_item.assert_not_called()
    idempotency_service_mock.claim.assert_not_called()
    tx_mock.assert_not_called()


def test_update_returns_404_when_pc_not_found_without_claim(
    api_client, ecs_aws_clients, idempotency_service_mock, monkeypatch
):
    ecs_aws_clients["tables"]["PCs"].get_item.return_value = {}
    tx_mock = Mock()
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    response = api_client.patch(
        "/api/pcs/N-999",
        json=_valid_payload(),
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "PC not found: N-999"
    idempotency_service_mock.claim.assert_not_called()
    tx_mock.assert_not_called()


def test_optional_fields_empty_or_null_become_remove_fields_and_immutable_fields_are_ignored(
    api_client, ecs_aws_clients, user_repository_mock, monkeypatch
):
    ecs_aws_clients["tables"]["PCs"].get_item.return_value = {
        "Item": _make_pc_item("N-001", status="InUse", owner_id="user-001")
    }
    user_repository_mock.get_user_by_id.return_value = User(
        user_id="user-001", name="山田 太郎", email="yamada@example.com", role="User"
    )
    tx_mock = Mock(return_value={**_make_pc_item("N-001"), "ownerName": "山田 太郎"})
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    payload = _valid_payload(
        manufacturer="   ",
        gpu=None,
        pcId="D-999",
        ownerId="attacker",
        type="Desktop",
        status="Disposed",
        createdAt="1999-01-01T00:00:00",
        updatedAt="1999-01-01T00:00:00",
    )
    response = api_client.patch(
        "/api/pcs/N-001",
        json=payload,
        headers={"Idempotency-Key": KEY},
    )

    assert response.status_code == 200
    kwargs = tx_mock.call_args.kwargs
    assert kwargs["remove_fields"] == ["manufacturer", "gpu"]
    for protected in ("pcId", "ownerId", "type", "status", "createdAt", "updatedAt"):
        assert protected not in kwargs["set_fields"]
        assert protected not in kwargs["remove_fields"]


def test_update_idempotency_replay_conflict_processing_and_invalid_key(
    api_client, ecs_aws_clients, monkeypatch
):
    ecs_aws_clients["tables"]["PCs"].get_item.return_value = {
        "Item": _make_pc_item("N-001", status="InUse", owner_id="user-001")
    }
    tx_mock = Mock()
    monkeypatch.setattr("src.main.update_pc_info_transaction", tx_mock)

    missing_key = api_client.patch("/api/pcs/N-001", json=_valid_payload())
    invalid_key = api_client.patch(
        "/api/pcs/N-001", json=_valid_payload(), headers={"Idempotency-Key": "invalid"}
    )
    assert missing_key.status_code == 400
    assert invalid_key.status_code == 400

    replay_service = Mock()
    replay_body = {**_make_pc_item("N-001"), "ownerName": "山田 太郎"}
    replay_service.claim.return_value = IdempotencyDecision(
        "REPLAY", response_status=200, response_body=replay_body
    )
    app.dependency_overrides[get_idempotency_service] = lambda: replay_service
    replay_res = api_client.patch(
        "/api/pcs/N-001", json=_valid_payload(), headers={"Idempotency-Key": KEY}
    )
    assert replay_res.status_code == 200
    assert replay_res.headers["Idempotency-Replayed"] == "true"
    assert replay_res.json() == replay_body

    conflict_service = Mock()
    conflict_service.claim.return_value = IdempotencyDecision("CONFLICT")
    app.dependency_overrides[get_idempotency_service] = lambda: conflict_service
    conflict_res = api_client.patch(
        "/api/pcs/N-001", json=_valid_payload(), headers={"Idempotency-Key": KEY}
    )
    assert conflict_res.status_code == 409

    processing_service = Mock()
    processing_service.claim.return_value = IdempotencyDecision("PROCESSING")
    app.dependency_overrides[get_idempotency_service] = lambda: processing_service
    proc_res = api_client.patch(
        "/api/pcs/N-001", json=_valid_payload(), headers={"Idempotency-Key": KEY}
    )
    assert proc_res.status_code == 409
    assert proc_res.headers["Retry-After"] == "3"
    tx_mock.assert_not_called()


def test_update_pc_info_transaction_builds_atomic_update_remove_history_and_idempotency():
    client = Mock()
    current = _make_pc_item("N-001", status="InUse", owner_id="user-001")
    set_fields = {
        "pcName": "DEV-PC-02",
        "os": "Windows 11 Pro",
        "cpu": "Core i9",
        "memory": "32.0",
        "storage": "1024.0",
        "model": "ThinkPad Z16",
        "serialNumber": "SN-NEW",
    }
    remove_fields = ["manufacturer", "gpu"]

    with patch("src.services.pc_service.IdempotencyService") as idemp_cls:
        idemp_cls.return_value.success_update.side_effect = (
            lambda key, owner_req, started, code, body: {
                "Update": {
                    "TableName": "SystemActivity",
                    "Key": {"entityId": {"S": f"request#{key}"}},
                    "ConditionExpression": "#status=:p AND ownerRequestId=:owner AND startedAt=:started",
                    "ExpressionAttributeValues": {
                        ":body": {"S": json.dumps(body, ensure_ascii=False)}
                    },
                }
            }
        )
        result = update_pc_info_transaction(
            current_item=current,
            actor_user_id="user-001",
            is_admin=False,
            set_fields=set_fields,
            remove_fields=remove_fields,
            owner_name="山田 太郎",
            idempotency_key=KEY,
            owner_request_id="req-001",
            started_at="2026-12-03T00:00:00+00:00",
            client=client,
        )

    items = client.transact_write_items.call_args.kwargs["TransactItems"]
    assert len(items) == 3

    pc_update = items[0]["Update"]
    assert pc_update["Key"] == {"pcId": {"S": "N-001"}}
    assert "SET #updatedAt=:updatedAt" in pc_update["UpdateExpression"]
    assert " REMOVE #r0, #r1" in pc_update["UpdateExpression"]
    assert pc_update["ExpressionAttributeNames"]["#r0"] == "manufacturer"
    assert pc_update["ExpressionAttributeNames"]["#r1"] == "gpu"
    assert (
        pc_update["ConditionExpression"]
        == "attribute_exists(pcId) AND ownerId = :actor AND #status = :inUse"
    )

    history_put = items[1]["Put"]
    assert history_put["TableName"] == "PCUsageHistories"
    assert history_put["Item"]["pcId"] == {"S": "N-001"}
    assert history_put["Item"]["userId"] == {"S": "user-001"}
    assert history_put["Item"]["status"] == {"S": "InUse"}
    assert history_put["Item"]["reason"] == {"S": "info_updated"}
    assert history_put["Item"]["date"] == pc_update["ExpressionAttributeValues"][":updatedAt"]

    assert result["pcId"] == "N-001"
    assert result["ownerId"] == "user-001"
    assert result["ownerName"] == "山田 太郎"
    assert result["type"] == "Notebook"
    assert result["status"] == "InUse"
    assert result["createdAt"] == "2026-04-14T00:00:00"
    assert result["pcName"] == "DEV-PC-02"
    assert result["manufacturer"] is None
    assert result["gpu"] is None
    assert result["updatedAt"] == history_put["Item"]["date"]["S"]
    assert json.loads(items[2]["Update"]["ExpressionAttributeValues"][":body"]["S"]) == result


def test_update_pc_info_transaction_admin_uses_exists_condition_and_maps_cancellation_reasons():
    current = _make_pc_item("N-001", status="Disposed", owner_id="user-001")
    set_fields = {
        "pcName": "DEV-PC-02",
        "os": "Windows 11 Pro",
        "cpu": "Core i9",
        "memory": "32.0",
        "storage": "1024.0",
        "model": "ThinkPad Z16",
        "serialNumber": "SN-NEW",
    }

    admin_ok_client = Mock()
    update_pc_info_transaction(
        current_item=current,
        actor_user_id="admin-001",
        is_admin=True,
        set_fields=set_fields,
        remove_fields=[],
        owner_name=None,
        idempotency_key=KEY,
        owner_request_id="req-001",
        started_at="2026-12-03T00:00:00+00:00",
        client=admin_ok_client,
    )
    admin_items = admin_ok_client.transact_write_items.call_args.kwargs["TransactItems"]
    assert admin_items[0]["Update"]["ConditionExpression"] == "attribute_exists(pcId)"
    assert admin_items[1]["Put"]["Item"]["userId"] == {"S": "admin-001"}

    pc_condition_failed = ClientError(
        {
            "Error": {"Code": "TransactionCanceledException", "Message": "cancelled"},
            "CancellationReasons": [
                {"Code": "ConditionalCheckFailed"},
                {"Code": "None"},
                {"Code": "None"},
            ],
        },
        "TransactWriteItems",
    )

    user_fail_client = Mock()
    user_fail_client.transact_write_items.side_effect = pc_condition_failed
    with pytest.raises(HTTPException) as user_exc:
        update_pc_info_transaction(
            current_item=_make_pc_item("N-001", status="InUse", owner_id="user-001"),
            actor_user_id="user-001",
            is_admin=False,
            set_fields=set_fields,
            remove_fields=[],
            owner_name="山田 太郎",
            idempotency_key=KEY,
            owner_request_id="req-001",
            started_at="2026-12-03T00:00:00+00:00",
            client=user_fail_client,
        )
    assert user_exc.value.status_code == 403

    admin_fail_client = Mock()
    admin_fail_client.transact_write_items.side_effect = pc_condition_failed
    with pytest.raises(HTTPException) as admin_exc:
        update_pc_info_transaction(
            current_item=current,
            actor_user_id="admin-001",
            is_admin=True,
            set_fields=set_fields,
            remove_fields=[],
            owner_name=None,
            idempotency_key=KEY,
            owner_request_id="req-001",
            started_at="2026-12-03T00:00:00+00:00",
            client=admin_fail_client,
        )
    assert admin_exc.value.status_code == 404

    idemp_fence_failed = ClientError(
        {
            "Error": {"Code": "TransactionCanceledException", "Message": "cancelled"},
            "CancellationReasons": [
                {"Code": "None"},
                {"Code": "None"},
                {"Code": "ConditionalCheckFailed"},
            ],
        },
        "TransactWriteItems",
    )
    fence_fail_client = Mock()
    fence_fail_client.transact_write_items.side_effect = idemp_fence_failed
    with pytest.raises(ClientError):
        update_pc_info_transaction(
            current_item=current,
            actor_user_id="admin-001",
            is_admin=True,
            set_fields=set_fields,
            remove_fields=[],
            owner_name=None,
            idempotency_key=KEY,
            owner_request_id="req-001",
            started_at="2026-12-03T00:00:00+00:00",
            client=fence_fail_client,
        )
