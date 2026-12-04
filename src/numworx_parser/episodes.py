"""Conservative object-based episode segmentation in original log order."""
import pandas as pd

def identify_episodes(events):
    """Label active object records. A release or session boundary closes a run.

    Contact labels can alternate on object records; this alone does not
    end an object episode. Missing
    end events are never synthesized. Summary duration uses observed samples.
    """
    df = events.copy()
    labels = [None]*len(df)
    active = {}
    summary = []
    counter = 0
    session_prev = None
    def close(key, reason):
        ep = active.pop(key)
        ep['end_reason'] = reason
        contacts = ep.pop('_contacts')
        ep['n_contacts'] = len(contacts)
        ep['contact_ids'] = '|'.join(sorted(contacts))
        ep['duration_ms'] = ep['last_ms'] - ep['first_ms']
        summary.append(ep)
    for i, row in enumerate(df[['session_id','object_id','contact_id','drag_state','timestamp_ms']].itertuples(index=False,name=None)):
        session, obj, contact, drag, t = row
        if session != session_prev:
            for k in list(active): close(k,'session_boundary_without_release')
            session_prev = session
        if pd.isna(obj) or pd.isna(drag): continue
        key = str(obj)
        if not bool(drag):
            if key in active: close(key,'release')
            continue
        if pd.isna(t): continue
        contact = None if pd.isna(contact) else str(contact)
        if key not in active:
            counter+=1
            active[key] = dict(session_id=session, object_id=key, contact_id=contact, _contacts=set(), episode_id=counter, first_ms=t,last_ms=t,n_records=0)
        ep=active[key]
        if contact is not None: ep['_contacts'].add(contact)
        ep['first_ms']=min(ep['first_ms'],t); ep['last_ms']=max(ep['last_ms'],t); ep['n_records']+=1
        labels[i]=ep['episode_id']
    for k in list(active): close(k,'file_end_without_release')
    df['episode_id']=pd.array(labels,dtype='Int64')
    return df, pd.DataFrame(summary,columns=['session_id','object_id','contact_id','episode_id','first_ms','last_ms','n_records','end_reason','duration_ms','n_contacts','contact_ids'])
