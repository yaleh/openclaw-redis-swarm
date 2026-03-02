# Architecture

## System Overview

OpenClaw Redis Swarm implements a distributed task queue with the following design principles:

1. **Non-blocking dispatch**: The dispatcher returns immediately after queuing the task
2. **Process isolation**: Each task runs in an isolated subprocess
3. **Fault tolerance**: Worker crashes don't affect the main OpenClaw process
4. **Peer-to-peer**: Any instance can dispatch tasks to any other instance

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         Main Instance                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ Dispatcher  │  │   Status    │  │        Collector        │  │
│  │             │  │   Query     │  │       (Results)         │  │
│  └──────┬──────┘  └─────────────┘  └─────────────────────────┘  │
└─────────┼───────────────────────────────────────────────────────┘
          │
          ▼ LPUSH
┌─────────────────────────────────────────────────────────────────┐
│                           Redis Layer                            │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │ swarm:tasks:i1  │  │ swarm:tasks:i2  │  │ swarm:tasks:i3  │  │
│  │   [Task, Task]  │  │   [Task, Task]  │  │   [Task, Task]  │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │              swarm:task:{task_id} (Hash)                    │ │
│  │  - state, status, stdout, stderr, exit_code, metrics       │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  Pub/Sub: swarm:states, swarm:results                           │
└─────────────────────────────────────────────────────────────────┘
          ▲ BRPOP
          │
┌─────────┴───────────────────────────────────────────────────────┐
│                      Worker Instances                            │
│  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐      │
│  │   inst-1    │      │   inst-2    │      │   inst-3    │      │
│  │  Supervisor │      │  Supervisor │      │  Supervisor │      │
│  │   ┌─────┐   │      │   ┌─────┐   │      │   ┌─────┐   │      │
│  │   │Worker│   │      │   │Worker│   │      │   │Worker│   │      │
│  │   └──┬──┘   │      │   └──┬──┘   │      │   └──┬──┘   │      │
│  │      │      │      │      │      │      │      │      │      │
│  │   Subprocess│      │   Subprocess│      │   Subprocess│      │
│  └──────┼──────┘      └──────┼──────┘      └──────┼──────┘      │
└─────────┼─────────────────────┼─────────────────────┼───────────┘
          │                     │                     │
          └─────────────────────┴─────────────────────┘
                              │
                    ┌─────────▼─────────┐
                    │   Redis Server    │
                    │   172.21.0.9:6379 │
                    └───────────────────┘
```

## Data Flow

### Task Dispatch Flow

1. **Dispatch** → `LPUSH swarm:tasks:{instance}` + `HSET swarm:task:{id}`
2. **Worker Poll** → `BRPOP swarm:tasks:{instance} timeout=30`
3. **Execute** → Spawn subprocess, run task code
4. **Result** → `HSET` update + `PUBLISH swarm:results`
5. **Collect** → Query `HGETALL swarm:task:{id}` for all tasks

## Task Lifecycle States

```
queued ──▶ running ──▶ completed
              │
              ├──▶ failed
              ├──▶ timeout
              └──▶ error
```

## Security Considerations

- Tasks run in subprocess isolation
- Bash commands are sandboxed by OS permissions
- No network access from tasks (unless explicitly configured)
- Redis authentication recommended for production

## Scalability

- Horizontal scaling: Add more worker instances
- Queue depth monitoring via `LLEN`
- Worker auto-restart via Supervisor
- Stateless design allows easy replication
