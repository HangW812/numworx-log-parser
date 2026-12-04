"""Standardize known fields while preserving source order and coordinates."""
import numpy as np
import pandas as pd

COORDINATES = {'event': ('evx','evy'), 'object': ('x','y'), 'world': ('wx','wy')}

def clean_events(frame, *, timestamp_unit='ms'):
    """Treat each worksheet as one exploration, anchored at its first start event."""
    if timestamp_unit not in ('ms','s'):
        raise ValueError('timestamp_unit must be ms or s')
    df = frame.copy().reset_index(drop=True)
    if 'source_row' not in df:
        df['source_row'] = np.arange(1,len(df)+1)
    for c in ('arg','name'):
        df[c] = df[c].astype('string').str.strip().replace({'null':pd.NA,'':pd.NA})
    df['drag_state'] = df['dragging'].astype('string').str.strip().str.lower().map({'true':True,'false':False,'1':True,'0':False}).astype('boolean')
    for c in ('timestamp','evx','evy','x','y','wx','wy'):
        if c in df:
            df[c] = pd.to_numeric(df[c],errors='coerce').replace([np.inf,-np.inf],np.nan)
    df['timestamp_ms'] = df['timestamp'] * (1000 if timestamp_unit=='s' else 1)
    # One exploration per worksheet. Additional start/reset events are retained,
    # but do not split the trajectory or re-anchor the time axis.
    starts = df.loc[df['arg'].str.lower().eq('start').fillna(False), 'timestamp_ms']
    df['session_id'] = 1
    df['session_start_ms'] = starts.iloc[0] if len(starts) else np.nan
    df['session_elapsed_ms'] = df['timestamp_ms'] - df['session_start_ms']
    df['contact_id'] = df['arg'].where(df['arg'].str.match(r'^finger',case=False,na=False))
    df['object_id'] = df['name'].where(~df['name'].str.match(r'^finger',case=False,na=False))
    return df
