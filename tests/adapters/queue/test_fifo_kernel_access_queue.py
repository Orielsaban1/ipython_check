"""Behaviour specific to the asyncio-based first-come-first-served queue."""

import asyncio

import pytest

from exec_server.adapters.queue.fifo_kernel_access_queue import FifoKernelAccessQueue
from exec_server.domain.errors import QueueTimeoutError

pytestmark = pytest.mark.anyio


async def take_a_turn(queue):
    async with queue.wait_for_turn():
        pass


async def test_twenty_waiters_are_served_in_arrival_order():
    queue = FifoKernelAccessQueue(maximum_waiting_requests=50, maximum_wait_seconds=5)
    served_order = []

    async def take_turn(number):
        async with queue.wait_for_turn():
            served_order.append(number)

    async with queue.wait_for_turn():
        waiters = []
        for number in range(20):
            waiters.append(asyncio.create_task(take_turn(number)))
            await asyncio.sleep(0)  # make the arrival order explicit
        await asyncio.sleep(0.01)
    await asyncio.gather(*waiters)
    assert served_order == list(range(20))


async def test_cancelled_waiter_leaves_the_line():
    queue = FifoKernelAccessQueue(maximum_waiting_requests=5, maximum_wait_seconds=5)
    async with queue.wait_for_turn():
        waiter = asyncio.create_task(take_a_turn(queue))
        await asyncio.sleep(0.01)
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert queue.waiting_request_count == 0
    assert not queue.is_turn_taken


async def test_timeout_message_says_how_long_it_waited():
    queue = FifoKernelAccessQueue(maximum_waiting_requests=5, maximum_wait_seconds=0.05)
    async with queue.wait_for_turn():
        with pytest.raises(QueueTimeoutError, match=r"Waited 0\.05 s"):
            await take_a_turn(queue)
    assert queue.waiting_request_count == 0
