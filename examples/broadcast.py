#!/usr/bin/env python3
"""
Broadcast example: Parallel network latency test across all instances
"""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from dispatcher import dispatch_broadcast
from collect import collect_broadcast_results


def main():
    print("=== Network Latency Broadcast Test ===\n")
    
    # Configuration
    TARGET_P90_MS = 5  # Target P90 latency in milliseconds
    
    print(f"1. Dispatching network tests (target P90 < {TARGET_P90_MS}ms)...")
    results = dispatch_broadcast('docker-network', {'target_p90_ms': TARGET_P90_MS})
    
    task_ids = [r['task_id'] for r in results]
    print(f"   Dispatched to {len(task_ids)} instances")
    
    print("\n2. Waiting for results...")
    time.sleep(4)
    
    print("\n3. Analyzing results...")
    summary = collect_broadcast_results(task_ids)
    
    s = summary['summary']
    print(f"\n   Summary:")
    print(f"   - Tests run: {s['total']}")
    print(f"   - Passed: {s['completed']}")
    print(f"   - Failed: {s['failed']}")
    
    if 'avg_v_instance' in s:
        print(f"   - Average V_instance: {s['avg_v_instance']}")
    
    print("\n   Per-instance results:")
    all_met_target = True
    
    for detail in summary['details']:
        instance = detail['instance']
        metrics = detail.get('metrics', {})
        
        if detail['status'] == 'completed' and 'p90_latency_ms' in metrics:
            p90 = metrics['p90_latency_ms']
            target_met = metrics.get('target_met', False)
            v_instance = metrics.get('v_instance', 0)
            
            icon = "✅" if target_met else "⚠️"
            all_met_target = all_met_target and target_met
            
            print(f"   {icon} {instance}: P90={p90:.2f}ms, V={v_instance}")
        else:
            print(f"   ❌ {instance}: {detail['status']}")
            all_met_target = False
    
    print("\n" + "="*50)
    if all_met_target:
        print("✅ All instances meet latency target!")
    else:
        print("⚠️  Some instances failed to meet target")
    print("="*50)
    
    return 0 if all_met_target else 1


if __name__ == '__main__':
    sys.exit(main())
