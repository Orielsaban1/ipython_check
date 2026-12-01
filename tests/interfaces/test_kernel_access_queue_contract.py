import asyncio

import pytest

from exec_server.domain.errors import QueueFullError, QueueTimeoutError

pytestmark = pytest.mark.anyio


async def hold_a_turn_briefly(queue):
    async with queue.wait_for_turn():
        pass


async def test_turn_is_taken_until_released(any_access_queue):
    async with any_access_queue.wait_for_turn():
        assert any_access_queue.is_turn_taken
    assert not any_access_queue.is_turn_taken


async def test_turns_are_granted_one_at_a_time_in_arrival_order(any_access_queue):
    finished_order, holders = [], []

    async def take_turn(number):
        async with any_access_queue.wait_for_turn():
            holders.append(number)
            assert len(holders) == 1  # never two holders at once
            await asyncio.sleep(0.01)
            finished_order.append(number)
            holders.remove(number)

    async with any_access_queue.wait_for_turn():
        waiters = [asyncio.create_task(take_turn(number)) for number in range(2)]
        await asyncio.sleep(0.02)
        assert any_access_queue.waiting_request_count == 2
    await asyncio.gather(*waiters)
    assert finished_order == [0, 1]
    assert any_access_queue.waiting_request_count == 0


async def test_turn_is_released_when_the_holder_raises(any_access_queue):
    with pytest.raises(RuntimeError, match="inside"):
        async with any_access_queue.wait_for_turn():
            raise RuntimeError("inside")
    assert not any_access_queue.is_turn_taken


async def test_waiting_when_the_line_is_full_raises(any_access_queue):
    async with any_access_queue.wait_for_turn():
        waiters = [asyncio.create_task(hold_a_turn_briefly(any_access_queue)) for _ in range(2)]
        await asyncio.sleep(0.02)
        with pytest.raises(QueueFullError):
            async with any_access_queue.wait_for_turn():
                pass
        assert any_access_queue.waiting_request_count == 2  # the rejected caller was not counted
    await asyncio.gather(*waiters)


async def test_waiting_too_long_raises(any_access_queue):
    async with any_access_queue.wait_for_turn():
        with pytest.raises(QueueTimeoutError):
            async with any_access_queue.wait_for_turn():
                pass
        assert any_access_queue.waiting_request_count == 0
