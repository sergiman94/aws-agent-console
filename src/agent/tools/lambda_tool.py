"""Lambda tools — list and describe functions, check errors (read-only)."""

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
    name="list_lambda_functions",
    description="List all Lambda functions with runtime, memory, and last modified date.",
    parameters={},
)
def list_lambda_functions() -> str:
    lam = _session().client("lambda")
    resp = lam.list_functions()

    functions = resp.get("Functions", [])
    if not functions:
        return "No Lambda functions found."

    header = "Function Name | Runtime | Memory (MB) | Timeout (s) | Last Modified"
    lines = [header, "-" * 100]

    for fn in functions:
        lines.append(
            f"{fn['FunctionName']} | {fn.get('Runtime', '-')} | "
            f"{fn.get('MemorySize', '-')} | {fn.get('Timeout', '-')} | "
            f"{fn.get('LastModified', '-')}"
        )

    if len(functions) > 50:
        lines.append(f"\n(showing first page, {len(functions)} functions)")

    return "\n".join(lines)


@tool(
    name="describe_lambda_function",
    description="Get detailed configuration of a specific Lambda function.",
    parameters={
        "function_name": {"type": "string", "description": "Lambda function name or ARN"}
    },
)
def describe_lambda_function(function_name: str) -> str:
    lam = _session().client("lambda")
    resp = lam.get_function(FunctionName=function_name)

    config = resp["Configuration"]

    env_keys = list(config.get("Environment", {}).get("Variables", {}).keys())
    env_str = ", ".join(env_keys) if env_keys else "none"

    layers = [l["Arn"].split(":")[-2] for l in config.get("Layers", [])]
    layers_str = ", ".join(layers) if layers else "none"

    vpc = config.get("VpcConfig", {})
    vpc_str = f"VPC {vpc['VpcId']}, Subnets: {', '.join(vpc.get('SubnetIds', []))}" if vpc.get("VpcId") else "none"

    return f"""Function: {config['FunctionName']}
ARN: {config['FunctionArn']}
Runtime: {config.get('Runtime', '-')}
Handler: {config.get('Handler', '-')}
Memory: {config.get('MemorySize', '-')} MB
Timeout: {config.get('Timeout', '-')} seconds
Code Size: {config.get('CodeSize', 0) / 1024:.1f} KB
Role: {config.get('Role', '-')}
Last Modified: {config.get('LastModified', '-')}
Environment Variables (keys only): {env_str}
Layers: {layers_str}
VPC: {vpc_str}
State: {config.get('State', '-')}"""


@tool(
    name="get_lambda_errors",
    description="Get invocation and error counts for a Lambda function over recent hours.",
    parameters={
        "function_name": {"type": "string", "description": "Lambda function name"},
        "hours": {"type": "string", "description": "Lookback period in hours. Default: '24'."},
    },
)
def get_lambda_errors(function_name: str, hours: str = "24") -> str:
    cw = _session().client("cloudwatch")

    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=int(hours))

    def get_metric(metric_name):
        resp = cw.get_metric_statistics(
            Namespace="AWS/Lambda",
            MetricName=metric_name,
            Dimensions=[{"Name": "FunctionName", "Value": function_name}],
            StartTime=start,
            EndTime=end,
            Period=int(hours) * 3600,
            Statistics=["Sum"],
        )
        points = resp.get("Datapoints", [])
        return points[0]["Sum"] if points else 0

    invocations = get_metric("Invocations")
    errors = get_metric("Errors")
    throttles = get_metric("Throttles")
    error_rate = (errors / invocations * 100) if invocations > 0 else 0

    return f"""Function: {function_name}
Period: last {hours} hours
Invocations: {int(invocations)}
Errors: {int(errors)}
Throttles: {int(throttles)}
Error Rate: {error_rate:.1f}%"""
