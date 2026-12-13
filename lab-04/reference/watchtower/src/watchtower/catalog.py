"""DynamoDB adapter for the camera and event catalogue.

Two access patterns drive the schema:

* show one camera by id, and list all cameras (Lab 01, Lab 04);
* show the events for one camera in reverse time order (Lab 06, Lab 07).

The second is why the events table has a composite GSI instead of relying on a
full scan that will cost more every month.
"""

from __future__ import annotations

import boto3
from botocore.exceptions import ClientError

from .config import Settings

EVENTS_INDEX = "camera_id-captured_at-index"

CAMERA_FIELDS = ("camera_id", "site_id", "name", "rtsp_url", "status")
EVENT_FIELDS = ("event_id", "camera_id", "captured_at", "label", "confidence")

_MISSING_TABLE_CODES = {"ResourceNotFoundException"}


def _require(item: dict, fields: tuple[str, ...], kind: str) -> None:
    missing = [field for field in fields if item.get(field) in (None, "")]
    if missing:
        raise ValueError(f"{kind} is missing required field(s): {', '.join(missing)}")


class Catalog:
    """Cameras and events, with validation at the boundary."""

    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("dynamodb", **self.settings.boto_kwargs())
        return self._client

    # -- tables ----------------------------------------------------------

    def table_exists(self, name: str) -> bool:
        try:
            self.client.describe_table(TableName=name)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in _MISSING_TABLE_CODES:
                return False
            raise

    def ensure_tables(self) -> list[str]:
        created: list[str] = []
        if not self.table_exists(self.settings.cameras_table):
            self._create_cameras_table()
            created.append(self.settings.cameras_table)
        if not self.table_exists(self.settings.events_table):
            self._create_events_table()
            created.append(self.settings.events_table)
        return created

    def _create_cameras_table(self) -> None:
        self.client.create_table(
            TableName=self.settings.cameras_table,
            AttributeDefinitions=[{"AttributeName": "camera_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "camera_id", "KeyType": "HASH"}],
            BillingMode="PAY_PER_REQUEST",
        )
        self.client.get_waiter("table_exists").wait(
            TableName=self.settings.cameras_table,
            WaiterConfig={"Delay": 0.2, "MaxAttempts": 25},
        )

    def _create_events_table(self) -> None:
        self.client.create_table(
            TableName=self.settings.events_table,
            AttributeDefinitions=[
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "camera_id", "AttributeType": "S"},
                {"AttributeName": "captured_at", "AttributeType": "S"},
            ],
            KeySchema=[{"AttributeName": "event_id", "KeyType": "HASH"}],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": EVENTS_INDEX,
                    "KeySchema": [
                        {"AttributeName": "camera_id", "KeyType": "HASH"},
                        {"AttributeName": "captured_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        self.client.get_waiter("table_exists").wait(
            TableName=self.settings.events_table,
            WaiterConfig={"Delay": 0.2, "MaxAttempts": 25},
        )

    def events_gsi_name(self) -> str | None:
        if not self.table_exists(self.settings.events_table):
            return None
        described = self.client.describe_table(TableName=self.settings.events_table)
        indexes = described["Table"].get("GlobalSecondaryIndexes", [])
        return indexes[0]["IndexName"] if indexes else None

    # -- cameras ---------------------------------------------------------

    def put_camera(self, camera: dict) -> dict:
        _require(camera, CAMERA_FIELDS, "camera")
        self.client.put_item(
            TableName=self.settings.cameras_table,
            Item=_typed(camera),
        )
        return camera

    def get_camera(self, camera_id: str) -> dict | None:
        response = self.client.get_item(
            TableName=self.settings.cameras_table,
            Key={"camera_id": {"S": camera_id}},
        )
        item = response.get("Item")
        return _plain(item) if item else None

    def list_cameras(self) -> list[dict]:
        items: list[dict] = []
        kwargs = {"TableName": self.settings.cameras_table}
        while True:
            page = self.client.scan(**kwargs)
            items.extend(_plain(item) for item in page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        return sorted(items, key=lambda item: item["camera_id"])

    # -- events ----------------------------------------------------------

    def put_event(self, event: dict) -> dict:
        _require(event, EVENT_FIELDS, "event")
        self.client.put_item(
            TableName=self.settings.events_table,
            Item=_typed(event),
        )
        return event

    def get_event(self, event_id: str) -> dict | None:
        response = self.client.get_item(
            TableName=self.settings.events_table,
            Key={"event_id": {"S": event_id}},
        )
        item = response.get("Item")
        return _plain(item) if item else None

    def events_for_camera(self, camera_id: str, limit: int = 50) -> list[dict]:
        response = self.client.query(
            TableName=self.settings.events_table,
            IndexName=EVENTS_INDEX,
            KeyConditionExpression="camera_id = :camera",
            ExpressionAttributeValues={":camera": {"S": camera_id}},
            ScanIndexForward=False,
            Limit=limit,
        )
        return [_plain(item) for item in response.get("Items", [])]

    def count(self, table: str) -> int:
        total = 0
        kwargs = {"TableName": table, "Select": "COUNT"}
        while True:
            page = self.client.scan(**kwargs)
            total += int(page.get("Count", 0))
            if "LastEvaluatedKey" not in page:
                return total
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def _typed(item: dict) -> dict:
    """Convert ordinary Python values into typed DynamoDB attribute values."""
    return {key: _typed_value(value) for key, value in item.items()}


def _typed_value(value):
    if isinstance(value, bool):
        return {"BOOL": value}
    if isinstance(value, (int, float)):
        return {"N": str(value)}
    if value is None:
        return {"NULL": True}
    if isinstance(value, list):
        return {"L": [_typed_value(entry) for entry in value]}
    if isinstance(value, dict):
        return {"M": {key: _typed_value(entry) for key, entry in value.items()}}
    return {"S": str(value)}


def _plain(item: dict) -> dict:
    """Flatten DynamoDB's typed attribute values into ordinary Python values."""
    return {key: _plain_value(value) for key, value in item.items()}


def _plain_value(value: dict):
    if "S" in value:
        return value["S"]
    if "N" in value:
        number = float(value["N"])
        return int(number) if number.is_integer() else number
    if "BOOL" in value:
        return value["BOOL"]
    if "NULL" in value:
        return None
    if "L" in value:
        return [_plain_value(entry) for entry in value["L"]]
    if "M" in value:
        return {key: _plain_value(entry) for key, entry in value["M"].items()}
    return value


__all__ = ["EVENTS_INDEX", "CAMERA_FIELDS", "EVENT_FIELDS", "Catalog"]
