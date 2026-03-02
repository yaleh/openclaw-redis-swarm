#!/usr/bin/env python3
"""
Basic example: Dispatch a health check to all instances
"""

import sys
import os
import time

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from dispatcher import dispatch_broadcast
from collect import collect_broadcast_results


def main():
    print("=== OpenClaw Redis Swarm - Basic Example ===\n")
    
    # Step 1: Dispatch health checks to all instances
    print("1. Dispatching health checks to all instances...")
    results = dispatch_broadcast('health-check', {})
    
    task_ids = [r['task_id'] for r in results]
    print(f"   Dispatched {len(task_ids)} tasks")
    print(f"   Task IDs: {', '.join(task_ids[:2])}...")
    
    # Step 2: Wait for processing
    print("\n2. Waiting for workers to process...")
    time.sleep(5)
    
    # Step 3: Collect results
    print("\n3. Collecting results...")
    summary = collect_broadcast_results(task_ids)
    
    # Display results
    s = summary['summary']
    print(f"\n   Results:")
    print(f"   - Total: {s['total']}")
    print(f"   - Successful: {s['completed']}")
    print(f"   - Failed: {s['failed']}")
    print(f"   - Success rate: {s['completed']/s['total']*100:.1f}%")
    
    print("\n   Instance details:")
    for detail in summary['details']:
        icon = "✅" if detail['status'] == 'completed' else "❌"
        print(f"   {icon} {detail['instance']}: {detail['status']}")
        if detail.get('metrics'):
            metrics = detail['metrics']
            print(f"      redis={metrics.get('redis')}, disk={metrics.get('disk')}")
    
    print("\n=== Example Complete ===")
    return 0 if s['failed'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
