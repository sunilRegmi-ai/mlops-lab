"""SQS adapter: one work queue with a dead-letter queue.

The DLQ is not decoration. It is the reason a poison frame in Lab 02 does not
block the pipeline forever, and the reason Lab 06 has something to alert on.
"""

from __future__ import annotations

import json

import boto3
from botocore.exceptions import ClientError

from .config import Settings

_MISSING_QUEUE_CODES = {"QueueDoesNotExist", "AWS.SimpleQueueService.NonExistentQueue"}


class EventBus:
    """Thin wrapper around the queue operations the platform uses."""

    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("sqs", **self.settings.boto_kwargs())
        return self._client

    # -- queues ----------------------------------------------------------

    def queue_url(self, name: str) -> str | None:
        try:
            return self.client.get_queue_url(QueueName=name)["QueueUrl"]
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in _MISSING_QUEUE_CODES:
                return None
            raise

    def queue_arn(self, url: str) -> str:
        attributes = self.client.get_queue_attributes(
            QueueUrl=url,
            AttributeNames=["QueueArn"],
        )
        return attributes["Attributes"]["QueueArn"]

    def ensure_queues(self) -> dict[str, str]:
        """Create the DLQ and the main queue; return both URLs.

        The redrive policy is applied on the main queue only, and re-applying it
        is harmless, so a partially created stack converges on a second run.
        """
        dlq_url = self.queue_url(self.settings.frame_dlq)
        if dlq_url is None:
            dlq_url = self.client.create_queue(QueueName=self.settings.frame_dlq)["QueueUrl"]

        redrive = json.dumps(
            {
                "deadLetterTargetArn": self.queue_arn(dlq_url),
                "maxReceiveCount": "5",
            }
        )
        queue_url = self.queue_url(self.settings.frame_queue)
        if queue_url is None:
            queue_url = self.client.create_queue(
                QueueName=self.settings.frame_queue,
                Attributes={"RedrivePolicy": redrive},
            )["QueueUrl"]
        else:
            self.client.set_queue_attributes(
                QueueUrl=queue_url,
                Attributes={"RedrivePolicy": redrive},
            )
        return {"queue": queue_url, "dlq": dlq_url}

    # -- messages --------------------------------------------------------

    def send(self, body: dict, delay_seconds: int = 0) -> str:
        response = self.client.send_message(
            QueueUrl=self.require_url(self.settings.frame_queue),
            MessageBody=json.dumps(body, sort_keys=True),
            DelaySeconds=delay_seconds,
        )
        return response["MessageId"]

    def receive(self, max_messages: int = 1, wait_seconds: int = 0) -> list[dict]:
        response = self.client.receive_message(
            QueueUrl=self.require_url(self.settings.frame_queue),
            MaxNumberOfMessages=max_messages,
            WaitTimeSeconds=wait_seconds,
            AttributeNames=["All"],
        )
        return [
            {
                "message_id": message["MessageId"],
                "receipt_handle": message["ReceiptHandle"],
                "body": message["Body"],
            }
            for message in response.get("Messages", [])
        ]

    def delete(self, receipt_handle: str) -> None:
        self.client.delete_message(
            QueueUrl=self.require_url(self.settings.frame_queue),
            ReceiptHandle=receipt_handle,
        )

    def depth(self) -> int:
        """Number of messages visible right now."""
        response = self.client.get_queue_attributes(
            QueueUrl=self.require_url(self.settings.frame_queue),
            AttributeNames=["ApproximateNumberOfMessages"],
        )
        return int(response["Attributes"].get("ApproximateNumberOfMessages", "0"))

    def redrive_policy(self, url: str | None = None) -> dict:
        response = self.client.get_queue_attributes(
            QueueUrl=url or self.require_url(self.settings.frame_queue),
            AttributeNames=["RedrivePolicy"],
        )
        raw = response["Attributes"].get("RedrivePolicy")
        return json.loads(raw) if raw else {}

    def drain(self) -> int:
        """Remove every visible message; return how many were removed."""
        removed = 0
        while True:
            messages = self.receive(max_messages=10)
            if not messages:
                return removed
            for message in messages:
                self.delete(message["receipt_handle"])
                removed += 1

    def require_url(self, name: str) -> str:
        url = self.queue_url(name)
        if url is None:
            raise RuntimeError(f"queue {name!r} does not exist; run 'make bootstrap' first")
        return url
