from core.events import AsyncEventDispatcher
from tests.helpers import run_async


def test_async_event_dispatcher_fans_out_to_active_subscribers() -> None:
    async def scenario() -> None:
        dispatcher = AsyncEventDispatcher()
        async with dispatcher.subscribe() as first, dispatcher.subscribe() as second:
            await dispatcher.publish("task_created", {"task_id": "task-1"})

            first_event = await first.get()
            second_event = await second.get()

        assert first_event.name == "task_created"
        assert first_event.payload == {"task_id": "task-1"}
        assert second_event == first_event

    run_async(scenario())
