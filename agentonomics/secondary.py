"""Predeclared supported one-factor sweeps; SPEC §10/A23/P06–P09.

Original primary campaign and kernels are untouched. No outcome-adaptive
selection, organizational reset, pulse, or interim inference.
"""
import argparse
from dataclasses import asdict,replace
from datetime import datetime,timezone
import gc
from itertools import product
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import time

from .campaign import LIMIT,RESERVE,allocated,digest,decode_summary,encode_summary,verify as verify_primary
from .economics import EconomicParameters
from .pilot import high_water_rss,memory_usage,stop_child,write_json
from .planning import PlanningParameters
from .randomness import EventRandomness
from .reputation import Institution,ReputationParameters
from .runner import OrganizationSchedule,initialize_market
from .secondary_aggregation import aggregate
from .streaming import StreamingRunner,StorageBudget,iter_logs,read_header

SWEEPS={'k':[0,.1,.5],'c':[.1,.4,.8],'H':[1,3,5],'discount':[0,.8,.95],
        'prior':[[1,3],[1,1],[3,1]],'w':[0,.5,1],'A':[1,2],'e':[0,.1]}
BASE=dict(k=.1,c=.4,H=3,discount=.95,prior=[1,1],w=.5,A=2,e=0)


def canonical(config):
    config=dict(config)
    if config['institution']!='C5':config['w']=.5
    return config


def key(config):return json.dumps(canonical(config),sort_keys=True,separators=(',',':'))


def design():
    configs=[];lookup={};panels=[]
    for sweep,levels in SWEEPS.items():
        for level,institution,epsilon in product(levels,Institution,(0,.05)):
            config=dict(BASE,institution=institution.value,epsilon=epsilon)
            config[sweep]=level
            config=canonical(config);encoded=key(config)
            if encoded not in lookup:
                lookup[encoded]=len(configs)
                baseline=config==dict(BASE,institution=institution.value,epsilon=epsilon)
                configs.append(dict(id=len(configs),config=config,source='primary' if baseline else 'new'))
            panels.append(dict(sweep=sweep,level=level,institution=institution.value,epsilon=epsilon,
                               config_id=lookup[encoded],ignored_weight_override=sweep=='w' and institution.value!='C5' and level!=.5))
    return configs,panels


def parameters(config):
    return (PlanningParameters(Institution(config['institution']),True,horizon=config['H'],discount=config['discount'],
            migration=.25,involuntary_replacement=.1,experimentation=config['epsilon'],report_error=config['e']),
            EconomicParameters(delivery_cost=config['c'],voluntary_replacement_cost=config['k']),
            ReputationParameters(*config['prior'],config['w']))


def topology(workers):
    return tuple(OrganizationSchedule(f'org-{i}',f'principal-{i}',tuple(f'slot-{i}-{j}' for j in range(1,workers+1))) for i in range(1,21))


def connect(output):
    db=sqlite3.connect(output/'secondary.sqlite',timeout=60)
    db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS runs(seed INTEGER,config INTEGER,path TEXT,sha256 TEXT,metrics BLOB,draw_sha256 TEXT,seconds REAL,stored_bytes INTEGER,peak_rss INTEGER,cache TEXT,source TEXT,PRIMARY KEY(seed,config))')
    db.execute('CREATE TABLE IF NOT EXISTS failures(time TEXT,seed INTEGER,config INTEGER,reason TEXT)')
    db.commit();return db


def freeze(primary,output,mechanisms):
    original=verify_primary(primary)
    completion=json.loads((primary/'analysis/completion.json').read_text())
    if not completion['primary_complete']:raise RuntimeError('primary evidence incomplete')
    configs,panels=design()
    assert len(configs)==134 and sum(c['source']=='new' for c in configs)==124 and len(panels)==220
    output.mkdir(parents=True,exist_ok=False)
    m=dict(status='FROZEN_SUPPORTED_SECONDARY_USER_AUTHORIZED',frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        primary_path=str(primary.resolve()),primary_manifest_sha256=digest(primary/'frozen_manifest.json'),
        namespace='production',seeds=list(range(100)),organizations=20,rounds=500,transient=[1,100],measurement=[101,500],
        migration=.25,involuntary_turnover=.1,voluntary_reset_enabled=True,configs=configs,panels=panels,
        unique_runs=13400,new_runs=12400,reused_primary_runs=1000,panel_results=22000,
        supported_sweeps=SWEEPS,deferred=['organizational identity replacement','simultaneous worker replacement'],
        storage_ceiling_bytes=LIMIT,memory_ceiling_bytes=LIMIT,storage_includes_primary=True,concurrency=1,
        cache_capacity=32768,statistics='SECONDARY_ANALYSIS_CONVENTIONS.md',primary_contrasts_reestimated=False)
    write_json(output/'frozen_manifest.json',m)
    (output/'frozen_manifest.sha256').write_text(digest(output/'frozen_manifest.json')+'\n')
    (output/'frozen_manifest.json').chmod(0o444)
    root=Path(__file__).resolve().parents[1]
    files=[*root.glob('agentonomics/*.py'),*root.glob('tests/*.py'),*[root/x for x in (
        'SPECIFICATION.md','ASSUMPTIONS.md','ANALYSIS_CONVENTIONS.md','SECONDARY_ANALYSIS_CONVENTIONS.md','pyproject.toml')]]
    hashes={str(p.relative_to(root)):digest(p) for p in files}
    for relative in hashes:
        dst=output/'source_snapshot'/relative;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes((root/relative).read_bytes())
    for name in ('MECHANISMS.md','pooled_primary_evidence.json','systematic_trace_examples.json'):
        dst=output/'primary_mechanisms'/name;dst.parent.mkdir(exist_ok=True);dst.write_bytes((mechanisms/name).read_bytes())
    write_json(output/'execution_lock.json',dict(source_hashes=hashes,manifest_sha256=digest(output/'frozen_manifest.json'),
        python=sys.version,platform=platform.platform(),generator=EventRandomness.VERSION))
    connect(output).close()


