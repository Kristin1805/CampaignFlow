from dataclasses import dataclass
from itertools import islice

from campaignflow.exports.constants import BATCH_SIZE
from campaignflow.exports.generators.base import ExportWorksheet


@dataclass
class PreparedSheet:
    name: str
    columns: tuple
    queryset: object
    count: int
    provider: object
    table: object = None

    def worksheet(self, progress, manifest, summaries):
        def rows():
            iterator = self.queryset.iterator(chunk_size=BATCH_SIZE)
            total = 0
            try:
                while batch := list(islice(iterator, BATCH_SIZE)):
                    self.provider.prepare_batch(batch, self.columns)
                    for row in batch:
                        campaign, client = self.provider.scope(row)
                        if campaign in manifest and manifest[campaign] != client:
                            from campaignflow.exports.exceptions import ExportStateConflict
                            raise ExportStateConflict("A campaign changed client during export.")
                        manifest[campaign] = client
                        total += 1
                        yield tuple(row.get(col.path) for col in self.columns)
                    progress(len(batch), False)
                summaries.append({"name": self.name, "rows": total, "columns": [column.key for column in self.columns]})
                progress(0, True)
            finally:
                iterator.close()
        return ExportWorksheet(name=self.name, columns=self.columns, rows=rows())
