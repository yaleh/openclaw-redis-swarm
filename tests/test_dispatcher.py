#!/usr/bin/env python3
"""
TDD Tests for Redis Swarm Dispatcher
Test-first development for non-blocking task dispatch
"""

import unittest
import json
import time
import sys
import os
from unittest.mock import Mock, patch, MagicMock

# Add parent to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestDispatcherNonBlocking(unittest.TestCase):
    """Test that dispatcher returns immediately without blocking"""
    
    def test_dispatch_returns_within_100ms(self):
        """Critical: Dispatch must return in <100ms regardless of task size"""
        from scripts.dispatcher import dispatch_task
        
        start = time.time()
        result = dispatch_task('inst-1', 'health-check', {})
        elapsed = (time.time() - start) * 1000
        
        self.assertLess(elapsed, 100, f"Dispatch took {elapsed}ms, must be <100ms")
        self.assertIn('task_id', result)
        self.assertEqual(result['state'], 'queued')
    
    def test_dispatch_does_not_wait_for_execution(self):
        """Dispatcher must not wait for worker to complete task"""
        from scripts.dispatcher import dispatch_task
        
        # Even with a long-running task description, should return immediately
        large_params = {'data': 'x' * 10000}
        
        start = time.time()
        result = dispatch_task('inst-1', 'docker-network', large_params)
        elapsed = time.time() - start
        
        self.assertLess(elapsed, 0.1)  # Must return in <100ms
        self.assertEqual(result['state'], 'queued')
        # Should not have execution results
        self.assertNotIn('execution_time', result)
    
    def test_dispatch_generates_unique_task_id(self):
        """Each dispatch must generate unique task ID"""
        from scripts.dispatcher import dispatch_task
        
        result1 = dispatch_task('inst-1', 'health-check', {})
        result2 = dispatch_task('inst-1', 'health-check', {})
        
        self.assertNotEqual(result1['task_id'], result2['task_id'])
        self.assertRegex(result1['task_id'], r'^[0-9a-f]{8}-')
    
    def test_dispatch_stores_task_in_redis(self):
        """Task must be stored in Redis queue for worker pickup"""
        from scripts.dispatcher import dispatch_task
        
        with patch('scripts.dispatcher.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_redis.return_value = mock_r
            
            result = dispatch_task('inst-1', 'e2e-test', {'count': 5})
            
            # Verify LPUSH was called with correct queue
            mock_r.lpush.assert_called_once()
            queue_name = mock_r.lpush.call_args[0][0]
            self.assertEqual(queue_name, 'swarm:tasks:inst-1')
            
            # Verify task data is valid JSON
            task_json = mock_r.lpush.call_args[0][1]
            task_data = json.loads(task_json)
            self.assertEqual(task_data['task_type'], 'e2e-test')
            self.assertEqual(task_data['params']['count'], 5)
    
    def test_dispatch_creates_status_tracking(self):
        """Dispatcher must create status entry for tracking"""
        from scripts.dispatcher import dispatch_task
        
        with patch('scripts.dispatcher.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_redis.return_value = mock_r
            
            result = dispatch_task('inst-2', 'cdp-screenshot', {})
            
            # Verify status hash was created
            mock_r.hset.assert_called()
            status_key = mock_r.hset.call_args[0][0]
            self.assertTrue(status_key.startswith('swarm:task:'))
            
            # Verify TTL was set
            mock_r.expire.assert_called_once()


class TestDispatcherErrorHandling(unittest.TestCase):
    """Test dispatcher error handling"""
    
    def test_dispatch_handles_redis_connection_error(self):
        """Must gracefully handle Redis connection failure"""
        from scripts.dispatcher import dispatch_task
        
        with patch('scripts.dispatcher.redis.Redis') as mock_redis:
            mock_redis.side_effect = Exception("Connection refused")
            
            result = dispatch_task('inst-1', 'health-check', {})
            
            self.assertEqual(result['state'], 'error')
            self.assertIn('error', result)
    
    def test_dispatch_validates_instance_name(self):
        """Must validate instance name format"""
        from scripts.dispatcher import dispatch_task
        
        with self.assertRaises(ValueError):
            dispatch_task('invalid-instance!', 'health-check', {})
    
    def test_dispatch_validates_task_type(self):
        """Must reject unknown task types"""
        from scripts.dispatcher import dispatch_task
        
        result = dispatch_task('inst-1', 'unknown-task', {})
        self.assertEqual(result['state'], 'error')
        self.assertIn('Unknown task type', result.get('error', ''))


class TestStatusQuery(unittest.TestCase):
    """Test status query functionality"""
    
    def test_query_returns_current_state(self):
        """Must return current task state from Redis"""
        from scripts.status import query_status
        
        with patch('scripts.status.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_r.hgetall.return_value = {
                b'state': b'running',
                b'started_at': b'2026-03-01T22:00:00Z'
            }
            mock_redis.return_value = mock_r
            
            status = query_status('test-task-id')
            
            self.assertEqual(status['state'], 'running')
    
    def test_query_returns_none_for_unknown_task(self):
        """Must return None for non-existent task"""
        from scripts.status import query_status
        
        with patch('scripts.status.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_r.hgetall.return_value = {}
            mock_redis.return_value = mock_r
            
            status = query_status('non-existent')
            self.assertIsNone(status)


if __name__ == '__main__':
    unittest.main(verbosity=2)
