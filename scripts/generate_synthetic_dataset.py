"""Generate clearly labelled synthetic LDDoS traces for pipeline development.

This is not an ns-3 simulator and must not be used as experimental evidence.
The generator preserves the canonical CSV schema and writes provenance files.
"""
from __future__ import annotations

import argparse, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd

FEATURES = ["timestamp_ns","monotonic_ns","sample_elapsed_s","run_id","scenario_class",
"condition_id","sample_index","segment_id","attack_treatment_active","attack_burst_active",
"attack_burst_observed","attack_overlap_fraction","cwnd_bytes","rtt_ms","rttvar_ms",
"retransmits_delta","acked_bytes_delta","throughput_mbps","attack_requested_pps",
"attack_achieved_pps","attack_period_s","attack_duty_cycle","active_attackers","traffic_pattern",
"attack_phase_s","pre_attack_baseline_s","tcp_rto_us","tcp_bytes_in_flight",
"tcp_congestion_state","queue_packets","queue_drops_delta","queue_tcp_drops_delta",
"queue_udp_drops_delta","queue_other_drops_delta","device_queue_packets","device_tcp_drops_delta",
"device_udp_drops_delta","device_other_drops_delta","tcp_loss_state_entries_delta",
"udp_sent_packets_delta","udp_sent_bytes_delta","udp_received_packets_delta",
"udp_received_bytes_delta","analysis_label","data_source","throughput_source","tcp_variant","seed"]

def cells():
    # 66 + 36 + 64 = 166 cells, matching the frozen V6 stage totals.
    out=[]
    for stage,n,rtos,ratios in [(1,66,[.5],[.25,.5,.75,1,1.25,1.5,2]),
                                (2,36,[.5],[.5,1,1.5]),
                                (3,64,[.2,1.0],[.25,.5,.75,1,1.25,1.5,2])]:
        for i in range(n):
            tcp = "TcpNewReno" if i%2==0 else "TcpCubic"
            rto = rtos[i%len(rtos)]; rho = [1.0,1.25,1.5][i%3]
            ratio = ratios[i%len(ratios)]; period = rto*ratio
            pattern = "periodic" if stage != 1 or i%5 else "constant"
            if stage==1 and i%11==0: pattern="aperiodic"
            mean = 22.4e6 if stage!=2 else [4e6,8e6,16e6][i%3]
            peak = rho*100e6; duty=min(.95,mean/peak); burst=period*duty
            out.append(dict(stage=stage,cell_index=i,tcp=tcp,min_rto=rto,rho=rho,
                            ratio=ratio,period=period,mean=mean,peak=peak,duty=duty,
                            burst=burst,pattern=pattern))
    return out

