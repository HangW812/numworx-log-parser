"""Movement metrics within observed episodes, never across release gaps."""
import numpy as np

def calculate_movement_features(trajectory, *, mode, axis='y'):
    d=trajectory.copy()
    g=d.groupby(['session_id','point_id','segment_id' if 'segment_id' in d else 'episode_id'],sort=False)
    d['episode_elapsed_ms']=d['timestamp_ms']-d.groupby(['session_id','point_id','episode_id'])['timestamp_ms'].transform('min')
    d['segment_elapsed_ms']=d['timestamp_ms']-g['timestamp_ms'].transform('min')
    d['drag_elapsed_ms']=d['timestamp_ms']-d.groupby(['session_id','point_id'])['timestamp_ms'].transform('min')
    d['dt_ms']=g['timestamp_ms'].diff()
    d['dx']=g['position_x'].diff(); d['dy']=g['position_y'].diff()
    dt=d['dt_ms'].where(d['dt_ms']>0)/1000
    d['vx']=d['dx']/dt; d['vy']=d['dy']/dt
    d['distance']=d['d'+axis].abs() if mode.endswith('1d') else np.hypot(d['dx'],d['dy'])
    d['speed']=d['distance']/dt
    # Sample-to-sample observed duration; no inference across release/segment gaps.
    d['cumulative_drag_ms']=d['dt_ms'].clip(lower=0).fillna(0).groupby([d['session_id'],d['point_id']]).cumsum()
    if mode.endswith('1d'): d['velocity']=d['d'+axis]/dt
    return d

def smooth_signal(values, *, window=3, scale=1.0):
    if not isinstance(window,int) or window<1 or scale==0: raise ValueError('invalid window or scale')
    return values.rolling(window=window).mean()/scale
