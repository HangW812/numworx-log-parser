"""Workbook and directory processing, with explicit per-sheet diagnostics."""
from pathlib import Path
import json
from dataclasses import dataclass
import pandas as pd
from .io import read_workbook
from .preprocessing import clean_events
from .episodes import identify_episodes
from .trajectories import extract_trajectories, MODES
from .features import calculate_movement_features
from .synchronization import synchronize_trajectories,legacy_wide

@dataclass
class Result:
    events: dict
    trajectories: dict
    episodes: dict
    synchronized: dict
    quality: pd.DataFrame


def process_workbook(input_path, output_dir=None, *, mode, axis='y', coordinate_source='event', split_by='object', point_ids=None, x_boundary=None, event_policy='verified', deduplicate='none', canvas_height=None, timestamp_unit='ms', header='auto', sheets=None, synchronize=False, tolerance_ms=20, generate_plots=False, export_legacy=False, export_events=False, export_excel=False, sheet_options=None):
    """Process a workbook; optional per-sheet options override point mappings.

    No file is written unless output_dir is provided. Exports are separate per
    source sheet; filenames use indices, with source names recorded in quality.
    """
    if mode not in MODES: raise ValueError('invalid mode')
    if synchronize and MODES[mode][0]!=2: raise ValueError('synchronization is only for dual modes')
    if export_legacy and MODES[mode][0]!=2: raise ValueError('legacy export requires dual mode')
    if generate_plots and output_dir is None: raise ValueError('output_dir required for plots')
    result=Result({}, {}, {}, {}, pd.DataFrame())
    reports=[]
    dest=Path(output_dir) if output_dir is not None else None
    if dest is not None: dest.mkdir(parents=True,exist_ok=True)
    legacy={}
    for i,(name,raw) in enumerate(read_workbook(input_path,header=header,sheets=sheets).items(),1):
        report={'source_sheet':name,'file_prefix':f'sheet_{i:03d}','n_raw':len(raw)}
        reports.append(report)
        if raw.empty:
            report['status']='empty_or_unrecognized_header';continue
        options=dict(mode=mode,axis=axis,coordinate_source=coordinate_source,split_by=split_by,point_ids=point_ids,x_boundary=x_boundary,event_policy=event_policy,deduplicate=deduplicate,canvas_height=canvas_height)
        options.update((sheet_options or {}).get(name,{}))
        events,episodes=identify_episodes(clean_events(raw,timestamp_unit=timestamp_unit))
        result.events[name]=events; result.episodes[name]=episodes
        active=events.loc[events.drag_state.fillna(False)]
        report.update(n_active=len(active),n_sessions=int(events.session_id.nunique()),n_start_events=int(events.arg.str.lower().eq('start').fillna(False).sum()),multiple_start_events=bool(events.arg.str.lower().eq('start').fillna(False).sum()>1),n_finger_ids=int(active.contact_id.nunique()),contact_counts_by_session=json.dumps({str(k):int(v) for k,v in active.groupby('session_id').contact_id.nunique().items()}),n_objects=int(active.object_id.nunique()),objects=json.dumps(sorted(active.object_id.dropna().unique().tolist())),n_missing_timestamp=int(events.timestamp_ms.isna().sum()),n_timestamp_reversals=int(events.timestamp_ms.diff().lt(0).sum()),n_episodes=len(episodes),n_unclosed_episodes=int(episodes.end_reason.ne('release').sum()),n_mixed_contact_episodes=int(episodes.n_contacts.gt(1).sum()),n_repeated_object_states=int(active.duplicated([c for c in ['session_id','object_id','timestamp_ms','x','y'] if c in active]).sum()))
        try:
            tr=extract_trajectories(events,**options)
            attrs=tr.attrs.copy()
            tr=calculate_movement_features(tr,mode=options['mode'],axis=options['axis'])
            tr['source_sheet']=name
            result.trajectories[name]=tr
            expected=MODES[options['mode']][0]
            labels=attrs['points_expected']; observed=tr.point_id.nunique()
            report.update(n_eligible_event_records=attrs['eligible_records'],n_output=len(tr),n_points_observed=int(observed),points_per_session=json.dumps({str(k):int(v) for k,v in tr.groupby('session_id').point_id.nunique().items()}),status='processed' if observed==expected else 'missing_points',point_labels=json.dumps(labels))
            if synchronize and expected==2:
                pair=synchronize_trajectories(tr,tolerance_ms=tolerance_ms,point_ids=labels) if len(labels)==2 else pd.DataFrame()
                result.synchronized[name]=pair
                report['n_matched']=len(pair)
                report['n_reused_right_samples']=int(pair.duplicated(['session_id','p2_source_row']).sum()) if len(pair) else 0
            if export_legacy and expected==2:
                if len(labels)==2 and observed==2 and tr.session_id.nunique()<=1:
                    legacy[name]=legacy_wide(tr,point_ids=labels)
                else: report['legacy_status']='not_exported_missing_points_or_multiple_sessions'
        except ValueError as exc:
            report.update(status='needs_configuration',reason=str(exc))
        if dest is not None:
            prefix=report['file_prefix']
            if export_events: events.to_csv(dest/f'{prefix}_events.csv',index=False)
            episodes.to_csv(dest/f'{prefix}_episodes.csv',index=False)
            if name in result.trajectories:
                tr=result.trajectories[name];tr.to_csv(dest/f'{prefix}_trajectory.csv',index=False)
                if generate_plots and len(tr):
                    from .visualization import plot_trajectory
                    plot_trajectory(tr,dest/f'{prefix}_trajectory.png',mode=options['mode'],axis=options['axis'])
            if name in result.synchronized: result.synchronized[name].to_csv(dest/f'{prefix}_synchronized.csv',index=False)
    result.quality=pd.DataFrame(reports)
    if dest is not None:
        result.quality.to_csv(dest/'quality_report.csv',index=False)
        if export_excel and result.trajectories:
            with pd.ExcelWriter(dest/'trajectories.xlsx',engine='openpyxl') as writer:
                for name,frame in result.trajectories.items():
                    frame.to_excel(writer,sheet_name=name,index=False)
        if legacy:
            with pd.ExcelWriter(dest/'legacy_bimanual.xlsx',engine='openpyxl') as writer:
                for name,frame in legacy.items(): frame.to_excel(writer,sheet_name=name,index=False)
    return result


def process_directory(input_dir,output_dir,**kwargs):
    """Process each .xlsx file in a directory into a separate output folder."""
    return {path.name:process_workbook(path,Path(output_dir)/path.stem,**kwargs) for path in sorted(Path(input_dir).glob('*.xlsx')) if not path.name.startswith('~$')}
