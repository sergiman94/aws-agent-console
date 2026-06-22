# AWS Agent Console

> A natural language interface to your AWS infrastructure. Ask questions in plain English — the agent queries your real AWS account and returns actionable answers.

**Read-only by design.** No resources are ever created, modified, or deleted.

---

## What It Does

Instead of navigating the AWS Console or writing CLI commands, you just ask:

```
aws> What EC2 instances are running?
aws> Are any CloudWatch alarms firing?
aws> What's my AWS spend this month by service?
aws> Show me Lambda functions with errors in the last 24 hours
```

The agent figures out which AWS APIs to call, fetches the data, and gives you a clear answer.

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │            AWS Agent Console             │
                    ├─────────────────────────────────────────┤
                    │                                         │
 ┌──────────┐       │  ┌──────────────┐     ┌──────────────┐  │
 │   User   │──────▶│  │  Agent Core  │────▶│   LLM API    │  │
 │  (CLI /  │       │  │  (tool loop) │◀────│   (Groq)     │  │
 │   API)   │◀──────│  └──────┬───────┘     └──────────────┘  │
 └──────────┘       │         │                               │
                    │         │ Tool Execution                │
                    │  ┌──────┴──────────────────────────┐    │
                    │  │         Tool Registry            │    │
                    │  │  @tool decorator + auto-routing  │    │
                    │  └──┬────┬────┬────┬────┬────┬─────┘    │
                    │     │    │    │    │    │    │           │
                    │     ▼    ▼    ▼    ▼    ▼    ▼           │
                    │   ┌───┐┌───┐┌───┐┌───┐┌───┐┌───┐       │
                    │   │EC2││ S3││ λ ││ CW││IAM││ $ │       │
                    │   └─┬─┘└─┬─┘└─┬─┘└─┬─┘└─┬─┘└─┬─┘       │
                    │     │    │    │    │    │    │           │
                    │     └────┴────┴──┬─┴────┴────┘           │
                    │                  │                       │
                    │            ┌─────▼─────┐                │
                    │            │   boto3   │                │
                    │            │  (AWS SDK) │                │
                    │            └─────┬─────┘                │
                    │                  │                       │
                    └──────────────────┼───────────────────────┘
                                       │
                                ┌──────▼──────┐
                                │  Your AWS   │
                                │  Account    │
                                └─────────────┘
```

### How the Agent Loop Works

1. You ask a question in natural language
2. The LLM decides which tool(s) to call based on your question
3. The agent executes those tools (boto3 calls to AWS)
4. Results are sent back to the LLM for interpretation
5. The LLM responds with a clear, formatted answer
6. If more data is needed, steps 2-5 repeat automatically

---

## Supported Services

| Service | Tools | Capabilities |
|---------|-------|-------------|
| **EC2** | `list_ec2_instances` `describe_ec2_instance` `get_ec2_status` | List/filter instances, detailed config, status checks, scheduled events |
| **S3** | `list_s3_buckets` `list_s3_objects` `get_s3_bucket_info` | Browse buckets and objects, inspect versioning/encryption/policies |
| **Lambda** | `list_lambda_functions` `describe_lambda_function` `get_lambda_errors` | Function inventory, config details, error rates and invocation metrics |
| **CloudWatch** | `get_cloudwatch_alarms` `get_cloudwatch_metrics` `get_log_events` | Alarm status, metric statistics, log search with filter patterns |
| **IAM** | `list_iam_users` `list_iam_roles` `list_iam_policies` | User audit, role trust relationships, attached policies |
| **Cost Explorer** | `get_cost_by_service` `get_daily_costs` | Spending breakdown by service, daily cost trends |

**17 tools total** — all strictly read-only.

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| LLM | Groq API (Llama 3.3 70B) — free tier |
| AWS SDK | boto3 |
| Agent Framework | Custom tool-use loop with `@tool` decorator registry |
| CLI | Rich (formatted terminal output) |
| API | FastAPI + Uvicorn |
| Container | Docker + Docker Compose |

---

## Getting Started

### Prerequisites

- Python 3.10+
- AWS CLI configured with a named profile
- Free Groq API key ([console.groq.com](https://console.groq.com))

### Setup

```bash
# Clone
git clone https://github.com/sergiman94/aws-agent-console.git
cd aws-agent-console

