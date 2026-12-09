from datetime import datetime
from unittest.mock import Mock

from boto3.dynamodb.conditions import Key

import src.db as db_module
from src.models.pc import Pc, PcRepository
from src.models.usage_history import UsageHistory, UsageHistoryRepository


def _sample_pc_dict(pc_id: str = "N-001") -> dict[str, str]:
    return {
        "pcId": pc_id,
        "ownerId": "user-001",
        "type": "Notebook",
        "status": "InUse",
        "pcName": "DEV-PC-01",
        "cpu": "Core i7",
        "memory": "16.0",
        "storage": "512.0",
        "os": "Windows 11 Pro",
        "manufacturer": "Lenovo",
        "model": "ThinkPad X1",
        "gpu": "Intel Iris Xe",
        "serialNumber": "SN-001",
        "createdAt": "2026-12-01T00:00:00+00:00",
        "updatedAt": "2026-12-01T00:00:00+00:00",
    }


def _sample_usage_history_dict(pc_id: str = "N-001") -> dict[str, str]:
    return {
        "id": "hist-001",
        "pcId": pc_id,
        "action": "registered",
        "userId": "user-001",
        "reason": "initial",
        "createdAt": "2026-12-01T00:00:00+00:00",
    }


def test_get_db_uses_pcs_table_name_and_repository_initializes_without_subscript_error(
    ecs_aws_clients, monkeypatch
):
    monkeypatch.delenv("PCS_TABLE_NAME", raising=False)
    table = db_module.get_db()
    ecs_aws_clients["dynamodb_resource"].Table.assert_called_with("PCs")
    assert table is ecs_aws_clients["tables"]["PCs"]

    repo = PcRepository()
    assert repo.table is ecs_aws_clients["tables"]["PCs"]


def test_get_db_respects_custom_pcs_table_name_env(monkeypatch):
    mock_resource = Mock()
    monkeypatch.setattr(db_module, "dynamodb", mock_resource)
    monkeypatch.setenv("PCS_TABLE_NAME", "CustomPCsTable")

    db_module.get_db()

    mock_resource.Table.assert_called_once_with("CustomPCsTable")


def test_pc_repository_create_pc_persists_camel_case_and_excludes_owner_name_and_none():
    table = Mock()
    repo = PcRepository(table=table)
    pc = Pc(
        pc_id="N-010",
        owner_id="user-001",
        owner_name="山田 太郎",
        type="Notebook",
        status="InUse",
        model="ThinkPad",
        gpu=None,
        created_at="2026-12-01T00:00:00+00:00",
        updated_at="2026-12-01T00:00:00+00:00",
    )

    returned = repo.create_pc(pc)

    assert returned is pc
    table.put_item.assert_called_once()
    saved_item = table.put_item.call_args.kwargs["Item"]
    assert saved_item["pcId"] == "N-010"
    assert saved_item["ownerId"] == "user-001"
    assert saved_item["createdAt"] == "2026-12-01T00:00:00+00:00"
    assert "pc_id" not in saved_item
    assert "owner_id" not in saved_item
    assert "ownerName" not in saved_item
    assert "owner_name" not in saved_item
    assert "gpu" not in saved_item


def test_pc_repository_get_pc_by_id_uses_pc_id_key_for_found_and_missing():
    table = Mock()
    repo = PcRepository(table=table)

    table.get_item.return_value = {"Item": _sample_pc_dict("N-001")}
    found = repo.get_pc_by_id("N-001")
    assert found is not None
    assert found.pc_id == "N-001"
    assert found.owner_id == "user-001"
    table.get_item.assert_called_once_with(Key={"pcId": "N-001"})

    table.get_item.reset_mock()
    table.get_item.return_value = {}
    assert repo.get_pc_by_id("N-999") is None
    table.get_item.assert_called_once_with(Key={"pcId": "N-999"})


def test_pc_repository_queries_and_scans_use_camel_case_keys_and_handle_empty_items():
    table = Mock()
    repo = PcRepository(table=table)

    table.query.return_value = {"Items": [_sample_pc_dict("N-001")]}
    by_owner = repo.get_pcs_by_owner_id("user-001")
    assert len(by_owner) == 1
    assert by_owner[0].pc_id == "N-001"
    table.query.assert_called_once_with(
        IndexName="ownerId-index",
        KeyConditionExpression=Key("ownerId").eq("user-001"),
    )

    table.query.reset_mock()
    table.query.return_value = {}
    by_status = repo.get_pcs_by_status("Unused")
    assert by_status == []
    table.query.assert_called_once_with(
        IndexName="status-index",
        KeyConditionExpression=Key("status").eq("Unused"),
    )

    table.scan.return_value = {"Items": [_sample_pc_dict("N-002")]}
    all_pcs = repo.get_all_pcs()
    assert len(all_pcs) == 1
    assert all_pcs[0].pc_id == "N-002"


