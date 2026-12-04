"""Read exported Excel worksheets without assuming a fixed header position."""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook

REQUIRED = {'arg', 'timestamp', 'dragging', 'name'}

def read_workbook(path, *, header='auto', sheets=None):
    """Return mapping of sheet names to raw frames; invalid/empty sheets are empty.

    header is 'auto' or a zero-based Excel row index. Source row is one-based.
    Raw strings (including 'null') are retained until standardization.
    """
    if header != 'auto' and (not isinstance(header, int) or header < 0):
        raise ValueError('header must be auto or a nonnegative row index')
    book = load_workbook(Path(path), read_only=True, data_only=True)
    result = {}
    try:
        wanted = book.sheetnames if sheets is None else list(sheets)
        for name in wanted:
            ws = book[name]
            rows = enumerate(ws.values, 1)
            fields = None
            for row_no, row in rows:
                labels = [str(x).strip().lower() if x is not None else '' for x in row]
                if (header == 'auto' and REQUIRED.issubset(labels)) or (header != 'auto' and row_no == header+1):
                    fields = [(i, s) for i, s in enumerate(labels) if s]
                    if len({s for _,s in fields}) != len(fields):
                        raise ValueError(f'{name}: duplicate column labels')
                    break
                if header == 'auto' and row_no >= 50:
                    break
            if fields is None or not REQUIRED.issubset(s for _,s in fields):
                result[name] = pd.DataFrame()
                continue
            indices, names = zip(*fields)
            if 'source_row' in names:
                raise ValueError('source_row is a reserved field')
            values = []
            for i, row in rows:
                vals = [row[j] if j<len(row) else None for j in indices]
                if any(v is not None for v in vals):
                    values.append([i, *vals])
            result[name] = pd.DataFrame(values, columns=['source_row', *names])
    finally:
        book.close()
    return result
