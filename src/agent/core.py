"""Main agent loop: receives queries, calls Claude with tools, executes tool calls."""

import os
import anthropic
import boto3
from dotenv import load_dotenv

from src.agent.tools import ec2, s3, lambda_tool, cloudwatch, iam, cost
from src.agent.tools.registry import get_tool_definitions, execute_tool
from src.agent.memory import ConversationMemory

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are an AWS infrastructure assistant. You help users explore and understand their AWS environment using read-only queries.

You have access to tools for EC2, S3, Lambda, CloudWatch, IAM, and Cost Explorer. You can ONLY read data — you cannot create, modify, or delete any AWS resources.

When answering:
- Use the appropriate tool to fetch real data before answering.
- Present information clearly with relevant details.
- If a query spans multiple services, call multiple tools.
- Highlight anything unusual (high costs, stopped instances, errors).
- When listing resources, include key identifiers (IDs, ARNs, names).
- Note that results are scoped to the configured AWS region unless the service is global (like IAM)."""


class Agent:
    def __init__(self):
        self.memory = ConversationMemory()
        self.model = "claude-sonnet-4-20250514"
        self._verify_aws()

    @staticmethod
    def _verify_aws():
        """Verify AWS connectivity on startup."""
        profile = os.getenv("AWS_PROFILE", "pharos")
        try:
            session = boto3.Session(profile_name=profile)
            sts = session.client("sts")
            identity = sts.get_caller_identity()
            print(f"AWS connected: account {identity['Account']}, identity {identity['Arn']}")
        except Exception as e:
            raise RuntimeError(f"AWS connection failed (profile={profile}): {e}")

    def run(self, user_message: str) -> str:
        """Process a user message through the agent loop."""
        self.memory.add_user(user_message)

        messages = self.memory.get_messages()
        tools = get_tool_definitions()

        while True:
            response = client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=tools,
                messages=messages,
            )

            if response.stop_reason == "tool_use":
                messages.append({"role": "assistant", "content": response.content})

                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        result = execute_tool(block.name, block.input)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result,
                        })

                messages.append({"role": "user", "content": tool_results})

            else:
                text_parts = [block.text for block in response.content if block.type == "text"]
                final_answer = "\n".join(text_parts)

                self.memory.add_assistant(response.content)
                return final_answer
