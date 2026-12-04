"""Nearest matching within observed overlapping episodes, without extrapolation."""
import pandas as pd
import numpy as np

def synchronize_trajectories(trajectory, *, tolerance_ms=20, point_ids=None):
    if tolerance_ms<0 or not np.isfinite(tolerance_ms): raise ValueError('invalid tolerance')
    points=list(point_ids) if point_ids is not None else sorted(trajectory['point_id'].unique())
    if len(points)!=2: raise ValueError('synchronization requires two point labels')
    cols=['timestamp_ms','position_x','position_y','position','episode_id','source_row']
    group_col='segment_id' if 'segment_id' in trajectory else 'episode_id'
    if group_col=='segment_id': cols.append('segment_id')
    out=[]
    for session, block in trajectory.groupby('session_id',sort=False):
        left=block.loc[block.point_id==points[0]]; right=block.loc[block.point_id==points[1]]
        for _, l in left.groupby(group_col,sort=False):
            for _, r in right.groupby(group_col,sort=False):
                lo=max(l.timestamp_ms.min(),r.timestamp_ms.min()); hi=min(l.timestamp_ms.max(),r.timestamp_ms.max())
                if lo>hi: continue
                a=l.loc[l.timestamp_ms.between(lo,hi),cols].add_prefix('p1_').sort_values('p1_timestamp_ms')
                b=r.loc[r.timestamp_ms.between(lo,hi),cols].add_prefix('p2_').sort_values('p2_timestamp_ms')
                if a.empty or b.empty: continue
                paired=pd.merge_asof(a,b,left_on='p1_timestamp_ms',right_on='p2_timestamp_ms',direction='nearest',tolerance=tolerance_ms)
                paired=paired.dropna(subset=['p2_timestamp_ms']).copy()
                paired['match_delta_ms']=paired.p2_timestamp_ms-paired.p1_timestamp_ms
                paired['session_id']=session;paired['point_1']=points[0];paired['point_2']=points[1]
                paired['delta_x']=paired.p2_position_x-paired.p1_position_x
                paired['delta_y']=paired.p2_position_y-paired.p1_position_y
                paired['delta_position']=paired.p2_position-paired.p1_position
                paired['distance_2d']=np.hypot(paired.delta_x,paired.delta_y)
                paired['angle_rad']=np.arctan2(paired.delta_y,paired.delta_x)
                out.append(paired)
    names=[f'p{i}_{c}' for i in (1,2) for c in cols]+['match_delta_ms','session_id','point_1','point_2','delta_x','delta_y','delta_position','distance_2d','angle_rad']
    return pd.concat(out,ignore_index=True) if out else pd.DataFrame(columns=names)

def legacy_wide(trajectory, *, point_ids):
    """Independent streams side by side, NOT synchronized. For legacy inputs."""
    if len(point_ids)!=2 or trajectory.session_id.nunique()>1: raise ValueError('legacy export needs two points and at most one session')
    result=[]
    for p,prefix in zip(point_ids,['l','r']):
        d=trajectory.loc[trajectory.point_id==p,['position_x','position_y','timestamp_ms']].sort_values('timestamp_ms').reset_index(drop=True)
        d.columns=[prefix+'x',prefix+'y',prefix+'time'];result.append(d)
    return pd.concat(result,axis=1)
