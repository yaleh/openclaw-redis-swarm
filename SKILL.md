# Redis Swarm - Distributed Task Scheduling

Distributed task scheduling for OpenClaw multi-instance coordination using Redis Plugin.

## Architecture

```
┌─────────────────┐     Redis Pub/Sub      ┌─────────────────┐
│   Dispatcher    │ ─────────────────────▶ │  Task Worker    │
│   (Main Host)   │                        │  (Instances)    │
└─────────────────┘                        └─────────────────┘
        ▲                                          │
        │           Results (Pub/Sub)              │
        └──────────────────────────────────────────┘
```

## Components

| Component | Location | Purpose |
|-----------|----------|---------|
| `swarm-dispatch` | Main host | Dispatch tasks to instances |
| `swarm-worker` | Each instance | Receive and execute tasks |
| `swarm-collect` | Main host | Collect results from instances |

## Quick Start

### 1. Dispatch Tasks (Main Instance)

```bash
# Send task to specific instance
swarm-dispatch inst-1 docker-network '{"target_p90": 5}'

# Broadcast to all instances
swarm-dispatch broadcast health-check '{}'
```

### 2. Check Results

```bash
# Subscribe to results channel
swarm-collect --timeout 60
```

## Task Format

```json
{
  "task_id": "uuid",
  "instance": "inst-1",
  "task_type": "docker-network",
  "params": {"target_p90": 5},
  "v_instance_target": 0.80,
  "v_meta_target": 0.80,
  "timestamp": "2026-03-01T22:30:00Z"
}
```

## Result Format

```json
{
  "task_id": "uuid",
  "instance": "inst-1",
  "status": "completed",
  "v_instance": 0.92,
  "metrics": {"p90_latency_ms": 3.2},
  "timestamp": "2026-03-01T22:35:00Z"
}
```

## Configuration

Environment variables:
- `REDIS_HOST`: Redis server host (default: 172.21.0.9)
- `REDIS_PORT`: Redis server port (default: 6379)
- `INSTANCE_ID`: Current instance ID (default: hostname)