def make_run(cell, rep, rows, root_seed):
    seed=root_seed + cell['stage']*100000 + cell['cell_index']*100 + rep
    rng=np.random.default_rng(seed); dt=.05; t=np.arange(rows)*dt
    onset=20.0 + rng.uniform(0,10); phase=rng.uniform(0,cell['period'])
    active=t>=onset; rel=np.maximum(t-onset,0)
    if cell['pattern']=='constant': burst=active; overlap=burst.astype(float)
    elif cell['pattern']=='aperiodic':
        starts=[]; x=onset+rng.uniform(0,cell['period'])
        while x < t[-1]+dt:
            starts.append(x); x += rng.uniform(.5*cell['period'],1.5*cell['period'])
        burst=np.zeros(rows,dtype=bool); overlap=np.zeros(rows)
        for s in starts:
            e=s+cell['burst']; m=(t>=s)&(t<e); burst|=m; overlap[m]=1.0
    else:
        phase_rel=np.mod(rel-phase,cell['period']); burst=active&(phase_rel<cell['burst']); overlap=burst.astype(float)
    intensity=burst.astype(float)*cell['rho'] + (active & ~burst)*0.08*cell['rho']
    base=93.0 + rng.normal(0,0.5,rows)
    loss=32*intensity + 8*np.maximum(0,cell['rho']-1.0) + rng.normal(0,0.8,rows)
    recovery=np.exp(-np.maximum(rel-cell['burst'],0)/8.0)
    thr=np.clip(base-loss*recovery,0.05,98.0)
    ack=np.rint(thr*1e6*dt/8).astype(np.int64); thr=ack*8/(dt*1e6)
    queue=np.clip(np.rint(40+260*intensity+rng.normal(0,5,rows)),0,300).astype(int)
    loss_entries=(burst & (cell['rho']>1.1)).astype(int)
    run=f"syn-s{cell['stage']}-c{cell['cell_index']:03d}-r{rep:02d}"
    unix=(1_700_000_000_000_000_000 + (np.arange(rows)*dt*1e9)).astype(np.int64)
    df=pd.DataFrame({
      'timestamp_ns':unix,'monotonic_ns':(np.arange(rows)*dt*1e9).astype(np.int64),'sample_elapsed_s':dt,
      'run_id':run,'scenario_class':('benign' if cell['pattern']=='constant' and not active.any() else cell['pattern']),
      'condition_id':f"syn-s{cell['stage']}-c{cell['cell_index']:03d}",'sample_index':np.arange(rows),'segment_id':0,
      'attack_treatment_active':active.astype(int),'attack_burst_active':burst.astype(int),'attack_burst_observed':burst.astype(int),
      'attack_overlap_fraction':overlap,'cwnd_bytes':np.clip(thr/100*1_000_000,1,1_000_000).astype(int),
      'rtt_ms':20+queue*.08+rng.normal(0,.15,rows),'rttvar_ms':.5+queue*.01,'retransmits_delta':loss_entries,
      'acked_bytes_delta':ack,'throughput_mbps':thr,'attack_requested_pps':cell['peak']/8/1400*2 if active.any() else 0,
      'attack_achieved_pps':cell['peak']/8/1400*2 if active.any() else 0,'attack_period_s':cell['period'],
      'attack_duty_cycle':cell['duty'],'active_attackers':2 if active.any() else 0,'traffic_pattern':cell['pattern'],
      'attack_phase_s':phase,'pre_attack_baseline_s':20.0,'tcp_rto_us':cell['min_rto']*1e6,
      'tcp_bytes_in_flight':np.clip(queue*1448,0,4194304),'tcp_congestion_state':(queue>250).astype(int),
      'queue_packets':queue,'queue_drops_delta':np.maximum(0,queue-295),'queue_tcp_drops_delta':np.maximum(0,queue-295),
      'queue_udp_drops_delta':0,'queue_other_drops_delta':0,'device_queue_packets':queue,
      'device_tcp_drops_delta':0,'device_udp_drops_delta':0,'device_other_drops_delta':0,
      'tcp_loss_state_entries_delta':loss_entries,'udp_sent_packets_delta':np.where(burst,np.rint(cell['peak']/8/1400*dt).astype(int),0),
      'udp_sent_bytes_delta':np.where(burst,np.rint(cell['peak']/8*dt).astype(int),0),'udp_received_packets_delta':0,
      'udp_received_bytes_delta':0,'analysis_label':('periodic_attack' if cell['pattern']=='periodic' else cell['pattern']),
      'data_source':'synthetic','throughput_source':'synthetic_generator','tcp_variant':cell['tcp'],'seed':seed})
    return df[FEATURES], seed

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',default='data/synthetic_v6'); ap.add_argument('--rows-per-run',type=int,default=2400); ap.add_argument('--reps',type=int,default=10); ap.add_argument('--seed',type=int,default=910000); ap.add_argument('--limit-cells',type=int); ap.add_argument('--stages',default='1,2,3',help='Comma-separated stages to generate, e.g. 2,3'); args=ap.parse_args()
    root=Path(args.output); root.mkdir(parents=True,exist_ok=True); manifest={'kind':'synthetic_pipeline_only','warning':'NOT experimental evidence','rows_per_run':args.rows_per_run,'reps':args.reps,'runs':[]}
    selected={int(x.strip()) for x in args.stages.split(',') if x.strip()}
    cells0=[c for c in cells() if c['stage'] in selected]
    if args.limit_cells: cells0=cells0[:args.limit_cells]
    for c in cells0:
        for rep in range(1,args.reps+1):
            df,seed=make_run(c,rep,args.rows_per_run,args.seed); path=root/(f"{df.run_id.iloc[0]}.csv"); df.to_csv(path,index=False)
            manifest['runs'].append({'run_id':df.run_id.iloc[0],'stage':c['stage'],'cell_index':c['cell_index'],'seed':seed,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    (root/'SYNTHETIC_PROVENANCE.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(f"Generated {len(manifest['runs'])} synthetic runs, {len(manifest['runs'])*args.rows_per_run} rows at {root}")
if __name__=='__main__': main()
