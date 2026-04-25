"""
Background Task Queue
Runs tasks in worker threads without blocking the main Flask request cycle.
Supports: email sending, notification dispatch, cleanup jobs, custom tasks.
"""

import queue
import threading
import logging
import json
import time
from datetime import datetime
from typing import Callable, Dict, Any, Optional

logger = logging.getLogger(__name__)


class Task:
    def __init__(self, name: str, func: Callable, args: tuple = (), kwargs: dict = None, task_id: str = None):
        self.task_id = task_id or f"{name}-{int(time.time() * 1000)}"
        self.name = name
        self.func = func
        self.args = args
        self.kwargs = kwargs or {}
        self.created_at = datetime.utcnow()
        self.status = 'pending'
        self.result = None
        self.error = None

    def run(self):
        self.status = 'running'
        try:
            self.result = self.func(*self.args, **self.kwargs)
            self.status = 'done'
            logger.info(f"✅ Task [{self.name}] completed successfully")
        except Exception as e:
            self.status = 'failed'
            self.error = str(e)
            logger.error(f"❌ Task [{self.name}] failed: {e}")
        return self


class TaskQueue:
    """Thread-safe background task queue with multiple worker threads."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self._queue = queue.Queue(maxsize=100)
        self._workers = []
        self._running = False
        self._completed: Dict[str, Task] = {}
        self._stats = {
            'total_enqueued': 0,
            'total_completed': 0,
            'total_failed': 0,
            'started_at': datetime.utcnow().isoformat()
        }
        self._app = None

    def init_app(self, app, num_workers: int = 2):
        """Initialize queue with Flask app context and start workers."""
        self._app = app
        self._running = True
        for i in range(num_workers):
            t = threading.Thread(
                target=self._worker_loop,
                name=f"TaskWorker-{i+1}",
                daemon=True
            )
            t.start()
            self._workers.append(t)
        logger.info(f"🔧 Task queue started with {num_workers} workers")

    def _worker_loop(self):
        """Worker thread main loop."""
        while self._running:
            try:
                task: Task = self._queue.get(timeout=1.0)
                logger.info(f"⚙️  Worker [{threading.current_thread().name}] picked up [{task.name}]")

                if self._app:
                    with self._app.app_context():
                        task.run()
                else:
                    task.run()

                self._completed[task.task_id] = task
                if task.status == 'done':
                    self._stats['total_completed'] += 1
                else:
                    self._stats['total_failed'] += 1

                self._queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Worker error: {e}")

    def enqueue(self, name: str, func: Callable, *args, **kwargs) -> str:
        """Add a task to the queue. Returns task_id."""
        task = Task(name=name, func=func, args=args, kwargs=kwargs)
        try:
            self._queue.put_nowait(task)
            self._stats['total_enqueued'] += 1
            logger.info(f"📥 Enqueued task [{name}] (id: {task.task_id})")
            return task.task_id
        except queue.Full:
            logger.warning(f"⚠️  Queue full, task [{name}] dropped")
            return None

    def get_task(self, task_id: str) -> Optional[Dict]:
        task = self._completed.get(task_id)
        if task:
            return {
                'task_id': task.task_id,
                'name': task.name,
                'status': task.status,
                'result': task.result,
                'error': task.error,
                'created_at': task.created_at.isoformat()
            }
        return None

    def get_stats(self) -> Dict:
        return {
            **self._stats,
            'queue_size': self._queue.qsize(),
            'workers': len(self._workers),
            'completed_cache': len(self._completed)
        }

    def shutdown(self):
        self._running = False
        logger.info("Task queue shutting down...")


# Singleton instance
task_queue = TaskQueue()
