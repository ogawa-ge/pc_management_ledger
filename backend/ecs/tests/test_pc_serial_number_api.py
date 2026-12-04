import json
from unittest.mock import Mock, patch

import pytest

from src.models.user import User
from src.services.gemini_service import _sanitize_specs_text
from src.services.idempotency_service import IdempotencyDecision
from src.services.pc_service import create_pc_transaction, find_pc_id_by_serial_number

HEADERS = {"Idempotency-Key": "36363636-3636-4363-8363-363636363636"}

STRUCTURED_SPECS = {
    "ownerId": "user-001",
    "pcType": "N",
    "pcName": "TEST-PC-01",
    "os": "Windows 11 Pro",
    "cpu": "Intel(R) Core(TM) i5-1235U",
    "memory": "16.0",
    "storage": "512.0",
    "model": "21AH",
}


@pytest.fixture
def existing_owner(user_repository_mock):
    user_repository_mock.get_user_by_id.return_value = User(
        user_id="user-001", name="Alice", email="alice@example.com", role="User"
    )


def _registered_serial_number(pc_create_mock):
    return pc_create_mock.call_args.kwargs.get("serial_number")


def test_serial_number_is_trimmed_and_passed_to_registration(
    api_client, existing_owner, pc_create_mock
):
    pc_create_mock.return_value = {"pcId": "N-006", "status": "success"}

    response = api_client.post(
        "/api/pcs",
        json={**STRUCTURED_SPECS, "serialNumber": " PF4ABCD1 "},
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert _registered_serial_number(pc_create_mock) == "PF4ABCD1"


@pytest.mark.parametrize("serial_number", [None, "", "   "])
def test_blank_serial_number_is_registered_as_unset(
    api_client, existing_owner, pc_create_mock, serial_number
):
    pc_create_mock.return_value = {"pcId": "N-006", "status": "success"}

    response = api_client.post(
        "/api/pcs",
        json={**STRUCTURED_SPECS, "serialNumber": serial_number},
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert "serial_number" not in pc_create_mock.call_args.kwargs


def test_omitted_serial_number_is_registered_as_unset(
    api_client, existing_owner, pc_create_mock
):
    pc_create_mock.return_value = {"pcId": "N-006", "status": "success"}

    response = api_client.post("/api/pcs", json=STRUCTURED_SPECS, headers=HEADERS)

    assert response.status_code == 200
    assert "serial_number" not in pc_create_mock.call_args.kwargs


def _saved_pc_item(client):
    transact_items = client.transact_write_items.call_args.kwargs["TransactItems"]
    return transact_items[0]["Put"]["Item"]


def test_create_transaction_saves_trimmed_serial_number():
    client = Mock()
    with patch("src.services.pc_service.generate_pc_id", return_value="N-006"):
        create_pc_transaction(
            "user-1", None, "N", "key", "owner", "started", client,
            model="21AH", serial_number=" PF4ABCD1 ",
        )

    assert _saved_pc_item(client)["serialNumber"] == {"S": "PF4ABCD1"}


def test_create_transaction_with_only_serial_number_still_extracts_specs_text():
    client = Mock()
    with patch("src.services.pc_service.parse_specs", return_value={"model": "Model"}) as parse_mock, patch(
        "src.services.pc_service.generate_pc_id", return_value="N-006"
    ):
        create_pc_transaction(
            "user-1", "specs", "N", "key", "owner", "started", client, serial_number="PF4ABCD1"
        )

    parse_mock.assert_called_once_with("specs")
    saved = _saved_pc_item(client)
    assert saved["model"] == {"S": "Model"}
    assert saved["serialNumber"] == {"S": "PF4ABCD1"}


def test_create_transaction_without_serial_number_does_not_save_attribute():
    client = Mock()
    with patch("src.services.pc_service.generate_pc_id", return_value="N-006"):
        create_pc_transaction("user-1", None, "N", "key", "owner", "started", client, model="21AH")

    assert "serialNumber" not in _saved_pc_item(client)


def test_bios_serial_number_is_removed_before_sending_to_gemini():
    pasted_terminal_output = json.dumps(
        {
            "WindowsProductName": "Microsoft Windows 11 Pro",
            "BiosSerialNumber": "DUMMY-SERIAL-0001",
            "ProcessorName": "Intel(R) Core(TM) i5-1235U",
        }
    )

    sanitized = json.loads(_sanitize_specs_text(pasted_terminal_output))

    assert "BiosSerialNumber" not in sanitized
    assert "DUMMY-SERIAL-0001" not in json.dumps(sanitized)
    assert sanitized["ProcessorName"] == "Intel(R) Core(TM) i5-1235U"


@pytest.fixture(autouse=True)
def serial_lookup_mock(monkeypatch):
    lookup_mock = Mock(return_value=None)
    monkeypatch.setattr("src.main.find_pc_id_by_serial_number", lookup_mock)
    return lookup_mock


def test_duplicate_serial_number_is_rejected_without_registration(
    api_client, existing_owner, pc_create_mock, serial_lookup_mock
):
    serial_lookup_mock.return_value = "N-005"

    response = api_client.post(
        "/api/pcs",
        json={**STRUCTURED_SPECS, "serialNumber": " pf4abcd1 "},
        headers=HEADERS,
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "duplicate_serial_number", "existingPcId": "N-005"}
    serial_lookup_mock.assert_called_once_with("pf4abcd1")
    pc_create_mock.assert_not_called()


def test_unique_serial_number_is_registered(
    api_client, existing_owner, pc_create_mock, serial_lookup_mock
):
    pc_create_mock.return_value = {"pcId": "N-006", "status": "success"}

    response = api_client.post(
        "/api/pcs",
        json={**STRUCTURED_SPECS, "serialNumber": "PF4ABCD1"},
        headers=HEADERS,
    )

    assert response.status_code == 200
    serial_lookup_mock.assert_called_once_with("PF4ABCD1")
    pc_create_mock.assert_called_once()


def test_blank_serial_number_skips_duplicate_lookup(
    api_client, existing_owner, pc_create_mock, serial_lookup_mock
):
    pc_create_mock.return_value = {"pcId": "N-006", "status": "success"}

    response = api_client.post(
        "/api/pcs",
        json={**STRUCTURED_SPECS, "serialNumber": "  "},
        headers=HEADERS,
    )

    assert response.status_code == 200
    serial_lookup_mock.assert_not_called()


def test_replayed_registration_returns_saved_response_before_duplicate_lookup(
    api_client, existing_owner, idempotency_service_mock, pc_create_mock, serial_lookup_mock
):
    idempotency_service_mock.claim.return_value = IdempotencyDecision(
        "REPLAY", response_status=200, response_body={"pcId": "N-005", "status": "success"}
    )
    serial_lookup_mock.return_value = "N-005"

    response = api_client.post(
        "/api/pcs",
        json={**STRUCTURED_SPECS, "serialNumber": "PF4ABCD1"},
        headers=HEADERS,
    )

    assert response.status_code == 200
    assert response.json() == {"pcId": "N-005", "status": "success"}
    serial_lookup_mock.assert_not_called()
    pc_create_mock.assert_not_called()


def _pcs_table(*pages):
    table = Mock()
    table.scan.side_effect = list(pages)
    return table


def test_lookup_matches_case_and_whitespace_insensitively_across_all_statuses_and_pages():
    table = _pcs_table(
        {
            "Items": [
                {"pcId": "N-001", "serialNumber": "OTHER-1"},
                {"pcId": "N-002"},
            ],
            "LastEvaluatedKey": {"pcId": "N-002"},
        },
        {"Items": [{"pcId": "D-003", "serialNumber": " pf4abcd1 ", "status": "Disposed"}]},
    )

    assert find_pc_id_by_serial_number("PF4ABCD1", table=table) == "D-003"
    first_scan = table.scan.call_args_list[0].kwargs
    assert "FilterExpression" not in first_scan
    assert table.scan.call_args_list[1].kwargs["ExclusiveStartKey"] == {"pcId": "N-002"}


def test_lookup_returns_smallest_management_number_when_multiple_match():
    table = _pcs_table(
        {
            "Items": [
                {"pcId": "N-010", "serialNumber": "PF4ABCD1"},
                {"pcId": "N-004", "serialNumber": "pf4abcd1"},
            ]
        }
    )

    assert find_pc_id_by_serial_number("PF4ABCD1", table=table) == "N-004"


def test_lookup_returns_none_when_no_pc_matches():
    table = _pcs_table({"Items": [{"pcId": "N-001", "serialNumber": "OTHER-1"}]})

    assert find_pc_id_by_serial_number("PF4ABCD1", table=table) is None
