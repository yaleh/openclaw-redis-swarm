"""
Redis Swarm - Integration Tests
End-to-end tests for dispatcher-worker flow with new task types
"""

import unittest
from unittest.mock import Mock, patch, call
import json
import sys
import os
import time
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from scripts.dispatcher import dispatch_task, validate_instance, validate_task_type
from scripts.worker_async import AsyncWorker


class TestDispatcherValidation(unittest.TestCase):
    """Test dispatcher input validation"""
    
    def test_valid_instance_names(self):
        """Should accept valid instance names"""
        # broadcast is handled separately by dispatch_broadcast
        valid = ['inst-1', 'inst-2', 'inst-3']
        for name in valid:
            self.assertTrue(validate_instance(name), f"Should accept {name}")
    
    def test_invalid_instance_names(self):
        """Should reject invalid instance names"""
        invalid = ['inst-4', 'worker-1', 'main', '', 'INST-1']
        for name in invalid:
            self.assertFalse(validate_instance(name), f"Should reject {name}")
    
    def test_valid_task_types(self):
        """Should accept valid task types including new ones"""
        valid = [
            'health-check', 'docker-network', 'cdp-screenshot', 'e2e-test',
            'llm-cli', 'llm-http', 'bash'
        ]
        for tt in valid:
            self.assertTrue(validate_task_type(tt), f"Should accept {tt}")
    
    def test_invalid_task_types(self):
        """Should reject unknown task types"""
        invalid = ['unknown', 'rm-rf', 'eval-code', '']
        for tt in invalid:
            self.assertFalse(validate_task_type(tt), f"Should reject {tt}")


class TestEndToEndFlow(unittest.TestCase):
    """Test complete dispatcher → worker → result flow"""
    
    @patch('scripts.dispatcher.redis.Redis')
    def test_dispatch_creates_task_entry(self, mock_redis_class):
        """Dispatch should create task entry in Redis"""
        mock_redis = Mock()
        mock_redis_class.return_value = mock_redis
        
        result = dispatch_task('inst-1', 'health-check', {})
        
        self.assertIn('task_id', result)
        self.assertEqual(result['instance'], 'inst-1')
        self.assertEqual(result['state'], 'queued')
        
        # Should push to queue
        mock_redis.lpush.assert_called_once()
        # Should create status hash
        mock_redis.hset.assert_called()
    
    @patch('scripts.worker_async.subprocess.run')
    def test_worker_processes_health_check(self, mock_run):
        """Worker should process health-check task end-to-end"""
        mock_run.return_value = Mock(
            returncode=0,
            stdout='{"redis": "ok", "disk": "ok"}',
            stderr=''
        )
        
        worker = AsyncWorker('inst-1')
        worker.redis_client = Mock()
        
        task = {
            'task_id': 'test-task-123',
            'task_type': 'health-check',
            'params': {}
        }
        
        result = worker.execute_task_sync(task)
        
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['exit_code'], 0)
        
        # Should publish state changes
        worker.redis_client.publish.assert_called()
        worker.redis_client.hset.assert_called()
    
    @patch('scripts.worker_async.subprocess.run')
    def test_worker_processes_llm_task(self, mock_run):
        """Worker should process llm-cli task"""
        mock_run.return_value = Mock(
            returncode=0,
            stdout='LLM analysis result here',
            stderr=''
        )
        
        worker = AsyncWorker('inst-1')
        worker.redis_client = Mock()
        
        task = {
            'task_id': 'llm-task-456',
            'task_type': 'llm-cli',
            'params': {'prompt': 'Analyze this', 'model': 'zai/glm-4.7'}
        }
        
        result = worker.execute_task_sync(task)
        
        self.assertEqual(result['status'], 'completed')
        # Verify openclaw command was constructed
        mock_run.assert_called_once()
        call_args = mock_run.call_args
        self.assertIn('openclaw', str(call_args))


