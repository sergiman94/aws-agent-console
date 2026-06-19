"""Cost Explorer tools — spending breakdown and trends (read-only)."""

import os
from datetime import datetime, timedelta, timezone
import boto3
from src.agent.tools.registry import tool


def _session():
    return boto3.Session(
        profile_name=os.getenv("AWS_PROFILE", "pharos"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )


@tool(
    name="get_cost_by_service",
    description="Get AWS cost breakdown by service over recent days.",
    parameters={
        "days": {"type": "string", "description": "Lookback period in days. Default: '30'."}
    },
)
def get_cost_by_service(days: str = "30") -> str:
    ce = _session().client("ce")

    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=int(days))

    try:
        resp = ce.get_cost_and_usage(
            TimePeriod={"Start": str(start), "End": str(end)},
            Granularity="MONTHLY",
            Metrics=["UnblendedCost"],
            GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
        )
    except Exception as e:
        if "OptIn" in str(e) or "AccessDenied" in str(e):
            return "Cost Explorer is not enabled for this account. Enable it in the AWS console."
        return f"Cost Explorer error: {e}"

    costs = []
    for period in resp.get("ResultsByTime", []):
        for group in period.get("Groups", []):
            service = group["Keys"][0]
            amount = float(group["Metrics"]["UnblendedCost"]["Amount"])
            if amount > 0.001:
                costs.append((service, amount))

    if not costs:
        return f"No costs recorded in the last {days} days."

    costs.sort(key=lambda x: x[1], reverse=True)
    total = sum(c[1] for c in costs)

    header = "Service | Cost (USD)"
    lines = [f"AWS Cost Breakdown (last {days} days)", header, "-" * 60]

    for service, amount in costs:
        lines.append(f"{service} | ${amount:.2f}")

    lines.append(f"\nTotal: ${total:.2f}")

    return "\n".join(lines)


@tool(
    name="get_daily_costs",
    description="Get daily AWS costs over recent days to see spending trends.",
    parameters={
        "days": {"type": "string", "description": "Number of days to show. Default: '14'."}
    },
)
def get_daily_costs(days: str = "14") -> str:
    ce = _session().client("ce")

    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=int(days))

    try:
        resp = ce.get_cost_and_usage(
            TimePeriod={"Start": str(start), "End": str(end)},
            Granularity="DAILY",
            Metrics=["UnblendedCost"],
        )
    except Exception as e:
        if "OptIn" in str(e) or "AccessDenied" in str(e):
            return "Cost Explorer is not enabled for this account. Enable it in the AWS console."
        return f"Cost Explorer error: {e}"

    periods = resp.get("ResultsByTime", [])
    if not periods:
        return f"No daily cost data for the last {days} days."

    header = "Date | Cost (USD)"
    lines = [f"Daily AWS Costs (last {days} days)", header, "-" * 40]

    total = 0
    for p in periods:
        date = p["TimePeriod"]["Start"]
        amount = float(p["Total"]["UnblendedCost"]["Amount"])
        total += amount
        lines.append(f"{date} | ${amount:.2f}")

    lines.append(f"\nTotal: ${total:.2f}")
    lines.append(f"Daily Average: ${total / len(periods):.2f}")

    return "\n".join(lines)
