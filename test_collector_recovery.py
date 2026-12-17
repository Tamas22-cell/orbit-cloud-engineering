import asyncio
import unittest

from app import supervise_collector


class CollectorRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_retries_and_caps_backoff(self):
        delays = []
        calls = 0

        async def collector():
            nonlocal calls
            calls += 1
            if calls == 9:
                raise asyncio.CancelledError()
            raise OSError("fixture")

        async def sleep(seconds):
            delays.append(seconds)

        with self.assertRaises(asyncio.CancelledError):
            await supervise_collector(collector, sleep)
        self.assertEqual(delays, [1, 2, 4, 8, 16, 32, 60, 60])

    async def test_unexpected_return_restarts(self):
        calls = 0
        delays = []

        async def collector():
            nonlocal calls
            calls += 1
            if calls == 2:
                raise asyncio.CancelledError()

        async def sleep(seconds):
            delays.append(seconds)

        with self.assertRaises(asyncio.CancelledError):
            await supervise_collector(collector, sleep)
        self.assertEqual(calls, 2)
        self.assertEqual(delays, [1])

    async def test_cancellation_during_backoff(self):
        async def collector():
            raise OSError("fixture")

        async def sleep(seconds):
            raise asyncio.CancelledError()

        with self.assertRaises(asyncio.CancelledError):
            await supervise_collector(collector, sleep)
