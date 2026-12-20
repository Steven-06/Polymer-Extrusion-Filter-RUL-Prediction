import pandas as pd


def add_elapsed_time(data, timestamp_col="Timestamp", elapsed_col="Elapsed Time (s)"):
    """
    Return a copy of a sensor DataFrame with elapsed time measured from
    that stream's first timestamp.

    Original timestamps and rows are preserved. The input is expected
    to be chronologically sorted.
    """
    result = data.copy()

    result[timestamp_col] = pd.to_datetime(result[timestamp_col])

    start_time = result[timestamp_col].iloc[0]

    result[elapsed_col] = (
        result[timestamp_col] - start_time
    ).dt.total_seconds()

    return result