def verify(output):
    lock=json.loads((output/'execution_lock.json').read_text())
    if sys.flags.optimize or sys.version!=lock['python'] or EventRandomness.VERSION!=lock['generator']:raise RuntimeError('frozen runtime changed')
    if digest(output/'frozen_manifest.json')!=lock['manifest_sha256']:raise RuntimeError('secondary manifest changed')
    root=Path(__file__).resolve().parents[1]
    for relative,expected in lock['source_hashes'].items():
        if digest(root/relative)!=expected:raise RuntimeError('frozen source changed: '+relative)
    m=json.loads((output/'frozen_manifest.json').read_text())
    primary=Path(m['primary_path'])
    if digest(primary/'frozen_manifest.json')!=m['primary_manifest_sha256']:raise RuntimeError('primary manifest changed')
    assert (m['configs'],m['panels'])==design()
    return m


def usage(output,primary):return allocated(output)+allocated(primary)


def run_seed(output,seed):
    m=verify(output);primary=Path(m['primary_path'])
    if seed not in m['seeds']:raise ValueError('unregistered seed')
    db=connect(output);original=sqlite3.connect(f'file:{primary}/campaign.sqlite?mode=ro',uri=True)
    primary_manifest=json.loads((primary/'frozen_manifest.json').read_text())
    source=EventRandomness('production',seed)
    directory=output/'events'/f'{seed:03d}';directory.mkdir(parents=True,exist_ok=True)
    for entry in m['configs']:
        index=entry['id'];config=entry['config'];started=time.perf_counter()
        old=db.execute('SELECT path,sha256 FROM runs WHERE seed=? AND config=?',(seed,index)).fetchone()
        if old:
            if not Path(old[0]).exists() or digest(old[0])!=old[1]:raise RuntimeError('completed evidence changed')
            continue
        try:
            if usage(output,primary)+RESERVE>=LIMIT:raise RuntimeError('shared storage reserve reached')
            if entry['source']=='primary':
                original_cell=next(i for i,c in enumerate(primary_manifest['cells']) if
                    c['institution']==config['institution'] and c['migration']==.25 and c['involuntary_replacement']==.1
                    and c['voluntary_replacement_enabled'] and c['experimentation']==config['epsilon'])
                row=original.execute('SELECT path,sha256,metrics,draw_sha256,stored_bytes,cache FROM runs WHERE seed=? AND cell=?',(seed,original_cell)).fetchone()
                path=primary/row[0]
                if digest(path)!=row[1]:raise RuntimeError('reused primary evidence changed')
                payload=row[2];draw_hash=row[3];stored_bytes=row[4];cache=dict(reused_original_cache=json.loads(row[5]))
            else:
                path=directory/f'{index:03d}.agn.gz'
                settings,economics,reputation=parameters(config);schedules=topology(config['A'])
                initial=initialize_market(schedules,('left','right'),source)
                if not path.exists():
                    partial=path.with_suffix(path.suffix+'.partial')
                    if partial.exists():partial.rename(partial.with_name(partial.name+f'.interrupted-{time.time_ns()}'))
                    runner=StreamingRunner(settings,schedules,source,economics,reputation,cache_capacity=32768)
                    runner.run_to_disk(initial,500,path,budget=StorageBudget(limit_bytes=LIMIT-RESERVE,used_bytes=usage(output,primary)))
                    cache=runner._planner.cache_info()._asdict();runner._planner.clear_cache();del runner;gc.collect()
                else:cache=dict(adopted_orphan=True)
                header=read_header(path)
                assert header['settings']==asdict(settings) and header['economics']==asdict(economics) and header['reputation']==asdict(reputation)
                assert header['namespace']=='production' and header['replication']==seed and header['rounds']==500
                assert header['schedules']==json.loads(json.dumps([asdict(s) for s in schedules]))
                summary=aggregate(iter_logs(path),tuple(s.organization_id for s in schedules),experimentation=config['epsilon'],economics=economics)
                assert [summary[w]['counts']['offers'] for w in ('full','transient','primary')]==[10000,2000,8000]
                payload=encode_summary(summary);draw_hash=summary['audit']['draw_sha256'];stored_bytes=path.stat().st_size
                del summary;gc.collect()
            # Compare the entire common-topology draw tape regardless of economics/actions.
            same=[e['id'] for e in m['configs'] if e['config']['A']==config['A']]
            prior=db.execute('SELECT draw_sha256 FROM runs WHERE seed=? AND config IN ('+','.join('?' for _ in same)+') LIMIT 1',(seed,*same)).fetchone()
            if prior and prior[0]!=draw_hash:raise RuntimeError('paired uniforms differ within topology')
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',(seed,index,str(path.resolve()),digest(path),payload,
                draw_hash,time.perf_counter()-started,stored_bytes,high_water_rss(),json.dumps(cache),entry['source']))
            db.commit()
            if usage(output,primary)>=LIMIT:raise RuntimeError('shared storage ceiling reached')
        except BaseException as exc:
            db.execute('INSERT INTO failures VALUES(?,?,?,?)',(datetime.now(timezone.utc).isoformat(),seed,index,repr(exc)));db.commit();raise
    original.close();db.execute('PRAGMA wal_checkpoint(TRUNCATE)');db.close()


