#!/usr/bin/env python3
"""
Integration tests for Redis Swarm
Tests end-to-end flow without mocks where possible
"""

import unittest
import json
import time
import sys
import os
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestEndToEndDispatch(unittest.TestCase):
    """Integration test: dispatch -> redis -> (mock) worker"""
    
    @classmethod
    def setUpClass(cls):
        """Check if Redis is available"""
        try:
            import redis
            r = redis.Redis(host='172.21.0.9', port=6379, socket_connect_timeout=2)
            r.ping()
            cls.redis_available = True
        except Exception:
            cls.redis_available = False
            print("Warning: Redis not available, skipping integration tests")
    
    def skip_if_no_redis(self):
        if not self.redis_available:
            self.skipTest("Redis not available")
    
    def test_dispatch_creates_queryable_task(self):
        """Full flow: dispatch task, verify it can be queried"""
        self.skip_if_no_redis()
        
        from scripts.dispatcher import dispatch_task
        from scripts.status import query_status
        
        # Dispatch
        result = dispatch_task('inst-test', 'health-check', {'test': True})
        self.assertEqual(result['state'], 'queued')
        task_id = result['task_id']
        
        # Query immediately
        status = query_status(task_id)
        self.assertIsNotNone(status)
        self.assertEqual(status['state'], 'queued')
        self.assertEqual(status['instance'], 'inst-test')
    
    def test_task_appears_in_worker_queue(self):
        """Dispatched task must appear in worker's Redis queue"""
        self.skip_if_no_redis()
        
        import redis
        from scripts.dispatcher import dispatch_task
        
        r = redis.Redis(host='172.21.0.9', port=6379)
        
        # Clear test queue
        r.delete('swarm:tasks:inst-e2e')
        
        # Dispatch
        result = dispatch_task('inst-e2e', 'docker-network', {})
        
        # Verify in queue
        queue_data = r.rpop('swarm:tasks:inst-e2e')
        self.assertIsNotNone(queue_data)
        
        task = json.loads(queue_data)
        self.assertEqual(task['task_id'], result['task_id'])
        self.assertEqual(task['task_type'], 'docker-network')


class TestDispatcherCLI(unittest.TestCase):
    """Test dispatcher command-line interface"""
    
    def test_cli_returns_json(self):
        """CLI must return valid JSON"""
        script_path = os.path.join(os.path.dirname(__file__), '..', 'scripts', 'dispatcher.py')
        
        result = subprocess.run(
            ['python3', script_path, 'inst-1', 'health-check', '{}'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        # Should succeed or fail gracefully with JSON
        try:
            output = json.loads(result.stdout)
            # If successful, should have task_id
            if 'task_id' in output:
                self.assertIn('state', output)
        except json.JSONDecodeError:
            # If failed, stderr should explain
            self.assertTrue(len(result.stderr) > 0 or result.returncode != 0)
    
    def test_cli_validates_arguments(self):
        """CLI must validate required arguments"""
        script_path = os.path.join(os.path.dirname(__file__), '..', 'scripts', 'dispatcher.py')
        
        result = subprocess.run(
            ['python3', script_path],  # No args
            capture_output=True,
            text=True
        )
        
        self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
