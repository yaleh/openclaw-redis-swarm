#!/usr/bin/env python3
"""
LLM Integration example: Using OpenClaw agent for distributed analysis
Note: Requires OpenClaw CLI to be configured on worker instances
"""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from dispatcher import dispatch_broadcast, dispatch_task
from collect import collect_broadcast_results


def analyze_system_logs():
    """Example: Ask LLM to analyze system logs across all instances"""
    print("=== LLM-Powered Log Analysis ===\n")
    
    prompt = """
    Analyze the following system metrics and provide optimization recommendations:
    - Check if Redis connectivity is stable
    - Review disk usage patterns
    - Suggest improvements for resource utilization
    Keep response under 200 words.
    """
    
    print("1. Dispatching LLM analysis tasks...")
    print(f"   Prompt: {prompt[:60]}...")
    
    # Note: This requires OpenClaw CLI to be properly configured on workers
    results = dispatch_broadcast('llm-cli', {
        'prompt': prompt,
        'model': 'zai/glm-4.7'
    })
    
    task_ids = [r['task_id'] for r in results]
    print(f"   Dispatched {len(task_ids)} LLM tasks")
    
    print("\n2. Waiting for LLM responses (may take 30-120s)...")
    time.sleep(10)  # In practice, wait longer or poll status
    
    print("\n3. Collecting responses...")
    summary = collect_broadcast_results(task_ids)
    
    print("\n   LLM Responses:")
    for detail in summary['details']:
        instance = detail['instance']
        print(f"\n   --- {instance} ---")
        
        if detail['status'] == 'completed':
            # Parse output from bash command result
            try:
                import json
                stdout_data = json.loads(detail.get('stdout', '{}'))
                output = stdout_data.get('output', 'No output')
                # Truncate for display
                print(f"   {output[:300]}...")
            except Exception as e:
                print(f"   Error parsing output: {e}")
        else:
            print(f"   Status: {detail['status']}")
            print(f"   Error: {detail.get('stderr', 'Unknown error')}")
    
    return 0


def single_instance_analysis():
    """Example: Targeted analysis on a specific instance"""
    print("\n=== Single Instance Deep Analysis ===\n")
    
    prompt = """
    Perform a detailed security audit of this container:
    1. List all running processes
    2. Check open network ports
    3. Identify any unusual configurations
    Format as bullet points.
    """
    
    print("Dispatching to inst-1 only...")
    result = dispatch_task('inst-1', 'llm-cli', {
        'prompt': prompt,
        'model': 'zai/glm-4.7'
    })
    
    print(f"Task ID: {result['task_id']}")
    print("\nCheck status with:")
    print(f"  python3 src/status.py {result['task_id']}")
    
    return 0


def main():
    print("LLM Integration Examples")
    print("=" * 50)
    print("\nNote: These examples require:")
    print("  - OpenClaw CLI configured on worker instances")
    print("  - Valid API keys in auth-profiles.json")
    print("  - Network access to LLM providers")
    print()
    
    # Run examples
    analyze_system_logs()
    single_instance_analysis()
    
    print("\n" + "=" * 50)
    print("Examples complete!")
    return 0


if __name__ == '__main__':
    sys.exit(main())