def execute(output):
    m=verify(output);primary=Path(m['primary_path']);root=Path(__file__).resolve().parents[1]
    with (output/'preflight.txt').open('a') as handle:
        result=subprocess.run([sys.executable,'-m','pytest','-q'],cwd=root,stdout=handle,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('prelaunch tests failed')
    db=connect(output);child=None;start=time.perf_counter();reason=None;peak_rss=peak_footprint=0
    print('Preflight passed; frozen 12400 new runs plus 1000 exact primary references. No interim inference.',flush=True)
    try:
        for seed in m['seeds']:
            with (output/'workers.log').open('a') as handle:
                child=subprocess.Popen([sys.executable,'-m','agentonomics.secondary','--worker',str(output),'--seed',str(seed)],cwd=root,stdout=handle,stderr=subprocess.STDOUT)
                heartbeat=0
                while child.poll() is None:
                    try:
                        own,other=memory_usage(os.getpid()),memory_usage(child.pid)
                        peak_rss=max(peak_rss,own[0]+other[0]);peak_footprint=max(peak_footprint,own[1]+other[1])
                        if max(own[0]+other[0],own[1]+other[1])>=LIMIT:reason='memory_ceiling'
                    except ProcessLookupError:
                        if child.poll() is None:reason='memory_monitor_unavailable'
                    if time.perf_counter()-heartbeat>=30:
                        used=usage(output,primary)
                        if used>=LIMIT:reason='shared_storage_ceiling'
                        counts=dict(db.execute('SELECT source,COUNT(*) FROM runs GROUP BY source').fetchall())
                        progress=dict(status='running',unique_complete=sum(counts.values()),total_unique=13400,
                            new_complete=counts.get('new',0),new_total=12400,reused_complete=counts.get('primary',0),seed_in_progress=seed,
                            invocation_seconds=time.perf_counter()-start,allocated_including_primary=used,
                            peak_aggregate_rss=peak_rss,peak_aggregate_footprint=peak_footprint,interim_inference=False,stop_reason=reason)
                        write_json(output/'progress.json',progress);print(json.dumps(progress,sort_keys=True),flush=True);heartbeat=time.perf_counter()
                    if reason:stop_child(child);break
                    time.sleep(.1)
                code=child.wait()
                if code or reason:raise RuntimeError(reason or f'worker_failed_seed_{seed}; inspect workers.log')
        assert db.execute('SELECT COUNT(*) FROM runs').fetchone()[0]==13400
        write_json(output/'progress.json',dict(status='supported_runs_complete',unique_complete=13400,new_complete=12400,
            invocation_seconds=time.perf_counter()-start,allocated_including_primary=usage(output,primary),
            peak_aggregate_rss=peak_rss,peak_aggregate_footprint=peak_footprint,full_experiment_complete=False))
    except BaseException as exc:
        write_json(output/'interruption.json',dict(reason=repr(exc),registered_design_unchanged=True,
            completed=db.execute('SELECT COUNT(*) FROM runs').fetchone()[0],resume=f'python3 -m agentonomics.secondary --run {output}'))
        raise
    finally:
        if child:stop_child(child)
        db.close()
    from .secondary_report import report
    report(output)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',type=Path);parser.add_argument('--output',type=Path)
    parser.add_argument('--mechanisms',type=Path);parser.add_argument('--run',type=Path);parser.add_argument('--worker',type=Path)
    parser.add_argument('--seed',type=int);parser.add_argument('--report',type=Path);args=parser.parse_args()
    if args.freeze:freeze(args.freeze.resolve(),args.output.resolve(),args.mechanisms.resolve())
    elif args.worker:run_seed(args.worker,args.seed)
    elif args.run:execute(args.run.resolve())
    elif args.report:
        from .secondary_report import report
        report(args.report.resolve())
    else:parser.error('specify --freeze primary, --run, --worker, or --report')
