#!/usr/bin/env python3
"""
Redis Swarm - 任务结果汇总工具
用于收集广播任务的聚合结果
"""

import json
import sys
import redis
from datetime import datetime, timezone

REDIS_HOST = '172.21.0.9'
REDIS_PORT = 6379


def collect_broadcast_results(task_ids: list) -> dict:
    """收集广播任务的所有结果"""
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    
    results = {
        'summary': {
            'total': len(task_ids),
            'completed': 0,
            'failed': 0,
            'pending': 0,
            'avg_v_instance': 0.0
        },
        'details': []
    }
    
    v_instances = []
    
    for task_id in task_ids:
        task_key = f'swarm:task:{task_id}'
        data = r.hgetall(task_key)
        
        if not data:
            continue
            
        # 解析 stdout 中的 JSON 结果
        detail = {
            'task_id': task_id,
            'instance': data.get('instance', 'unknown'),
            'status': data.get('status', 'unknown'),
            'exit_code': data.get('exit_code', '-1'),
            'stdout': data.get('stdout', ''),
            'stderr': data.get('stderr', '')[:200] if data.get('stderr') else '',
            'created_at': data.get('created_at', ''),
            'completed_at': data.get('completed_at', '')
        }
        
        # 尝试解析 stdout 中的业务指标
        try:
            stdout_json = json.loads(data.get('stdout', '{}'))
            detail['metrics'] = stdout_json
            if 'v_instance' in stdout_json:
                v_instances.append(stdout_json['v_instance'])
        except:
            detail['metrics'] = {}
        
        # 统计
        if data.get('status') == 'completed':
            results['summary']['completed'] += 1
        elif data.get('status') == 'failed':
            results['summary']['failed'] += 1
        else:
            results['summary']['pending'] += 1
            
        results['details'].append(detail)
    
    # 计算平均 V_instance
    if v_instances:
        results['summary']['avg_v_instance'] = round(sum(v_instances) / len(v_instances), 2)
        results['summary']['min_v_instance'] = round(min(v_instances), 2)
        results['summary']['max_v_instance'] = round(max(v_instances), 2)
    
    return results


def print_summary(results: dict):
    """打印格式化汇总报告"""
    s = results['summary']
    
    print("=" * 60)
    print("📊 Redis Swarm 任务结果汇总")
    print("=" * 60)
    print(f"总任务数:   {s['total']}")
    print(f"✅ 成功:     {s['completed']}")
    print(f"❌ 失败:     {s['failed']}")
    print(f"⏳ 待处理:   {s['pending']}")
    print(f"成功率:     {s['completed']/s['total']*100:.1f}%" if s['total'] > 0 else "N/A")
    print()
    
    if 'avg_v_instance' in s:
        print(f"📈 V_instance 指标:")
        print(f"   平均: {s['avg_v_instance']}")
        print(f"   最小: {s.get('min_v_instance', 'N/A')}")
        print(f"   最大: {s.get('max_v_instance', 'N/A')}")
        print()
    
    print("-" * 60)
    print("各实例详情:")
    print("-" * 60)
    
    for d in results['details']:
        status_icon = "✅" if d['status'] == 'completed' else "❌" if d['status'] == 'failed' else "⏳"
        print(f"{status_icon} {d['instance']:10} | {d['status']:12} | exit={d['exit_code']}")
        
        if d['metrics']:
            metrics_str = ', '.join([f"{k}={v}" for k, v in d['metrics'].items()])
            print(f"   📋 {metrics_str}")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Collect broadcast task results')
    parser.add_argument('task_ids', nargs='+', help='Task IDs to collect')
    parser.add_argument('--json', '-j', action='store_true', help='Output as JSON')
    
    args = parser.parse_args()
    
    results = collect_broadcast_results(args.task_ids)
    
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print_summary(results)
