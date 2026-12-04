# All test records are artificially constructed for software testing.
# No real participant data are used or included.
import numpy as np
import pandas as pd
import pytest
from numworx_parser import (clean_events, identify_episodes, extract_trajectories,
    calculate_movement_features, synchronize_trajectories, process_workbook, smooth_signal)


def fixture_frame():
    # Synthetic event coordinates may be copied to another object's state row.
    rows = [('start',None,'session',0,None,None,None,None)]
    for t, ex, ey, obj, ox, oy, contact, other, other_x, other_y in [
        (10,30,100,'Lpoint',30,100,'Finger1','Rpoint',480,200),
        (11,480,200,'Rpoint',480,200,'Finger2','Lpoint',30,100),
        (30,34,103,'Lpoint',30,103,'Finger1','Rpoint',480,200),
        (31,484,204,'Rpoint',480,204,'Finger2','Lpoint',30,103),
        (50,34,103,'Lpoint',30,103,'Finger1','Rpoint',480,204),
        (51,484,204,'Rpoint',480,204,'Finger2','Lpoint',30,103),
    ]:
        rows += [(contact,None,contact,t,ex,ey,None,None),
                 (contact,True,obj,t,ex,ey,ox,oy),
                 (contact,True,other,t+2,ex,ey,other_x,other_y)]
    rows += [('dragging',False,'Lpoint',60,None,None,None,None),
             ('dragging',False,'Rpoint',61,None,None,None,None),
             ('Finger3',None,'Finger3',90,35,110,None,None),
             ('Finger3',True,'Lpoint',90,35,110,30,110)]
    return pd.DataFrame(rows,columns=['arg','dragging','name','timestamp','evx','evy','x','y'])


def events():
    return identify_episodes(clean_events(fixture_frame()))

@pytest.mark.parametrize('mode,ids,dim',[('single_1d',['Lpoint'],1),('single_2d',['Lpoint'],2),('dual_1d',['Lpoint','Rpoint'],1),('dual_2d',['Lpoint','Rpoint'],2)])
def test_modes(mode,ids,dim):
    e,ep=events()
    tr=extract_trajectories(e,mode=mode,point_ids=ids)
    tr=calculate_movement_features(tr,mode=mode)
    assert tr.point_id.nunique()==len(ids)
    left=tr[(tr.point_id=='Lpoint') & (tr.session_id==1)]
    assert left.timestamp_ms.tolist()==[10,30,50,90]
    assert left.distance.iloc[1]==pytest.approx(3 if dim==1 else 5)
    assert left.distance.iloc[2]==0
    assert left.cumulative_drag_ms.iloc[-1]==40
    assert np.isnan(left.distance.iloc[-1])
    assert left.session_id.nunique()==1
    assert ep.end_reason.tolist().count('release')==2
    assert ep.end_reason.tolist().count('file_end_without_release')==1


def test_object_and_event_are_different():
    e,ep=events()
    obj=extract_trajectories(e,mode='dual_1d',coordinate_source='object',point_ids=['Lpoint','Rpoint'])
    evt=extract_trajectories(e,mode='dual_1d',coordinate_source='event',point_ids=['Lpoint','Rpoint'])
    assert len(obj)==13 and len(evt)==7
    assert ep.n_contacts.max()==2
    assert len(ep)==3
    assert set(obj[obj.point_id=='Rpoint'].position_x)=={480}
    assert set(evt[evt.point_id=='Rpoint'].position_x)=={480,484}


def test_synchronization_with_release():
    e,_=events(); t=extract_trajectories(e,mode='dual_1d',point_ids=['Lpoint','Rpoint'])
    p=synchronize_trajectories(t,tolerance_ms=20,point_ids=['Lpoint','Rpoint'])
    assert len(p)>0
    assert set(p.session_id)=={1}
    assert p.match_delta_ms.abs().max()<=20
    assert p.p1_timestamp_ms.max()<=50
    assert p.p2_timestamp_ms.max()<=51


def test_single_exploration_even_with_additional_markers():
    f=fixture_frame()
    extra=pd.DataFrame([{'arg':'start','name':'session','timestamp':80},
                        {'arg':'reset','name':'session','timestamp':81}])
    f=pd.concat([f.iloc[:-2],extra,f.iloc[-2:]],ignore_index=True)
    e,ep=identify_episodes(clean_events(f))
    assert e.session_id.nunique()==1
    assert e.session_start_ms.eq(0).all()
    assert e.session_elapsed_ms.iloc[-1]==90
    assert len(ep)==3


def test_no_start_keeps_absolute_time():
    e=clean_events(fixture_frame().iloc[1:])
    assert e.session_id.eq(1).all()
    assert e.session_elapsed_ms.isna().all()
    assert e.timestamp_ms.notna().all()


def test_workbook_and_excel_export(tmp_path):
    f=fixture_frame(); path=tmp_path/'synthetic.xlsx'
    with pd.ExcelWriter(path,engine='openpyxl') as w:
        f.to_excel(w,sheet_name='1.1',index=False,startrow=1,startcol=2)
        pd.DataFrame().to_excel(w,sheet_name='1.5',index=False)
    r=process_workbook(path,tmp_path/'out',mode='dual_2d',point_ids=['Lpoint','Rpoint'],synchronize=True,export_excel=True)
    assert r.quality.status.tolist()==['processed','empty_or_unrecognized_header']
    assert (tmp_path/'out'/'trajectories.xlsx').exists()
    assert len(r.synchronized['1.1'])>0
    assert r.quality.n_sessions.iloc[0]==1
    assert not r.quality.multiple_start_events.iloc[0]


def test_position_mapping_and_smoothing():
    e,_=events(); t=extract_trajectories(e,mode='dual_1d',split_by='position',x_boundary=100)
    assert set(t.point_id)=={'left_region','right_region'}
    assert smooth_signal(pd.Series([1.,2.,3.]),window=3,scale=2).iloc[-1]==1


def test_ambiguous_event_is_not_assigned():
    f=fixture_frame(); f.loc[3,'timestamp']=f.loc[2,'timestamp']
    e,_=identify_episodes(clean_events(f))
    t=extract_trajectories(e,mode='dual_1d',point_ids=['Lpoint','Rpoint'])
    assert 10 not in t.timestamp_ms.tolist()
