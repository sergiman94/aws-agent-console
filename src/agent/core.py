"""Main agent loop: receives queries, calls LLM with tools, executes tool calls."""

import os
import json
import boto3
from openai import OpenAI
from dotenv import load_dotenv

from src.agent.tools import ec2, s3, lambda_tool, cloudwatch, iam, cost
from src.agent.tools.registry import get_tool_definitions, execute_tool
from src.agent.memory import ConversationMemory

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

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
        self.model = "llama-3.3-70b-versatile"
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

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + self.memory.get_messages()
        tools = get_tool_definitions()

        while True:
            response = client.chat.completions.create(
                model=self.model,
                max_tokens=4096,
                tools=tools,
                messages=messages,
            )

            choice = response.choices[0]

            if choice.finish_reason == "tool_calls" and choice.message.tool_calls:
                # Serialize assistant message as dict for reliable re-submission
                assistant_msg = {
                    "role": "assistant",
                    "content": choice.message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in choice.message.tool_calls
                    ],
                }
                messages.append(assistant_msg)

                for tool_call in choice.message.tool_calls:
                    arguments = json.loads(tool_call.function.arguments)
                    result = execute_tool(tool_call.function.name, arguments)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    })

            else:
                final_answer = choice.message.content or ""
                self.memory.add_assistant(final_answer)
                return final_answer
