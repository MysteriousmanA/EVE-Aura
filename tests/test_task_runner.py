from __future__ import annotations

import threading
import unittest

from eve_aura.services.concurrency import TaskRunner


class TaskRunnerTests(unittest.TestCase):
    def test_stop_interrupts_runner_wait(self):
        started = threading.Event()
        results = []

        def target(runner):
            started.set()
            results.append(runner.wait(30.0))

        runner = TaskRunner(target=target, name="wait-test")
        runner.start()
        self.assertTrue(started.wait(1.0))

        self.assertTrue(runner.stop(timeout=1.0))

        self.assertEqual(results, [True])
        self.assertFalse(runner.is_alive())


if __name__ == "__main__":
    unittest.main()
