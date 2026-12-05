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
