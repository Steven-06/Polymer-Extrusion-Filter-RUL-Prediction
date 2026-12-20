import pandas as pd


def load_run(run_id, parameters_dir, current_dir):
    """
    Load one run's parameter and high-frequency current data.

    Parameters
    ----------
    run_id : int
        Run number, e.g. 1 for Run1.
    parameters_dir : str or pathlib.Path
        Folder containing Run*_extruder.csv files.
    current_dir : str or pathlib.Path
        Folder containing Run*_current.csv files.

    Returns
    -------
    parameters : pandas.DataFrame
        Parameter measurements with parsed, chronologically sorted timestamps.
    current : pandas.DataFrame
        Current measurements with parsed, chronologically sorted timestamps.
    """
    parameter_path = parameters_dir / f"Run{run_id}_extruder.csv"
    current_path = current_dir / f"Run{run_id}_current.csv"

    parameters = pd.read_csv(parameter_path)
    current = pd.read_csv(current_path)

    parameters["Timestamp"] = pd.to_datetime(parameters["Timestamp"])
    current["Timestamp"] = pd.to_datetime(current["Timestamp"])

    parameters = (
        parameters
        .sort_values("Timestamp", kind="stable")
        .reset_index(drop=True)
    )

    current = (
        current
        .sort_values("Timestamp", kind="stable")
        .reset_index(drop=True)
    )

    return parameters, current
