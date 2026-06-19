"""IAM tools — list users, roles, and policies (read-only)."""

import os
import json
from urllib.parse import unquote
import boto3
from src.agent.tools.registry import tool


def _session():
    return boto3.Session(
        profile_name=os.getenv("AWS_PROFILE", "pharos"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )


@tool(
    name="list_iam_users",
    description="List all IAM users with creation date and last password usage.",
    parameters={},
)
def list_iam_users() -> str:
    iam = _session().client("iam")
    resp = iam.list_users()

    users = resp.get("Users", [])
    if not users:
        return "No IAM users found."

    header = "Username | User ID | Created | Password Last Used"
    lines = [header, "-" * 90]

    for u in users:
        pwd_used = str(u.get("PasswordLastUsed", "never"))
        lines.append(
            f"{u['UserName']} | {u['UserId']} | {u['CreateDate']} | {pwd_used}"
        )

    return "\n".join(lines)


@tool(
    name="list_iam_roles",
    description="List IAM roles with their trust relationships.",
    parameters={
        "path_prefix": {"type": "string", "description": "Filter roles by path prefix. Default: '/'."}
    },
)
def list_iam_roles(path_prefix: str = "/") -> str:
    iam = _session().client("iam")
    resp = iam.list_roles(PathPrefix=path_prefix if path_prefix.strip() else "/")

    roles = resp.get("Roles", [])
    if not roles:
        return "No IAM roles found."

    header = "Role Name | Created | Trusted Principal"
    lines = [header, "-" * 90]

    for r in roles:
        policy = r.get("AssumeRolePolicyDocument", {})
        if isinstance(policy, str):
            policy = json.loads(unquote(policy))

        principals = []
        for stmt in policy.get("Statement", []):
            principal = stmt.get("Principal", {})
            if isinstance(principal, str):
                principals.append(principal)
            elif isinstance(principal, dict):
                for v in principal.values():
                    if isinstance(v, list):
                        principals.extend(v)
                    else:
                        principals.append(v)

        trust = ", ".join(principals[:3]) or "-"
        lines.append(f"{r['RoleName']} | {r['CreateDate']} | {trust}")

    if len(roles) > 50:
        lines.append(f"\n(showing first page, {len(roles)} roles)")

    return "\n".join(lines)


@tool(
    name="list_iam_policies",
    description="List IAM policies. Scope 'Local' = customer-managed, 'AWS' = AWS-managed.",
    parameters={
        "scope": {"type": "string", "description": "Policy scope: 'Local' (customer-managed) or 'AWS'. Default: 'Local'."}
    },
)
def list_iam_policies(scope: str = "Local") -> str:
    iam = _session().client("iam")
    resp = iam.list_policies(Scope=scope if scope.strip() else "Local", OnlyAttached=True)

    policies = resp.get("Policies", [])
    if not policies:
        return f"No attached {scope} IAM policies found."

    header = "Policy Name | ARN | Attached | Updated"
    lines = [header, "-" * 100]

    for p in policies:
        lines.append(
            f"{p['PolicyName']} | {p['Arn']} | "
            f"{p.get('AttachmentCount', 0)} entities | {p.get('UpdateDate', '-')}"
        )

    return "\n".join(lines)
