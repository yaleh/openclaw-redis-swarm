# API Reference

## Dispatcher API

### `dispatch_task(instance, task_type, params)`

Dispatch a single task to a specific instance.

**Parameters:**
- `instance` (str): Target instance (`inst-1`, `inst-2`, `inst-3`)
- `task_type` (str): Type of task
- `params` (dict): Task-specific parameters

**Returns:**
```json
{
  "task_id": "uuid",
  "state": "queued",
  "instance": "inst-1",
  "task_type": "health-check",
  "message": "Task queued for inst-1",
  "elapsed_ms": 4.83
}
```

**Example:**
```python
from src.dispatcher import dispatch_task

result = dispatch_task('inst-1', 'docker-network', {'target_p90_ms': 5})
print(result['task_id'])  # Use this to query status
```

### `dispatch_broadcast(task_type, params)`

Dispatch the same task to all instances.

**Returns:** List of dispatch results for each instance.

**Example:**
```python
from src.dispatcher import dispatch_broadcast

results = dispatch_broadcast('health-check', {})
# Returns list of 3 results (one per instance)
```

## Status Query API

### `query_status(task_id)`

Query current status of a task.

**Returns:**
```json
{
  "task_id": "uuid",
  "state": "completed",
  "status": "completed",
  "exit_code": "0",
  "stdout": "{...}",
  "stderr": "",
  "created_at": "2026-03-02T04:51:02.512132+00:00",
  "completed_at": "2026-03-02T04:51:02.594941+00:00"
}
```

**Example:**
```bash
python3 src/status.py <task-id>
```

### `query_instance_workload(instance)`

Get number of pending tasks for an instance.

**Returns:** `{"instance": "inst-1", "pending_tasks": 0}`

**Example:**
```bash
python3 src/status.py --workload inst-1
```

## Collector API

### `collect_broadcast_results(task_ids)`

Aggregate results from multiple tasks.

**Parameters:**
- `task_ids` (list): List of task UUIDs

**Returns:**
```json
{
  "summary": {
    "total": 3,
    "completed": 3,
    "failed": 0,
    "pending": 0,
    "avg_v_instance": 1.0
  },
  "details": [
    {
      "task_id": "uuid",
      "instance": "inst-1",
      "status": "completed",
      "metrics": {"p90_latency_ms": 3.41, "v_instance": 1.0}
    }
  ]
}
```

**Example:**
```bash
python3 src/collect.py <id1> <id2> <id3>
```

## Task Types

### health-check
System health verification.

**Params:** `{}`

**Returns:** `{"redis": "ok", "disk": "ok"}`

### docker-network
Network latency measurement.

**Params:** `{"target_p90_ms": 5}`

**Returns:** `{"p90_latency_ms": 3.41, "v_instance": 1.0, "target_met": true}`

### bash
Execute shell commands.

**Params:** `{"command": "df -h"}`

**Returns:** `{"stdout": "...", "stderr": "", "exit_code": 0}`

### llm-cli
Invoke OpenClaw LLM.

**Params:** `{"prompt": "Analyze this", "model": "zai/glm-4.7"}`

**Returns:** `{"output": "...", "exit_code": 0}`

## CLI Usage

### Dispatcher CLI
```bash
# Single task
python3 src/dispatcher.py inst-1 health-check '{}'

# Broadcast
python3 src/dispatcher.py broadcast docker-network '{"target_p90_ms": 5}'

# Bash command
python3 src/dispatcher.py inst-2 bash '{"command": "uptime"}'
```

### Status CLI
```bash
# Query task
python3 src/status.py <task-id>

# Query workload
python3 src/status.py --workload inst-1
```

### Collector CLI
```bash
# Aggregate results
python3 src/collect.py <id1> <id2> <id3>

# JSON output
python3 src/collect.py <id1> <id2> --json
```
