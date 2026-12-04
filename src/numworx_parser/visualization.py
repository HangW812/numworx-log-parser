"""Plot trajectories without joining separate drag episodes."""
import matplotlib.pyplot as plt

def plot_trajectory(trajectory, path, *, mode, axis='y'):
    fig,ax=plt.subplots(figsize=(7,5))
    seen=set()
    for (session,point,episode),g in trajectory.groupby(['session_id','point_id','segment_id' if 'segment_id' in trajectory else 'episode_id'],sort=False):
        label=str(point) if point not in seen else '_nolegend_';seen.add(point)
        if mode.endswith('1d'):
            # Source timestamp relative to first sample of session if start missing.
            t0=trajectory.loc[trajectory.session_id==session,'timestamp_ms'].min()
            t=g.session_elapsed_ms.where(g.session_elapsed_ms.notna(),g.timestamp_ms-t0)/1000
            ax.plot(t,g['position_'+axis],label=label)
        else:
            ax.plot(g.position_x,g.position_y,label=label)
            ax.set_aspect('equal',adjustable='datalim')
    ax.set_xlabel('Elapsed time (s)' if mode.endswith('1d') else 'X (coordinate units)')
    ax.set_ylabel((axis.upper() if mode.endswith('1d') else 'Y')+' (coordinate units)')
    if seen: ax.legend()
    fig.tight_layout();fig.savefig(path,dpi=160);plt.close(fig)
