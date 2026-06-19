# AWS Agent Console

A natural language interface to your AWS infrastructure. Ask questions about your EC2 instances, S3 buckets, Lambda functions, CloudWatch alarms, IAM configuration, and costs — powered by Claude API with tool-use capabilities. Read-only: no resources are created, modified, or deleted.

## Architecture

```
┌──────────┐     ┌──────────────┐     ┌──────────┐
│   User   │────▶│  Agent Core  │────▶│  Claude  │
│  Query   │     │  (tool loop) │◀────│   API    │
└──────────┘     └──────┬───────┘     └──────────┘
                        │
          ┌─────┬───────┼───────┬─────┬─────┐
          ▼     ▼       ▼       ▼     ▼     ▼
        ┌────┐┌────┐┌────────┐┌────┐┌────┐┌────┐
        │EC2 ││ S3 ││Lambda  ││ CW ││IAM ││Cost│
        └────┘└────┘└────────┘└────┘└────┘└────┘
                        │
                   ┌────▼────┐
                   │  boto3  │
                   │  (AWS)  │
                   └─────────┘
```

## Features

- **EC2**: List instances, detailed instance info, status checks
- **S3**: List buckets, browse objects, inspect bucket config
- **Lambda**: List functions, detailed config, error/invocation metrics
- **CloudWatch**: Alarms, metric statistics, log events with filtering
- **IAM**: Users, roles with trust policies, attached policies
- **Cost Explorer**: Spending by service, daily cost trends

## Prerequisites

- Python 3.10+
- AWS CLI configured with a named profile (default: `pharos`)
- Anthropic API key

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env           # Add ANTHROPIC_API_KEY, set AWS_PROFILE
python src/cli.py              # Start CLI
# OR
uvicorn src.api.main:app --reload  # Start API
```

## Docker

```bash
docker compose up --build
# API available at http://localhost:8000
```

## API Usage

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What EC2 instances are running?", "session_id": "user1"}'
```

## Example Queries

- "What EC2 instances are running?"
- "Show me all S3 buckets and their regions"
- "Are any CloudWatch alarms firing?"
- "List Lambda functions and check for recent errors"
- "Who are the IAM users in this account?"
- "What's my AWS spend this month by service?"
- "Show me daily costs for the last 2 weeks"
- "Get the CPU utilization for instance i-0abc123"
- "Show me the last 20 error logs from /aws/lambda/my-function"
