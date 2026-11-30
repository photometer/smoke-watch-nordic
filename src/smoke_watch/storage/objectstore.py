"""S3-compatible object storage access."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, EndpointConnectionError

from smoke_watch.config import get_settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

_NOT_FOUND = {"404", "NoSuchKey", "NoSuchBucket", "NotFound"}


class StorageError(RuntimeError):
    """Object storage is unreachable or refused the request."""


def _error_code(err: Exception) -> str | None:
    """S3 error code of a ClientError; None for connection errors and the like."""
    return err.response["Error"]["Code"] if isinstance(err, ClientError) else None


def _storage_error(err: Exception, action: str) -> StorageError:
    """Turn a botocore error into a StorageError with an actionable message."""
    endpoint = get_settings().s3_endpoint_url
    if isinstance(err, EndpointConnectionError):
        return StorageError(
            f"Cannot {action}: object storage is not reachable at {endpoint}. Is it running?"
        )
    reason = _error_code(err) or type(err).__name__
    return StorageError(f"Cannot {action} at {endpoint}: {reason}. Check credentials and bucket.")


def _bucket() -> str:
    return get_settings().s3_bucket


@cache
def get_client() -> S3Client:
    """Build the S3 client once, on first use.

    Credentials come from AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY in the environment.
    """
    return boto3.client(
        "s3",
        endpoint_url=get_settings().s3_endpoint_url,
        config=Config(
            s3={"addressing_style": "path"},
            retries={"mode": "standard"},
        ),
    )


def ensure_bucket() -> None:
    """Create the bucket if it does not exist yet."""
    bucket = _bucket()

    try:
        get_client().head_bucket(Bucket=bucket)
        return
    except (ClientError, BotoCoreError) as err:
        if _error_code(err) not in _NOT_FOUND:
            raise _storage_error(err, f"access bucket '{bucket}'") from err

    get_client().create_bucket(Bucket=bucket)


def upload_file(local_path: Path, key: str) -> None:
    """Upload a file to the configured bucket under the given key."""
    get_client().upload_file(str(local_path), _bucket(), key)


def download_file(key: str, local_path: Path) -> None:
    """Download an object to a local path."""
    local_path.parent.mkdir(parents=True, exist_ok=True)
    get_client().download_file(_bucket(), key, str(local_path))


def exists(key: str) -> bool:
    """Return True if the object already exists."""
    try:
        get_client().head_object(Bucket=_bucket(), Key=key)
    except (ClientError, BotoCoreError) as err:
        if _error_code(err) in _NOT_FOUND:
            return False
        raise _storage_error(err, f"check object '{key}'") from err
    return True
