#!/usr/bin/env python3
"""
Redis Swarm Dispatcher - Non-blocking task dispatch
Runs on main instance to queue tasks for workers
"""

import json
import uuid
import re
from datetime import datetime, timezone

try:
    import redis
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

# Configuration
REDIS_HOST = '172.21.0.9'
REDIS_PORT = 6379
STATUS_TTL_SECONDS = 3600  # 1 hour

# Valid task types
VALID_TASK_TYPES = {
    'docker-network': 'Optimize Docker network latency',
    'cdp-screenshot': 'Capture dashboard screenshots',
    'e2e-test': 'Run E2E test framework',
    'health-check': 'System health check',
    'llm-cli': 'Invoke OpenClaw LLM via CLI',
    'llm-http': 'Invoke OpenClaw LLM via HTTP API',
    'bash': 'Execute bash command'
}

# Valid instance pattern (includes broadcast)
INSTANCE_PATTERN = re.compile(r'^(inst-[123]|broadcast)$')


def validate_instance(instance: str) -> bool:
    """Validate instance name format"""
    return bool(INSTANCE_PATTERN.match(instance))


def validate_task_type(task_type: str) -> bool:
    """Check if task type is valid"""
    return task_type in VALID_TASK_TYPES


def get_redis_client():
    """Get Redis client with error handling"""
    if not HAS_REDIS:
        raise RuntimeError("Redis library not available")
    try:
        return redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            socket_connect_timeout=5,
            socket_timeout=5,
            decode_responses=True
        )
    except Exception as e:
        raise RuntimeError(f"Failed to connect to Redis: {e}")


def dispatch_task(instance: str, task_type: str, params: dict) -> dict:
    """
    Dispatch a task to a worker instance.
    
    This function is NON-BLOCKING. It returns immediately after
    queuing the task, without waiting for execution.
    
    Args:
        instance: Target instance (inst-1, inst-2, or inst-3)
        task_type: Type of task to execute
        params: Task parameters
        
    Returns:
        dict with task_id, state, and metadata
        
    Raises:
        ValueError: If instance or task_type is invalid
    """
    # Validate inputs
    if not validate_instance(instance):
        raise ValueError(f"Invalid instance name: {instance}. Must match inst-N")
    
    if not validate_task_type(task_type):
        return {
            'state': 'error',
            'error': f'Unknown task type: {task_type}. Valid: {list(VALID_TASK_TYPES.keys())}'
        }
    
    # Generate task ID
    task_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    
    # Build task object
    task = {
        'task_id': task_id,
        'instance': instance,
        'task_type': task_type,
        'params': params or {},
        'created_at': timestamp,
        'dispatcher': 'host'
    }
    
    try:
        r = get_redis_client()
        
        # Push to worker queue (non-blocking LPUSH)
        queue_key = f'swarm:tasks:{instance}'
        r.lpush(queue_key, json.dumps(task))
        
        # Create status tracking entry
        status_key = f'swarm:task:{task_id}'
        r.hset(status_key, mapping={
            'state': 'queued',
            'instance': instance,
            'task_type': task_type,
            'created_at': timestamp,
            'updated_at': timestamp
        })
        r.expire(status_key, STATUS_TTL_SECONDS)
        
        return {
            'task_id': task_id,
            'state': 'queued',
            'instance': instance,
            'task_type': task_type,
            'message': f'Task queued for {instance}'
        }
        
    except RuntimeError as e:
        return {
            'state': 'error',
            'error': str(e),
            'task_id': task_id  # Return ID even on error for tracking
        }
    except Exception as e:
        return {
            'state': 'error',
            'error': f'Unexpected error: {e}',
            'task_id': task_id
        }


def dispatch_broadcast(task_type: str, params: dict) -> list:
    """
    Dispatch task to all instances.
    
    Returns list of results for each instance.
    """
    instances = ['inst-1', 'inst-2', 'inst-3']
    results = []
    
    for instance in instances:
        result = dispatch_task(instance, task_type, params)
        results.append(result)
    
    return results


def main():
    """CLI entry point"""
    import sys
    import time
    
    if len(sys.argv) < 3:
        print("Usage: dispatcher.py <instance|broadcast> <task-type> [params-json]")
        print(f"\nValid instances: inst-1, inst-2, inst-3, broadcast")
        print(f"Valid task types: {', '.join(VALID_TASK_TYPES.keys())}")
        print("\nExamples:")
        print('  dispatcher.py inst-1 health-check \'{}\'')
        print('  dispatcher.py broadcast docker-network \'{"target_p90_ms": 5}\'')
        sys.exit(1)
    
    target = sys.argv[1]
    task_type = sys.argv[2]
    params_json = sys.argv[3] if len(sys.argv) > 3 else '{}'
    
    try:
        params = json.loads(params_json)
    except json.JSONDecodeError as e:
        print(json.dumps({'state': 'error', 'error': f'Invalid JSON: {e}'}))
        sys.exit(1)
    
    start = time.time()
    
    if target == 'broadcast':
        results = dispatch_broadcast(task_type, params)
        output = {
            'mode': 'broadcast',
            'results': results,
            'count': len(results),
            'elapsed_ms': round((time.time() - start) * 1000, 2)
        }
    else:
        result = dispatch_task(target, task_type, params)
        output = result
        output['elapsed_ms'] = round((time.time() - start) * 1000, 2)
    
    print(json.dumps(output, indent=2))
    
    # Exit with error if any dispatch failed
    if target == 'broadcast':
        failed = sum(1 for r in results if r.get('state') == 'error')
        sys.exit(0 if failed == 0 else 1)
    else:
        sys.exit(0 if output.get('state') != 'error' else 1)


if __name__ == '__main__':
    main()