class TestBroadcastPattern(unittest.TestCase):
    """Test broadcast dispatch pattern"""
    
    @patch('scripts.dispatcher.redis.Redis')
    def test_broadcast_creates_multiple_tasks(self, mock_redis_class):
        """Broadcast should create tasks for all instances"""
        mock_redis = Mock()
        mock_redis_class.return_value = mock_redis
        
        from scripts.dispatcher import dispatch_broadcast
        
        result = dispatch_broadcast('health-check', {})
        
        # dispatch_broadcast returns a list
        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 3)
        
        # Should push to 3 queues
        self.assertEqual(mock_redis.lpush.call_count, 3)


class TestResultCollection(unittest.TestCase):
    """Test result collection and aggregation"""
    
    @patch('scripts.collect.redis.Redis')
    def test_collect_aggregates_results(self, mock_redis_class):
        """Collector should aggregate multiple task results"""
        mock_redis = Mock()
        mock_redis_class.return_value = mock_redis
        
        # Simulate completed tasks
        mock_redis.hgetall.side_effect = [
            {
                'status': 'completed',
                'instance': 'inst-1',
                'stdout': '{"v_instance": 0.85}'
            },
            {
                'status': 'completed', 
                'instance': 'inst-2',
                'stdout': '{"v_instance": 0.90}'
            },
            {
                'status': 'failed',
                'instance': 'inst-3',
                'stderr': 'Timeout error'
            }
        ]
        
        from scripts.collect import collect_broadcast_results
        
        results = collect_broadcast_results(['t1', 't2', 't3'])
        
        self.assertEqual(results['summary']['total'], 3)
        self.assertEqual(results['summary']['completed'], 2)
        self.assertEqual(results['summary']['failed'], 1)
        self.assertAlmostEqual(results['summary']['avg_v_instance'], 0.88, places=1)


class TestConcurrencyAndIsolation(unittest.TestCase):
    """Test concurrent execution and process isolation"""
    
    def test_worker_thread_per_task(self):
        """Worker should spawn thread per task"""
        worker = AsyncWorker('inst-1')
        worker.redis_client = Mock()
        
        initial_threads = len(worker.active_threads)
        
        # Start async task
        worker.execute_task_async({
            'task_id': 'async-task',
            'task_type': 'health-check',
            'params': {}
        })
        
        # Should have spawned a thread
        self.assertEqual(len(worker.active_threads), initial_threads + 1)
        self.assertIn('async-task', worker.active_threads)
    
    @patch('scripts.worker_async.subprocess.run')
    def test_subprocess_isolation(self, mock_run):
        """Task crash should not kill worker"""
        mock_run.side_effect = Exception("Task crashed!")
        
        worker = AsyncWorker('inst-1')
        worker.redis_client = Mock()
        
        # This should not raise exception
        result = worker.run_subprocess({
            'task_type': 'bash',
            'task_id': 'crash-test'
        })
        
        self.assertEqual(result['status'], 'error')
        self.assertIn('crashed', result['error'])


class TestErrorHandling(unittest.TestCase):
    """Test error handling throughout the system"""
    
    @patch('scripts.dispatcher.redis.Redis')
    def test_dispatch_handles_redis_failure(self, mock_redis_class):
        """Dispatch should handle Redis connection failure"""
        mock_redis_class.side_effect = Exception("Redis down")
        
        result = dispatch_task('inst-1', 'health-check', {})
        
        self.assertIn('error', result)
        self.assertIn('Redis', result['error'])
    
    def test_worker_handles_malformed_task(self):
        """Worker should handle malformed task gracefully"""
        worker = AsyncWorker('inst-1')
        
        # Missing required fields - will return error code
        result = worker.run_subprocess({'task_type': 'unknown'})
        
        # unknown task type returns exit code 1
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['exit_code'], 1)


if __name__ == '__main__':
    try:
        import coverage
        cov = coverage.Coverage(source=[
            'scripts.dispatcher',
            'scripts.worker_async',
            'scripts.collect'
        ])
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
        
        # Fail if coverage < 80%
        total_coverage = cov.report(file=open('/dev/null', 'w'))
        if total_coverage < 80:
            print(f"\n❌ Coverage {total_coverage:.1f}% < 80% requirement")
            sys.exit(1)
        else:
            print(f"\n✅ Coverage {total_coverage:.1f}% >= 80% requirement")
        
        sys.exit(0 if result.wasSuccessful() else 1)
    except ImportError:
        unittest.main(verbosity=2)