def test_pc_repository_update_pc_uses_pc_id_key_does_not_mutate_input_and_deduplicates_utc_updated_at():
    table = Mock()
    repo = PcRepository(table=table)
    updated_attrs = {**_sample_pc_dict("N-001"), "pcName": "UPDATED-PC", "memory": "32.0"}
    table.update_item.return_value = {"Attributes": updated_attrs}

    input_data = {
        "pc_name": "UPDATED-PC",
        "memory": "32.0",
        "pc_id": "SHOULD-IGNORE",
        "pcId": "SHOULD-IGNORE",
        "owner_name": "SHOULD-IGNORE",
        "ownerName": "SHOULD-IGNORE",
        "updated_at": "1999-01-01T00:00:00",
        "updatedAt": "1999-01-01T00:00:00",
        "gpu": None,
    }
    original_snapshot = dict(input_data)

    result = repo.update_pc("N-001", input_data)

    assert input_data == original_snapshot
    assert result is not None
    assert result.pc_name == "UPDATED-PC"

    call_kwargs = table.update_item.call_args.kwargs
    assert call_kwargs["Key"] == {"pcId": "N-001"}
    assert call_kwargs["ReturnValues"] == "ALL_NEW"

    attr_names = list(call_kwargs["ExpressionAttributeNames"].values())
    assert attr_names.count("updatedAt") == 1
    assert set(attr_names) == {"pcName", "memory", "updatedAt"}

    name_to_val = {
        call_kwargs["ExpressionAttributeNames"][f"#f{idx}"]: call_kwargs[
            "ExpressionAttributeValues"
        ][f":v{idx}"]
        for idx in range(len(attr_names))
    }
    assert name_to_val["pcName"] == "UPDATED-PC"
    assert name_to_val["memory"] == "32.0"
    parsed_updated_at = datetime.fromisoformat(name_to_val["updatedAt"])
    assert parsed_updated_at.tzinfo is not None

    table.update_item.return_value = {}
    assert repo.update_pc("N-001", {"model": "X1"}) is None


def test_pc_repository_delete_pc_uses_pc_id_key():
    table = Mock()
    repo = PcRepository(table=table)

    assert repo.delete_pc("N-001") is True
    table.delete_item.assert_called_once_with(Key={"pcId": "N-001"})


def test_usage_history_repository_persists_and_queries_with_camel_case_identifiers():
    table = Mock()
    repo = UsageHistoryRepository(table=table)
    record = UsageHistory(
        id="hist-001",
        pc_id="N-001",
        action="registered",
        user_id="user-001",
        old_status=None,
        created_at="2026-12-01T00:00:00+00:00",
    )

    created = repo.create_record(record)
    assert created is record
    saved = table.put_item.call_args.kwargs["Item"]
    assert saved["pcId"] == "N-001"
    assert saved["userId"] == "user-001"
    assert saved["createdAt"] == "2026-12-01T00:00:00+00:00"
    assert "pc_id" not in saved
    assert "user_id" not in saved
    assert "oldStatus" not in saved

    table.query.return_value = {"Items": [_sample_usage_history_dict("N-001")]}
    by_pc = repo.get_by_pc_id("N-001")
    assert len(by_pc) == 1
    assert by_pc[0].pc_id == "N-001"
    assert by_pc[0].user_id == "user-001"
    table.query.assert_called_once_with(
        KeyConditionExpression="pcId = :pcId",
        ExpressionAttributeValues={":pcId": "N-001"},
    )

    table.scan.return_value = {"Items": [_sample_usage_history_dict("N-001")]}
    by_user = repo.get_by_user_id("user-001")
    assert len(by_user) == 1
    assert by_user[0].user_id == "user-001"
    table.scan.assert_called_once_with(
        FilterExpression="userId = :userId",
        ExpressionAttributeValues={":userId": "user-001"},
    )

    table.scan.reset_mock()
    table.scan.return_value = {"Items": [_sample_usage_history_dict("N-002")]}
    all_records = repo.get_all()
    assert len(all_records) == 1
    assert all_records[0].pc_id == "N-002"
    table.scan.assert_called_once_with()
