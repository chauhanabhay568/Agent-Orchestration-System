# Agent Orchestration System

A multi-agent system where a **Supervisor** agent breaks a complex task into subtasks, delegates them to **Specialist** agents that use tools, has a **Reviewer** check the work, escalates to a **human** when confidence is low or the action is sensitive, and remembers what worked across tasks so future planning gets better.

## Setup

Start the infrastructure (Redis and Postgres):

```sh
docker-compose up -d
```

Install Python dependencies:

```sh
uv sync
```

Copy `.env.example` to `.env` and fill in your values.
