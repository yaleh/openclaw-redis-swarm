"""
Redis Swarm - LLM Client Tests
TDD for llm_client.py
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import json
import sys
import os

# Add parent to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from scripts.llm_client import LLMClient, build_llm_task_code


class TestLLMClientInit(unittest.TestCase):
    """Test LLMClient initialization"""
    
    def test_default_initialization(self):
        """Should initialize with default values"""
        client = LLMClient()
        self.assertEqual(client.gateway_url, 'http://host.docker.internal:18789')
        self.assertIsNone(client.gateway_token)
    
    def test_custom_initialization(self):
        """Should accept custom gateway URL and token"""
        client = LLMClient(
            gateway_url='http://custom:8080',
            gateway_token='test-token-123'
        )
        self.assertEqual(client.gateway_url, 'http://custom:8080')
        self.assertEqual(client.gateway_token, 'test-token-123')


class TestCallViaCLI(unittest.TestCase):
    """Test CLI-based LLM invocation"""
    
    @patch('scripts.llm_client.subprocess.run')
    def test_successful_cli_call(self, mock_run):
        """Should return success when CLI executes successfully"""
        mock_run.return_value = Mock(
            returncode=0,
            stdout='Analysis complete',
            stderr=''
        )
        
        client = LLMClient()
        result = client.call_via_cli("Test prompt", "zai/glm-4.7")
        
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['exit_code'], 0)
        self.assertEqual(result['output'], 'Analysis complete')
        mock_run.assert_called_once()
    
    @patch('scripts.llm_client.subprocess.run')
    def test_failed_cli_call(self, mock_run):
        """Should return failed when CLI returns non-zero"""
        mock_run.return_value = Mock(
            returncode=1,
            stdout='',
            stderr='Error: model not found'
        )
        
        client = LLMClient()
        result = client.call_via_cli("Test prompt")
        
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['exit_code'], 1)
        self.assertIn('Error', result['error'])
    
    @patch('scripts.llm_client.subprocess.run')
    def test_cli_timeout(self, mock_run):
        """Should handle timeout exception"""
        from subprocess import TimeoutExpired
        mock_run.side_effect = TimeoutExpired(cmd=['openclaw'], timeout=120)
        
        client = LLMClient()
        result = client.call_via_cli("Test prompt")
        
        self.assertEqual(result['status'], 'timeout')
        self.assertIn('120s', result['error'])
    
    @patch('scripts.llm_client.subprocess.run')
    def test_cli_exception(self, mock_run):
        """Should handle general exceptions"""
        mock_run.side_effect = Exception("CLI not found")
        
        client = LLMClient()
        result = client.call_via_cli("Test prompt")
        
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['error'], 'CLI not found')
    
    @patch('scripts.llm_client.subprocess.run')
    def test_output_truncation(self, mock_run):
        """Should truncate long outputs to 3000 chars"""
        long_output = 'x' * 5000
        mock_run.return_value = Mock(returncode=0, stdout=long_output, stderr='')
        
        client = LLMClient()
        result = client.call_via_cli("Test prompt")
        
        self.assertEqual(len(result['output']), 3000)


class TestCallViaHTTP(unittest.TestCase):
    """Test HTTP-based LLM invocation"""
    
    @patch('scripts.llm_client.requests.post')
    def test_successful_http_call(self, mock_post):
        """Should return success for HTTP 200"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{"result": "success"}'
        mock_response.json.return_value = {'result': 'success'}
        mock_post.return_value = mock_response
        
        client = LLMClient()
        result = client.call_via_http("Test prompt")
        
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['status_code'], 200)
        mock_post.assert_called_once()
    
    @patch('scripts.llm_client.requests.post')
    def test_http_with_auth(self, mock_post):
        """Should include auth header when token provided"""
        mock_response = Mock(status_code=200, text='', json=lambda: {})
        mock_post.return_value = mock_response
        
        client = LLMClient(gateway_token='secret-token')
        client.call_via_http("Test prompt")
        
        call_args = mock_post.call_args
        headers = call_args[1]['headers']
        self.assertEqual(headers['Authorization'], 'Bearer secret-token')
    
    @patch('scripts.llm_client.requests.post')
    def test_http_failure(self, mock_post):
        """Should return failed for non-200 status"""
        mock_response = Mock(status_code=500, text='Server error')
        mock_post.return_value = mock_response
        
        client = LLMClient()
        result = client.call_via_http("Test prompt")
        
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['status_code'], 500)
    
    @patch('scripts.llm_client.requests.post')
    def test_http_timeout(self, mock_post):
        """Should handle HTTP timeout"""
        import requests
        mock_post.side_effect = requests.Timeout()
        
        client = LLMClient()
        result = client.call_via_http("Test prompt")
        
        self.assertEqual(result['status'], 'timeout')


class TestBuildLLMTaskCode(unittest.TestCase):
    """Test task code generation"""
    
    def test_cli_method_code_generation(self):
        """Should generate valid Python code for CLI method"""
        code = build_llm_task_code("Analyze this", "zai/glm-4.7", "cli")
        
        self.assertIn("subprocess.run", code)
        self.assertIn("openclaw", code)
        self.assertIn("Analyze this", code)
        self.assertIn("zai/glm-4.7", code)
        self.assertIn("json.dumps", code)
    
    def test_http_method_code_generation(self):
        """Should generate valid Python code for HTTP method"""
        code = build_llm_task_code("Analyze this", "zai/glm-4.7", "http")
        
        self.assertIn("requests.post", code)
        self.assertIn("host.docker.internal:18789", code)
        self.assertIn("Analyze this", code)
    
    def test_default_model(self):
        """Should use default model when not specified"""
        code = build_llm_task_code("Test prompt", method="cli")
        self.assertIn("zai/glm-4.7", code)  # Default model
    
    def test_code_escaping(self):
        """Should properly escape special characters in prompt"""
        code = build_llm_task_code('Test with "quotes" and \\ backslash', method="cli")
        # Should be valid Python syntax
        try:
            compile(code, '<string>', 'exec')
        except SyntaxError as e:
            self.fail(f"Generated code has syntax error: {e}")


class TestIntegrationPatterns(unittest.TestCase):
    """Test integration patterns with Worker"""
    
    def test_result_format_for_worker(self):
        """Result format should be compatible with worker expectations"""
        with patch('scripts.llm_client.subprocess.run') as mock_run:
            mock_run.return_value = Mock(
                returncode=0,
                stdout='{"v_instance": 0.85}',
                stderr=''
            )
            
            client = LLMClient()
            result = client.call_via_cli("Test")
            
            # Should have keys that worker can store in Redis
            self.assertIn('status', result)
            self.assertIn('exit_code', result)
            self.assertIn('output', result)
    
    def test_error_result_format(self):
        """Error results should also be worker-compatible"""
        with patch('scripts.llm_client.subprocess.run') as mock_run:
            mock_run.side_effect = Exception("Connection failed")
            
            client = LLMClient()
            result = client.call_via_cli("Test")
            
            self.assertIn('status', result)
            self.assertEqual(result['status'], 'error')
            self.assertIn('error', result)


if __name__ == '__main__':
    # Run with coverage
    try:
        import coverage
        cov = coverage.Coverage(source=['scripts.llm_client'])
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
        # Run without coverage if not installed
        unittest.main(verbosity=2)
