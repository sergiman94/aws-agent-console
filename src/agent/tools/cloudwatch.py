"""CloudWatch tools — alarms, metrics, and logs (read-only)."""

import os
import json
from datetime import datetime, timedelta, timezone
import boto3
from src.agent.tools.registry import tool


def _session():
    return boto3.Session(
        profile_name=os.getenv("AWS_PROFILE", "pharos"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )


@tool(
    name="get_cloudwatch_alarms",
    description="List CloudWatch alarms. Optionally filter by state (OK, ALARM, INSUFFICIENT_DATA).",
    parameters={
        "state_filter": {"type": "string", "description": "Filter by alarm state. Leave empty for all."}
    },
)
def get_cloudwatch_alarms(state_filter: str = "") -> str:
    cw = _session().client("cloudwatch")

    kwargs = {}
    if state_filter.strip():
        kwargs["StateValue"] = state_filter.strip().upper()

    resp = cw.describe_alarms(**kwargs)

    alarms = resp.get("MetricAlarms", [])
    if not alarms:
        return "No CloudWatch alarms found." + (f" (filter: state={state_filter})" if state_filter else "")

    header = "Alarm Name | State | Metric | Namespace | Threshold"
    lines = [header, "-" * 100]

    for a in alarms:
        lines.append(
            f"{a['AlarmName']} | {a['StateValue']} | {a.get('MetricName', '-')} | "
            f"{a.get('Namespace', '-')} | {a.get('ComparisonOperator', '')} {a.get('Threshold', '-')}"
        )

    return "\n".join(lines)


@tool(
    name="get_cloudwatch_metrics",
    description="Get CloudWatch metric statistics. Namespace examples: AWS/EC2, AWS/Lambda, AWS/S3, AWS/RDS.",
    parameters={
        "namespace": {"type": "string", "description": "Metric namespace, e.g. 'AWS/EC2'"},
        "metric_name": {"type": "string", "description": "Metric name, e.g. 'CPUUtilization'"},
        "dimensions": {"type": "string", "description": "JSON dimensions, e.g. '[{\"Name\":\"InstanceId\",\"Value\":\"i-123\"}]'. Default: none."},
        "hours": {"type": "string", "description": "Lookback hours. Default: '3'."},
        "period": {"type": "string", "description": "Aggregation period in seconds. Default: '300'."},
    },
)
def get_cloudwatch_metrics(
    namespace: str,
    metric_name: str,
    dimensions: str = "[]",
    hours: str = "3",
    period: str = "300",
) -> str:
    cw = _session().client("cloudwatch")

    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=int(hours))

    dims = json.loads(dimensions) if dimensions.strip() else []

    resp = cw.get_metric_statistics(
        Namespace=namespace,
        MetricName=metric_name,
        Dimensions=dims,
        StartTime=start,
        EndTime=end,
        Period=int(period),
        Statistics=["Average", "Maximum", "Minimum"],
    )

    points = sorted(resp.get("Datapoints", []), key=lambda p: p["Timestamp"])

    if not points:
        return f"No datapoints for {namespace}/{metric_name} in the last {hours} hours."

    header = "Timestamp | Average | Max | Min"
    lines = [f"Metric: {namespace}/{metric_name}", header, "-" * 70]

    for p in points:
        ts = p["Timestamp"].strftime("%Y-%m-%d %H:%M")
        lines.append(f"{ts} | {p['Average']:.2f} | {p['Maximum']:.2f} | {p['Minimum']:.2f}")

    return "\n".join(lines)


@tool(
    name="get_log_events",
    description="Get recent log events from a CloudWatch Logs group. Supports filter patterns.",
    parameters={
        "log_group": {"type": "string", "description": "Log group name, e.g. '/aws/lambda/my-function'"},
        "filter_pattern": {"type": "string", "description": "CloudWatch filter pattern, e.g. 'ERROR'. Default: none (all events)."},
        "hours": {"type": "string", "description": "Lookback hours. Default: '1'."},
        "limit": {"type": "string", "description": "Max events to return. Default: '20'."},
    },
)
def get_log_events(
    log_group: str,
    filter_pattern: str = "",
    hours: str = "1",
    limit: str = "20",
) -> str:
    logs = _session().client("logs")

    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=int(hours))

    kwargs = {
        "logGroupName": log_group,
        "startTime": int(start.timestamp() * 1000),
        "endTime": int(end.timestamp() * 1000),
        "limit": int(limit),
        "interleaved": True,
    }
    if filter_pattern.strip():
        kwargs["filterPattern"] = filter_pattern.strip()

    resp = logs.filter_log_events(**kwargs)

    events = resp.get("events", [])
    if not events:
        return f"No log events in {log_group} for the last {hours} hour(s)." + (
            f" (filter: '{filter_pattern}')" if filter_pattern else ""
        )

    lines = [f"Log Group: {log_group}", f"Events (last {hours}h, limit {limit}):", "-" * 80]

    for ev in events:
        ts = datetime.fromtimestamp(ev["timestamp"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        msg = ev["message"].strip()
        lines.append(f"[{ts}] {msg}")

    return "\n".join(lines)
