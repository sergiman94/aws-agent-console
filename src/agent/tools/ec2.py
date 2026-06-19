"""EC2 tools — list and describe instances (read-only)."""

import os
import boto3
from src.agent.tools.registry import tool


def _session():
    return boto3.Session(
        profile_name=os.getenv("AWS_PROFILE", "pharos"),
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
    )


def _get_tag(tags, key):
    if not tags:
        return ""
    for tag in tags:
        if tag["Key"] == key:
            return tag["Value"]
    return ""


@tool(
    name="list_ec2_instances",
    description="List EC2 instances. Optionally filter by state (running, stopped, terminated, etc.).",
    parameters={
        "state_filter": {"type": "string", "description": "Filter by instance state, e.g. 'running'. Leave empty for all."}
    },
)
def list_ec2_instances(state_filter: str = "") -> str:
    ec2 = _session().client("ec2")

    filters = []
    if state_filter.strip():
        filters.append({"Name": "instance-state-name", "Values": [state_filter.strip().lower()]})

    resp = ec2.describe_instances(Filters=filters) if filters else ec2.describe_instances()

    instances = []
    for res in resp["Reservations"]:
        for inst in res["Instances"]:
            instances.append(inst)

    if not instances:
        return "No EC2 instances found." + (f" (filter: state={state_filter})" if state_filter else "")

    header = "Instance ID | Name | Type | State | Private IP | Public IP | Launch Time"
    lines = [header, "-" * 100]

    for inst in instances:
        name = _get_tag(inst.get("Tags"), "Name")
        lines.append(
            f"{inst['InstanceId']} | {name} | {inst['InstanceType']} | "
            f"{inst['State']['Name']} | {inst.get('PrivateIpAddress', '-')} | "
            f"{inst.get('PublicIpAddress', '-')} | {inst.get('LaunchTime', '-')}"
        )

    if len(instances) > 50:
        lines.append(f"\n(showing first page, {len(instances)} instances total)")

    return "\n".join(lines)


@tool(
    name="describe_ec2_instance",
    description="Get detailed information about a specific EC2 instance.",
    parameters={
        "instance_id": {"type": "string", "description": "The EC2 instance ID, e.g. 'i-0abc123def456'"}
    },
)
def describe_ec2_instance(instance_id: str) -> str:
    ec2 = _session().client("ec2")
    resp = ec2.describe_instances(InstanceIds=[instance_id])

    if not resp["Reservations"] or not resp["Reservations"][0]["Instances"]:
        return f"Instance {instance_id} not found."

    inst = resp["Reservations"][0]["Instances"][0]
    name = _get_tag(inst.get("Tags"), "Name")

    sgs = ", ".join(f"{sg['GroupName']} ({sg['GroupId']})" for sg in inst.get("SecurityGroups", []))
    volumes = ", ".join(v["Ebs"]["VolumeId"] for v in inst.get("BlockDeviceMappings", []) if "Ebs" in v)
    iam_role = inst.get("IamInstanceProfile", {}).get("Arn", "-")

    tags_str = "\n".join(f"  {t['Key']}: {t['Value']}" for t in inst.get("Tags", []))

    return f"""Instance: {instance_id}
Name: {name}
Type: {inst['InstanceType']}
State: {inst['State']['Name']}
AMI: {inst.get('ImageId', '-')}
Key Pair: {inst.get('KeyName', '-')}
Private IP: {inst.get('PrivateIpAddress', '-')}
Public IP: {inst.get('PublicIpAddress', '-')}
VPC: {inst.get('VpcId', '-')}
Subnet: {inst.get('SubnetId', '-')}
Availability Zone: {inst.get('Placement', {}).get('AvailabilityZone', '-')}
Security Groups: {sgs}
IAM Role: {iam_role}
Volumes: {volumes}
Launch Time: {inst.get('LaunchTime', '-')}
Tags:
{tags_str}"""


@tool(
    name="get_ec2_status",
    description="Get status checks and scheduled events for an EC2 instance.",
    parameters={
        "instance_id": {"type": "string", "description": "The EC2 instance ID"}
    },
)
def get_ec2_status(instance_id: str) -> str:
    ec2 = _session().client("ec2")
    resp = ec2.describe_instance_status(InstanceIds=[instance_id], IncludeAllInstances=True)

    if not resp["InstanceStatuses"]:
        return f"No status info for instance {instance_id}."

    status = resp["InstanceStatuses"][0]

    sys_status = status.get("SystemStatus", {}).get("Status", "-")
    inst_status = status.get("InstanceStatus", {}).get("Status", "-")
    state = status.get("InstanceState", {}).get("Name", "-")

    events = status.get("Events", [])
    events_str = "None"
    if events:
        events_str = "\n".join(
            f"  - {e.get('Code', '-')}: {e.get('Description', '-')} "
            f"(from {e.get('NotBefore', '-')} to {e.get('NotAfter', '-')})"
            for e in events
        )

    return f"""Instance: {instance_id}
State: {state}
System Status: {sys_status}
Instance Status: {inst_status}
Scheduled Events: {events_str}"""
