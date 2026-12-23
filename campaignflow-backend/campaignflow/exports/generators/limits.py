from campaignflow.exports.constants import record_limit, MAX_CELLS, MAX_TEXT_BYTES, MAX_COLUMNS
from campaignflow.exports.exceptions import ExportLimitExceeded


class GenerationLimits:
    def __init__(self):
        self.rows = self.cells = self.bytes = 0

    def add(self, values, *, header=False):
        if not values or len(values) > MAX_COLUMNS:
            raise ExportLimitExceeded("Unsupported number of columns.")
        self.rows += int(not header)
        self.cells += len(values)
        self.bytes += sum(len(str(value).encode("utf-8")) for value in values)
        if self.rows > record_limit() or self.cells > MAX_CELLS or self.bytes > MAX_TEXT_BYTES:
            raise ExportLimitExceeded()
