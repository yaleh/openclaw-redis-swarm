#!/usr/bin/env python3
"""
Redis Swarm - LLM Agent Worker Extension
扩展 Worker 以支持调用 OpenClaw LLM
"""

import json
import requests
import subprocess
from typing import Dict, Any

class LLMClient:
    """LLM 客户端 - 支持多种调用方式"""
    
    def __init__(self, gateway_url: str = None, gateway_token: str = None):
        self.gateway_url = gateway_url or 'http://host.docker.internal:18789'
        self.gateway_token = gateway_token
        
    def call_via_cli(self, prompt: str, model: str = 'zai/glm-4.7', timeout: int = 120) -> Dict[str, Any]:
        """通过本地 OpenClaw CLI 调用 LLM"""
        try:
            result = subprocess.run(
                ['openclaw', 'agent', '--local', '--prompt', prompt, '--model', model],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd='/home/node/clawd'
            )
            
            return {
                'status': 'completed' if result.returncode == 0 else 'failed',
                'exit_code': result.returncode,
                'output': result.stdout[-3000:] if result.stdout else '',
                'error': result.stderr[-500:] if result.stderr else ''
            }
        except subprocess.TimeoutExpired:
            return {'status': 'timeout', 'error': f'Exceeded {timeout}s'}
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def call_via_http(self, prompt: str, model: str = 'zai/glm-4.7', timeout: int = 120) -> Dict[str, Any]:
        """通过 Gateway HTTP API 调用 LLM"""
        try:
            headers = {}
            if self.gateway_token:
                headers['Authorization'] = f'Bearer {self.gateway_token}'
            
            response = requests.post(
                f'{self.gateway_url}/api/v1/agent/run',
                json={'prompt': prompt, 'model': model},
                headers=headers,
                timeout=timeout
            )
            
            return {
                'status': 'completed' if response.status_code == 200 else 'failed',
                'status_code': response.status_code,
                'output': response.text[-3000:] if response.text else '',
                'json': response.json() if response.status_code == 200 else None
            }
        except requests.Timeout:
            return {'status': 'timeout', 'error': f'HTTP timeout after {timeout}s'}
        except Exception as e:
            return {'status': 'error', 'error': str(e)}


# 任务代码生成器
def build_llm_task_code(prompt: str, model: str = 'zai/glm-4.7', method: str = 'cli') -> str:
    """生成 LLM 任务的 Python 代码"""
    
    if method == 'cli':
        return f'''
import subprocess
import json

try:
    result = subprocess.run(
        ['openclaw', 'agent', '--local', '--prompt', {repr(prompt)}, '--model', '{model}'],
        capture_output=True,
        text=True,
        timeout=120,
        cwd='/home/node/clawd'
    )
    
    print(json.dumps({{
        'status': 'completed' if result.returncode == 0 else 'failed',
        'exit_code': result.returncode,
        'output': result.stdout[-3000:] if result.stdout else '',
        'error': result.stderr[-500:] if result.stderr else ''
    }}))
except Exception as e:
    print(json.dumps({{'status': 'error', 'error': str(e)}}))
'''
    elif method == 'http':
        return f'''
import requests
import json

try:
    resp = requests.post(
        'http://host.docker.internal:18789/api/v1/agent/run',
        json={{'prompt': {repr(prompt)}, 'model': '{model}'}},
        timeout=120
    )
    
    print(json.dumps({{
        'status': 'completed' if resp.status_code == 200 else 'failed',
        'status_code': resp.status_code,
        'output': resp.text[:3000] if resp.text else ''
    }}))
except Exception as e:
    print(json.dumps({{'status': 'error', 'error': str(e)}}))
'''


if __name__ == '__main__':
    # 测试
    client = LLMClient()
    result = client.call_via_cli("Hello from Redis Swarm Worker")
    print(json.dumps(result, indent=2))
