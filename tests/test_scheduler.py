"""调度器自测：并发上限和队列消费。

不启动浏览器，把 run_task 换成延时假任务。
"""

import asyncio
import unittest

from app import runner


class SchedulerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_run_task = runner.run_task
        self.original_advance = runner._advance_batch
        self.active = 0
        self.max_active = 0
        self.done = 0

        async def fake_run_task(run_id):
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            await asyncio.sleep(0.05)
            self.active -= 1
            self.done += 1

        async def fake_advance(run_id):
            return None

        runner.run_task = fake_run_task
        runner._advance_batch = fake_advance
        await runner.start_workers(2)

    async def asyncTearDown(self):
        await runner.stop_workers()
        runner.run_task = self.original_run_task
        runner._advance_batch = self.original_advance

    async def test_concurrency_limit(self):
        for index in range(5):
            runner.schedule(f"fake-{index}")

        for _ in range(200):
            if self.done == 5:
                break
            await asyncio.sleep(0.01)

        self.assertEqual(self.done, 5)
        self.assertLessEqual(self.max_active, 2)
        self.assertGreaterEqual(self.max_active, 2)


if __name__ == "__main__":
    unittest.main()
