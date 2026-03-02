"""
Redis Swarm - Worker Task Types Tests
TDD for new task types in worker_async.py
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import json
import sys
import os

# Add parent to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from scripts.worker_async import AsyncWorker


class TestAsyncWorkerTaskTypes(unittest.TestCase):
    """Test Worker task type code generation"""
    
    def setUp(self):
        self.worker = AsyncWorker('inst-1')
    
    def test_health_check_task_code(self):
        """Should generate valid health-check code"""
        code = self.worker.build_task_code('health-check', {})
        
        self.assertIn('import redis', code)
        self.assertIn('r.ping()', code)
        self.assertIn('json.dumps', code)
        # Should be valid Python
        compile(code, '<string>', 'exec')
    
    def test_docker_network_task_code(self):
        """Should generate valid docker-network code with params"""
        code = self.worker.build_task_code('docker-network', {'target_p90_ms': 10})
        
        self.assertIn('172.21.0.9', code)  # Redis host
        self.assertIn('latencies.append', code)
        self.assertIn('v_instance', code)
        self.assertIn('10', code)  # Target parameter
        compile(code, '<string>', 'exec')
    
    def test_cdp_screenshot_task_code(self):
        """Should generate valid cdp-screenshot code"""
        code = self.worker.build_task_code('cdp-screenshot', {
            'urls': ['http://example.com', 'http://test.com']
        })
        
        self.assertIn('captured', code)
        self.assertIn('example.com', code)
        compile(code, '<string>', 'exec')
    
    def test_e2e_test_task_code(self):
        """Should generate valid e2e-test code"""
        code = self.worker.build_task_code('e2e-test', {
            'test_count': 10,
            'min_pass_rate': 0.8
        })
        
        self.assertIn('tests_run', code)
        self.assertIn('pass_rate', code)
        compile(code, '<string>', 'exec')
    
    def test_llm_cli_task_code(self):
        """Should generate valid llm-cli code"""
        code = self.worker.build_task_code('llm-cli', {
            'prompt': 'Analyze this code',
            'model': 'zai/glm-4.7'
        })
        
        self.assertIn('openclaw', code)
        self.assertIn('agent', code)
        self.assertIn('Analyze this code', code)
        self.assertIn('zai/glm-4.7', code)
        self.assertIn('--local', code)
        compile(code, '<string>', 'exec')
    
    def test_llm_cli_default_model(self):
        """Should use default model when not specified"""
        code = self.worker.build_task_code('llm-cli', {'prompt': 'Test'})
        self.assertIn('zai/glm-4.7', code)
    
    def test_bash_task_code(self):
        """Should generate valid bash code"""
        code = self.worker.build_task_code('bash', {
            'command': 'df -h && free -m'
        })
        
        self.assertIn('subprocess.run', code)
        self.assertIn('shell=True', code)
        self.assertIn('df -h && free -m', code)
        compile(code, '<string>', 'exec')
    
    def test_unknown_task_type(self):
        """Should return error code for unknown task type"""
        code = self.worker.build_task_code('unknown-task', {})
        
        self.assertIn('error', code.lower())
        self.assertIn('Unknown task type', code)
        compile(code, '<string>', 'exec')
    
    def test_special_char_escaping_in_prompt(self):
        """Should properly escape special chars in LLM prompts"""
        code = self.worker.build_task_code('llm-cli', {
            'prompt': 'Test with "quotes" and \n newlines'
        })
        # Should compile without syntax error
        compile(code, '<string>', 'exec')
    
    def test_special_char_escaping_in_bash(self):
        """Should properly escape special chars in bash commands"""
        code = self.worker.build_task_code('bash', {
            'command': 'echo "$VAR" && cat <<EOF\nline1\nline2\nEOF'
        })
        compile(code, '<string>', 'exec')


class TestAsyncWorkerExecution(unittest.TestCase):
    """Test Worker task execution"""
    
    def setUp(self):
        self.worker = AsyncWorker('inst-1')
    
    @patch('scripts.worker_async.subprocess.run')
    def test_successful_subprocess_execution(self, mock_run):
        """Should handle successful subprocess completion"""
        mock_run.return_value = Mock(
            returncode=0,
            stdout='{"status": "ok"}',
            stderr=''
        )
        
        result = self.worker.run_subprocess({
            'task_type': 'health-check',
            'task_id': 'test-123'
        })
        
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['exit_code'], 0)
    
    @patch('scripts.worker_async.subprocess.run')
    def test_failed_subprocess_execution(self, mock_run):
        """Should handle failed subprocess"""
        mock_run.return_value = Mock(
            returncode=1,
            stdout='',
            stderr='Error occurred'
        )
        
        result = self.worker.run_subprocess({
            'task_type': 'health-check',
            'task_id': 'test-123'
        })
        
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['exit_code'], 1)
    
    @patch('scripts.worker_async.subprocess.run')
    def test_subprocess_timeout(self, mock_run):
        """Should handle subprocess timeout"""
        from subprocess import TimeoutExpired
        mock_run.side_effect = TimeoutExpired(cmd=['python'], timeout=300)
        
        result = self.worker.run_subprocess({
            'task_type': 'llm-cli',
            'task_id': 'test-123'
        })
        
        self.assertEqual(result['status'], 'timeout')
    
    @patch('scripts.worker_async.subprocess.run')
    def test_stdout_truncation(self, mock_run):
        """Should truncate long stdout to 1000 chars"""
        long_output = 'x' * 2000
        mock_run.return_value = Mock(returncode=0, stdout=long_output, stderr='')
        
        result = self.worker.run_subprocess({
            'task_type': 'llm-cli',
            'task_id': 'test-123'
        })
        
        self.assertEqual(len(result['stdout']), 1000)


class TestAsyncWorkerRedisIntegration(unittest.TestCase):
    """Test Worker Redis integration"""
    
    def setUp(self):
        self.worker = AsyncWorker('inst-1')
        self.worker.redis_client = Mock()
    
    def test_publish_state(self):
        """Should publish state to Redis"""
        self.worker.publish_state('task-123', 'running')
        
        # Should update hash
        self.worker.redis_client.hset.assert_any_call(
            'swarm:task:task-123', 'state', 'running'
        )
        # Should publish to channel
        self.worker.redis_client.publish.assert_called_once()
    
    def test_publish_result(self):
        """Should publish result to Redis"""
        result = {'status': 'completed', 'exit_code': 0}
        self.worker.publish_result('task-123', result)
        
        # Should update hash with result fields
        calls = self.worker.redis_client.hset.call_args_list
        self.assertTrue(any('completed_at' in str(c) for c in calls))


class TestAsyncWorkerValidation(unittest.TestCase):
    """Test input validation"""
    
    def setUp(self):
        self.worker = AsyncWorker('inst-1')
    
    def test_valid_instance_id_regex(self):
        """Should accept valid instance IDs"""
        valid_ids = ['inst-1', 'inst-2', 'inst-3']
        for id in valid_ids:
            worker = AsyncWorker(id)
            self.assertEqual(worker.instance_id, id)
    
    def test_task_with_empty_params(self):
        """Should handle empty params gracefully"""
        code = self.worker.build_task_code('health-check', {})
        compile(code, '<string>', 'exec')  # Should not raise


if __name__ == '__main__':
    try:
        import coverage
        cov = coverage.Coverage(source=['scripts.worker_async'])
        cov.start()
        
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromModule(sys.modules[__name__])
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)
        
        cov.stop()
        cov.save()
        print("\n" + "="*60)
        print("Coverage Report:")
        cov.report()
        
        sys.exit(0 if result.wasSuccessful() else 1)
    except ImportError:
        unittest.main(verbosity=2)
