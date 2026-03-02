#!/usr/bin/env python3
"""
Redis Swarm Status Query
Query task status from Redis
"""

import json

try:
    import redis
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

REDIS_HOST = '172.21.0.9'
REDIS_PORT = 6379


def get_redis_client():
    """Get Redis client"""
    if not HAS_REDIS:
        return None
    try:
        return redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            decode_responses=True
        )
    except Exception:
        return None


def query_status(task_id: str) -> dict:
    """
    Query current status of a task.
    
    Returns None if task not found, otherwise returns status dict.
    """
    r = get_redis_client()
    if not r:
        return None
    
    try:
        status_key = f'swarm:task:{task_id}'
        data = r.hgetall(status_key)
        
        if not data:
            return None
        
        # Convert bytes to strings if needed
        return {k.decode() if isinstance(k, bytes) else k: 
                v.decode() if isinstance(v, bytes) else v 
                for k, v in data.items()}
    except Exception:
        return None


def query_instance_workload(instance: str) -> int:
    """Get number of pending tasks for an instance"""
    r = get_redis_client()
    if not r:
        return -1
    
    try:
        return r.llen(f'swarm:tasks:{instance}')
    except Exception:
        return -1


def main():
    """CLI entry point"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: status.py <task-id>")
        print("       status.py --workload <instance>")
        sys.exit(1)
    
    if sys.argv[1] == '--workload':
        if len(sys.argv) < 3:
            print("Usage: status.py --workload <instance>")
            sys.exit(1)
        instance = sys.argv[2]
        count = query_instance_workload(instance)
        print(json.dumps({'instance': instance, 'pending_tasks': count}))
    else:
        task_id = sys.argv[1]
        status = query_status(task_id)
        
        if status:
            print(json.dumps(status, indent=2))
        else:
            print(json.dumps({'error': 'Task not found', 'task_id': task_id}))
            sys.exit(1)


if __name__ == '__main__':
    main()