# Create environment (optional but recommended)
conda create -n aws-agent-console python=3.12 -y
conda activate aws-agent-console

# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
```

Edit `.env`:
```env
GROQ_API_KEY=gsk_your_key_here
AWS_PROFILE=your-aws-profile
AWS_DEFAULT_REGION=us-east-1
```

### Run — CLI Mode

```bash
python -m src.cli
```

```
AWS connected: account 123456789012, identity arn:aws:iam::123456789012:user/you
AWS Agent Console — type 'quit' to exit

aws> What S3 buckets do I have?

You have 4 S3 buckets:

| Bucket                    | Region    | Created          |
|---------------------------|-----------|------------------|
| my-app-assets             | us-east-1 | 2024-01-15       |
| data-lake-raw             | us-east-1 | 2024-03-22       |
| logs-archive              | us-west-2 | 2024-06-01       |
| terraform-state           | us-east-1 | 2023-11-08       |
```

### Run — API Mode

```bash
uvicorn src.api.main:app --reload
```

```bash
# Chat
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What EC2 instances are running?", "session_id": "user1"}'

# Follow-up (same session keeps context)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me more about the first one", "session_id": "user1"}'

# Clear session
curl -X DELETE http://localhost:8000/session/user1
```

### Run — Docker

```bash
docker compose up --build
# API available at http://localhost:8000
```

> Docker mounts `~/.aws` read-only so the container can use your AWS credentials.

---

## Example Queries

**Infrastructure overview**
- "Give me a summary of my AWS environment"
- "What EC2 instances are running and what types are they?"
- "How many S3 buckets do I have?"

**Debugging**
- "Are any CloudWatch alarms in ALARM state?"
- "Show me errors from /aws/lambda/my-function in the last hour"
- "What's the error rate for my-api-handler Lambda?"

**Cost analysis**
- "What's my AWS spend this month by service?"
- "Show me daily costs for the last 2 weeks — any spikes?"
- "Which service is costing me the most?"

**Security review**
- "List all IAM users and when they last logged in"
- "What roles exist and who can assume them?"
- "Is my data-lake bucket encrypted?"

**Deep dives**
- "Describe instance i-0abc123def456 in detail"
- "What's the CPU utilization for my EC2 instances over the last 3 hours?"
- "Show me the configuration of my-processor Lambda function"

---

## Project Structure

```
aws-agent-console/
├── src/
│   ├── cli.py                    # Interactive terminal interface
│   ├── agent/
│   │   ├── core.py               # Agent loop (LLM + tool execution)
│   │   ├── memory.py             # Conversation context (sliding window)
│   │   └── tools/
│   │       ├── registry.py       # @tool decorator and execution router
│   │       ├── ec2.py            # EC2 read-only tools
│   │       ├── s3.py             # S3 read-only tools
│   │       ├── lambda_tool.py    # Lambda read-only tools
│   │       ├── cloudwatch.py     # CloudWatch read-only tools
│   │       ├── iam.py            # IAM read-only tools
│   │       └── cost.py           # Cost Explorer read-only tools
│   └── api/
│       └── main.py               # FastAPI REST endpoint
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── .gitignore
```

---

## Adding New Tools

The framework makes it easy to add tools for additional AWS services. Define a function with the `@tool` decorator and it's automatically available to the agent:

```python
from src.agent.tools.registry import tool

@tool(
    name="list_rds_instances",
    description="List all RDS database instances with their status and engine.",
    parameters={},
)
def list_rds_instances() -> str:
    rds = _session().client("rds")
    resp = rds.describe_db_instances()
    # ... format and return results
```

Then import it in `src/agent/core.py` — done. The agent will start using it automatically.

---

## License

MIT
