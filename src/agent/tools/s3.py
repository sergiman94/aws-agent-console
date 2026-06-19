"""S3 tools — list buckets and objects, inspect bucket config (read-only)."""

import os
import boto3
from src.agent.tools.registry import tool


def _session():
    return boto3.Session(
        profile_name=os.getenv("AWS_PROFILE", "pharos"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )


def _human_size(size_bytes):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


@tool(
    name="list_s3_buckets",
    description="List all S3 buckets in the account with their creation dates and regions.",
    parameters={},
)
def list_s3_buckets() -> str:
    s3 = _session().client("s3")
    resp = s3.list_buckets()

    buckets = resp.get("Buckets", [])
    if not buckets:
        return "No S3 buckets found."

    header = "Bucket Name | Region | Created"
    lines = [header, "-" * 70]

    for b in buckets:
        try:
            loc = s3.get_bucket_location(Bucket=b["Name"])
            region = loc.get("LocationConstraint") or "us-east-1"
        except Exception:
            region = "unknown"

        lines.append(f"{b['Name']} | {region} | {b['CreationDate']}")

    return "\n".join(lines)


@tool(
    name="list_s3_objects",
    description="List objects in an S3 bucket. Optionally filter by prefix.",
    parameters={
        "bucket": {"type": "string", "description": "Bucket name"},
        "prefix": {"type": "string", "description": "Key prefix filter. Default: empty (list all)."},
        "max_keys": {"type": "string", "description": "Max objects to return. Default: '20'."},
    },
)
def list_s3_objects(bucket: str, prefix: str = "", max_keys: str = "20") -> str:
    s3 = _session().client("s3")

    kwargs = {"Bucket": bucket, "MaxKeys": int(max_keys)}
    if prefix.strip():
        kwargs["Prefix"] = prefix.strip()

    resp = s3.list_objects_v2(**kwargs)

    objects = resp.get("Contents", [])
    if not objects:
        return f"No objects found in s3://{bucket}/{prefix}"

    header = "Key | Size | Last Modified"
    lines = [header, "-" * 80]

    for obj in objects:
        lines.append(f"{obj['Key']} | {_human_size(obj['Size'])} | {obj['LastModified']}")

    if resp.get("IsTruncated"):
        lines.append(f"\n(results truncated, showing {len(objects)} of {resp.get('KeyCount', '?')}+ objects)")

    return "\n".join(lines)


@tool(
    name="get_s3_bucket_info",
    description="Get configuration details for an S3 bucket (versioning, encryption, policy, tags).",
    parameters={
        "bucket": {"type": "string", "description": "Bucket name"}
    },
)
def get_s3_bucket_info(bucket: str) -> str:
    s3 = _session().client("s3")
    info = [f"Bucket: {bucket}"]

    try:
        v = s3.get_bucket_versioning(Bucket=bucket)
        info.append(f"Versioning: {v.get('Status', 'Disabled')}")
    except Exception:
        info.append("Versioning: unable to retrieve")

    try:
        enc = s3.get_bucket_encryption(Bucket=bucket)
        rules = enc["ServerSideEncryptionConfiguration"]["Rules"]
        algo = rules[0]["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"]
        info.append(f"Encryption: {algo}")
    except Exception:
        info.append("Encryption: none or unable to retrieve")

    try:
        policy = s3.get_bucket_policy(Bucket=bucket)
        info.append(f"Policy: {policy['Policy'][:500]}")
    except Exception:
        info.append("Policy: none")

    try:
        tags = s3.get_bucket_tagging(Bucket=bucket)
        tag_str = ", ".join(f"{t['Key']}={t['Value']}" for t in tags["TagSet"])
        info.append(f"Tags: {tag_str}")
    except Exception:
        info.append("Tags: none")

    return "\n".join(info)
