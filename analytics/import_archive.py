"""Extract regular-season Statcast columns from Jensen-holm/statcast-era-pitches."""
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as csv
import pyarrow.parquet as pq

from download import REQUIRED, YEARS


def extract(path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    archive = pq.ParquetFile(path)
    for year in YEARS:
        parts = []
        for batch in archive.iter_batches(columns=sorted(REQUIRED)):
            keep = pc.and_(pc.equal(pc.year(batch['game_date']), year),
                           pc.equal(batch['game_type'], 'R'))
            if pc.any(keep).as_py():
                parts.append(batch.filter(keep))
        table = pa.Table.from_batches(parts)
        # Preserve the first archive record for each pitch, including revised rows.
        keys = ['game_pk', 'at_bat_number', 'pitch_number']
        indexed = table.select(keys).append_column('position', pa.array(range(len(table))))
        unique = indexed.group_by(keys).aggregate([('position','min')])
        table = table.take(unique['position_min']).sort_by(
            [(column, 'ascending') for column in ['game_date', *keys]])
        dates = pc.cast(table['game_date'], pa.date32())
        table = table.set_column(table.schema.get_field_index('game_date'), 'game_date', dates)
        print(year, len(table), pc.count_distinct(table['game_pk']), flush=True)
        offset = 0
        for group in sorted(pc.value_counts(dates).to_pylist(), key=lambda r: r['values']):
            day, count = group['values'], group['counts']
            data = table.slice(offset, count)
            assert data['game_date'][0].as_py() == data['game_date'][-1].as_py() == day
            target = folder / f'{day}.csv.gz'
            with pa.CompressedOutputStream(str(target)+'.part', 'gzip') as stream:
                csv.write_csv(data, stream)
            Path(str(target)+'.part').replace(target)
            offset += count


if __name__ == '__main__':
    extract(Path(sys.argv[1]), Path(__file__).parent/'raw'/'mirror')
