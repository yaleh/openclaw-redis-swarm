#!/usr/bin/env python3
"""
TDD Tests for Redis Swarm Worker (Supervisor mode)
Tests for async worker process that runs independently of OpenClaw
"""

import unittest
import json
import time
import sys
import os
from unittest.mock import Mock, patch, MagicMock, call

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestWorkerProcessLifecycle(unittest.TestCase):
    """Test worker process lifecycle management"""
    
    def test_worker_polls_redis_queue(self):
        """Worker must poll Redis queue for tasks"""
        from scripts.worker_async import AsyncWorker
        
        with patch('scripts.worker_async.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            # Simulate one task then timeout
            mock_r.brpop.side_effect = [
                ('swarm:tasks:inst-1', json.dumps({'task_id': 't1'})),
                None  # Timeout on second call
            ]
            mock_redis.return_value = mock_r
            
            worker = AsyncWorker('inst-1')
            
            # Run one iteration
            with patch.object(worker, 'execute_task_async'):
                worker.poll_once()
            
            mock_r.brpop.assert_called_with('swarm:tasks:inst-1', timeout=30)
    
    def test_worker_spawns_thread_per_task(self):
        """Each task must be handled in separate thread"""
        from scripts.worker_async import AsyncWorker
        import threading
        
        worker = AsyncWorker('inst-1')
        
        with patch('scripts.worker_async.redis.Redis'):
            with patch.object(worker, 'execute_task_async') as mock_exec:
                with patch('threading.Thread') as mock_thread:
                    mock_thread_instance = MagicMock()
                    mock_thread.return_value = mock_thread_instance
                    
                    task = {'task_id': 't1', 'task_type': 'health-check'}
                    worker.handle_task(task)
                    
                    mock_thread.assert_called_once()
                    self.assertTrue(mock_thread_instance.daemon)
                    mock_thread_instance.start.assert_called_once()
    
    def test_worker_updates_state_running(self):
        """Worker must update state to RUNNING when starting task"""
        from scripts.worker_async import AsyncWorker
        
        with patch('scripts.worker_async.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_redis.return_value = mock_r
            
            worker = AsyncWorker('inst-1')
            
            with patch.object(worker, 'run_subprocess', return_value={'exit_code': 0}):
                task = {'task_id': 't1', 'task_type': 'health-check', 'params': {}}
                worker.execute_task_sync(task)  # Direct call for testing
                
                # Verify state was published as running
                calls = mock_r.publish.call_args_list
                states = [json.loads(c[0][1])['state'] for c in calls]
                self.assertIn('running', states)


class TestWorkerTaskExecution(unittest.TestCase):
    """Test task execution isolation"""
    
    def test_task_runs_in_subprocess(self):
        """Actual work must run in subprocess, not thread"""
        from scripts.worker_async import AsyncWorker
        
        worker = AsyncWorker('inst-1')
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='ok', stderr='')
            
            task = {
                'task_id': 't1',
                'task_type': 'docker-network',
                'params': {'target_p90_ms': 5}
            }
            
            result = worker.run_subprocess(task)
            
            mock_run.assert_called_once()
            self.assertEqual(result['exit_code'], 0)
    
    def test_subprocess_timeout_handled(self):
        """Subprocess timeout must be caught and reported"""
        from scripts.worker_async import AsyncWorker
        import subprocess
        
        worker = AsyncWorker('inst-1')
        
        with patch('subprocess.run') as mock_run:
            mock_run.side_effect = subprocess.TimeoutExpired(cmd='test', timeout=300)
            
            task = {'task_id': 't1', 'task_type': 'long-task', 'params': {}}
            result = worker.run_subprocess(task)
            
            self.assertEqual(result['status'], 'timeout')
    
    def test_subprocess_crash_does_not_kill_worker(self):
        """Subprocess crash must be isolated from worker"""
        from scripts.worker_async import AsyncWorker
        
        worker = AsyncWorker('inst-1')
        
        with patch('subprocess.run') as mock_run:
            mock_run.side_effect = Exception("Segmentation fault")
            
            task = {'task_id': 't1', 'task_type': 'crash-task', 'params': {}}
            result = worker.run_subprocess(task)
            
            # Should return error, not raise
            self.assertEqual(result['status'], 'error')
            self.assertIn('Segmentation fault', result['error'])


class TestWorkerResultPublishing(unittest.TestCase):
    """Test result publishing to Redis"""
    
    def test_successful_result_published(self):
        """Successful completion must publish result"""
        from scripts.worker_async import AsyncWorker
        
        with patch('scripts.worker_async.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_redis.return_value = mock_r
            
            worker = AsyncWorker('inst-1')
            
            result = {
                'status': 'completed',
                'v_instance': 0.92,
                'metrics': {'p90_ms': 3.2}
            }
            
            worker.publish_result('task-123', result)
            
            mock_r.publish.assert_called_once()
            channel = mock_r.publish.call_args[0][0]
            self.assertEqual(channel, 'swarm:results')
            
            message = json.loads(mock_r.publish.call_args[0][1])
            self.assertEqual(message['type'], 'task_result')
            self.assertEqual(message['instance'], 'inst-1')
            self.assertEqual(message['result']['v_instance'], 0.92)
    
    def test_state_changes_published(self):
        """State transitions must be published"""
        from scripts.worker_async import AsyncWorker
        
        with patch('scripts.worker_async.redis.Redis') as mock_redis:
            mock_r = MagicMock()
            mock_redis.return_value = mock_r
            
            worker = AsyncWorker('inst-1')
            worker.publish_state('task-456', 'running')
            
            mock_r.publish.assert_called_once()
            message = json.loads(mock_r.publish.call_args[0][1])
            self.assertEqual(message['state'], 'running')


if __name__ == '__main__':
    unittest.main(verbosity=2)
