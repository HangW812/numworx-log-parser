"""Select points and coordinate sources; do not infer anatomical hand identity."""
import numpy as np
import pandas as pd
from .preprocessing import COORDINATES

MODES = {'single_1d':(1,1),'single_2d':(1,2),'dual_1d':(2,1),'dual_2d':(2,2)}

def extract_trajectories(events, *, mode, axis='y', coordinate_source='event', split_by='object', point_ids=None, x_boundary=None, event_policy='verified', deduplicate='none', canvas_height=None):
    """Return long-format active-drag records. Event verification requires a
    matching direct Finger row (name=arg, timestamp and event XY equal).
    It reduces cross-object event-coordinate contamination; it is a heuristic.
    """
    if mode not in MODES: raise ValueError(f'unknown mode: {mode}')
    n,dim=MODES[mode]
    if axis not in ('x','y') or coordinate_source not in COORDINATES: raise ValueError('invalid axis or coordinate_source')
    if split_by not in ('object','contact','position'): raise ValueError('invalid split_by')
    if event_policy not in ('verified','logged'): raise ValueError('invalid event_policy')
    if deduplicate not in ('none','exact','xy','x'): raise ValueError('invalid deduplicate')
    cx,cy=COORDINATES[coordinate_source]
    if split_by=='position' and 'evx' not in events: raise ValueError('position splitting needs evx')
    if not {cx,cy}.issubset(events.columns): raise ValueError(f'missing coordinate fields: {cx}, {cy}')
    d=events.loc[events['drag_state'].fillna(False) & events['episode_id'].notna()].copy()
    n_active=len(d)
    if coordinate_source=='event' and event_policy=='verified':
        keys=['session_id','contact_id','timestamp_ms','evx','evy']
        direct=events.loc[events['contact_id'].notna() & events['name'].eq(events['contact_id']).fillna(False),keys].dropna().drop_duplicates()
        d=d.merge(direct.assign(_verified=True),how='inner',on=keys,sort=False).drop(columns='_verified')
        # A direct event assigned to multiple objects is ambiguous; retain raw
        # rows in events, but do not assign it to either point automatically.
        ambiguous=d.groupby(keys,dropna=False)['object_id'].transform('nunique')>1
        d=d.loc[~ambiguous].copy()
    n_verified=len(d)
    if split_by=='position':
        if n!=2 or x_boundary is None or not np.isfinite(x_boundary): raise ValueError('position splitting needs dual mode and finite x_boundary')
        # Position refers to event X, irrespective of selected analysis coordinates.
        d['point_id']=pd.Series(pd.NA,index=d.index,dtype='string')
        d.loc[d['evx']<x_boundary,'point_id']='left_region'
        d.loc[d['evx']>x_boundary,'point_id']='right_region'
        wanted=['left_region','right_region']
    else:
        field='object_id' if split_by=='object' else 'contact_id'
        d['point_id']=d[field].astype('string')
        if point_ids is None:
            found=sorted(d['point_id'].dropna().unique())
            if len(found)>n: raise ValueError(f'expected at most {n} points; specify point_ids (found {len(found)})')
            wanted=found
        elif isinstance(point_ids,dict):
            # Map potentially changing contact IDs to user-validated point labels.
            d['point_id']=d['point_id'].map(point_ids).astype('string')
            wanted=list(dict.fromkeys(point_ids.values()))
        else:
            wanted=list(point_ids)
        if len(set(wanted))!=len(wanted) or len(wanted)>n: raise ValueError('point_ids must identify at most the configured number of distinct points')
    d=d.loc[d['point_id'].isin(wanted)].copy()
    d['raw_x']=d[cx]; d['raw_y']=d[cy]
    d['position_x']=d['raw_x'];d['position_y']=d['raw_y']
    if canvas_height is not None:
        if not np.isfinite(canvas_height) or canvas_height<=0: raise ValueError('canvas_height must be positive')
        d['position_y']=canvas_height-d['raw_y']
    needed=['position_'+axis] if dim==1 else ['position_x','position_y']
    d=d.dropna(subset=['timestamp_ms',*needed]).sort_values(['session_id','point_id','timestamp_ms','source_row'],kind='stable')
    # Never join movement across an object episode, even when point labels match.
    group=['session_id','point_id','episode_id']
    if deduplicate=='exact':
        d=d.drop_duplicates(subset=group+['timestamp_ms','raw_x','raw_y','contact_id'])
    elif deduplicate in ('xy','x'):
        g=d.groupby(group,sort=False)
        prev=g[['raw_x','raw_y']].shift()
        same=d['raw_x'].eq(prev['raw_x'])
        if deduplicate=='xy': same &= d['raw_y'].eq(prev['raw_y'])
        d=d.loc[~same].copy()
    d['position']=d['position_'+axis] if dim==1 else np.nan
    d=d.reset_index(drop=True)
    # Event streams must not bridge a contact change, even if mapped to the same point.
    # Object streams follow the object episode rather than alternating finger labels.
    if coordinate_source=='event':
        g=d.groupby(['session_id','point_id'],sort=False)
        same_episode=d['episode_id'].eq(g['episode_id'].shift()).fillna(False)
        contact=d['contact_id'].fillna('<unknown>')
        prev_contact=contact.groupby([d['session_id'],d['point_id']],sort=False).shift()
        new_segment=~(same_episode & contact.eq(prev_contact).fillna(False))
    else:
        new_segment=~d['episode_id'].eq(d.groupby(['session_id','point_id'],sort=False)['episode_id'].shift()).fillna(False)
    d['segment_id']=new_segment.astype(int).cumsum()
    d.attrs.update(active_records=n_active,eligible_records=n_verified,points_expected=list(wanted),mode=mode,axis=axis,coordinate_source=coordinate_source,event_policy=event_policy)
    return d
