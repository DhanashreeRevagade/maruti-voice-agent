"""Failure injection for evals."""

from agent.stores.json_file import JsonFileStore


class FlakyStore(JsonFileStore):
    """Fails the first `fail_times` save_booking calls with an error, like a sheet outage."""

    def __init__(self, path, fail_times: int):
        super().__init__(path)
        self.fail_times = fail_times

    async def save_booking(self, record):
        if self.fail_times > 0:
            self.fail_times -= 1
            raise RuntimeError("simulated sheet outage")
        await super().save_booking(record)


class ScriptedStore(JsonFileStore):
    """Availability failure modes: 'slots_down' (the availability system errors) and
    'full' (it answers, but every slot is taken). The two must be told apart to the caller."""

    def __init__(self, path, mode: str):
        super().__init__(path)
        self.mode = mode

    async def taken_slots(self, kind, date, location):
        if self.mode == "slots_down":
            raise RuntimeError("simulated availability outage")
        if self.mode == "full":
            from agent.usecases.slots import TIMES
            return set(TIMES)
        return await super().taken_slots(kind, date, location)
