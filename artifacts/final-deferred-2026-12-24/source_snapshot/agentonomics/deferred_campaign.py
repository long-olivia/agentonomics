"""One controller, four spawn workers, fixed final stress design.

Only controller touches SQLite. Each worker owns one bounded output lease.
No new sweeps, interim inference, adaptive sample sizes or seed replacement.
"""
import argparse
from dataclasses import asdict
from datetime import datetime,timezone
import gzip
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import sqlite3
import sys
import time
from itertools import product

from .campaign import LIMIT,RESERVE,allocated,digest,encode_summary,decode_summary,verify as verify_primary
from .secondary import verify as verify_secondary
from .pilot import memory_usage,high_water_rss,write_json
from .streaming import StorageBudget,iter_logs as old_logs
from .stress_stream import StressConfig,run,iter_logs,read_header
from .stress_analysis import aggregate,ordinary_logs

QUOTA=4*1024**2


def design():
    cells=[]
    for experiment,levels in (('organization',(None,0,1)),('pulse',(False,True))):
        for level,i,e in product(levels,('C1','C2','C3','C4','C5'),(0,.05)):
            new=(level is not None) if experiment=='organization' else bool(level)
            cells.append(dict(id=len(cells),experiment=experiment,level=level,institution=i,epsilon=e,new=new))
    return cells


def connect(output):
    db=sqlite3.connect(output/'campaign.sqlite',timeout=60)
    db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS runs(seed INTEGER,cell INTEGER,path TEXT,sha256 TEXT,metrics BLOB,seconds REAL,stored_bytes INTEGER,peak_rss INTEGER,cache TEXT,source TEXT,PRIMARY KEY(seed,cell))')
    db.execute('CREATE TABLE IF NOT EXISTS failures(time TEXT,seed INTEGER,cell INTEGER,reason TEXT)')
    db.commit();return db


def total_usage(root):return allocated(root)


def admit(used,reserved):
    if used+reserved+QUOTA+RESERVE>=LIMIT:raise RuntimeError('shared storage reserve reached')


def freeze(primary,secondary,output):
    verify_primary(primary);verify_secondary(secondary)
    output.mkdir(parents=True,exist_ok=False)
    m=dict(status='FROZEN_FINAL_PREDECLARED_STRESSES',frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        primary_path=str(primary.resolve()),secondary_path=str(secondary.resolve()),artifact_root=str(output.parent.resolve()),
        cells=design(),seeds=list(range(100)),namespace='production',organizations=20,workers=2,markets=2,
        rounds=500,H=3,discount=.95,measurement=[101,500],transient=[1,100],pulse_windows=[[101,110],[101,150]],
        pulse_convention='unannounced_after_commit100',tie_order=['none','agent','organization'],tolerance=1e-10,
        new_runs=3000,baseline_references=2000,total_keys=5000,processes=4,
        memory_ceiling_bytes=LIMIT,storage_ceiling_bytes=LIMIT,storage_includes_all_prior_artifacts=True,
        per_worker_output_lease_bytes=QUOTA,metadata_reserve_bytes=RESERVE,cache_entries=32768,
        comparisons='each K versus disabled; pulse versus no-pulse in both declared windows; all cells retained',
        primary_manifest_sha256=digest(primary/'frozen_manifest.json'),secondary_manifest_sha256=digest(secondary/'frozen_manifest.json'))
    write_json(output/'frozen_manifest.json',m)
    checksum=digest(output/'frozen_manifest.json');(output/'frozen_manifest.sha256').write_text(checksum+'\n');(output/'frozen_manifest.json').chmod(0o444)
    root=Path(__file__).resolve().parents[1]
    files=[*root.glob('agentonomics/*.py'),*root.glob('tests/*.py'),*[root/n for n in (
        'SPECIFICATION.md','ASSUMPTIONS.md','DEFERRED_EXPERIMENT_CONVENTIONS.md','pyproject.toml')]]
    hashes={str(p.relative_to(root)):digest(p) for p in files}
    for relative in hashes:
        target=output/'source_snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((root/relative).read_bytes())
    write_json(output/'execution_lock.json',dict(manifest_sha256=checksum,source_hashes=hashes,python=sys.version,
        platform=platform.platform(),pulse_authorization='user explicitly selected unannounced pulse'))
    connect(output).close()


def verify(output):
    lock=json.loads((output/'execution_lock.json').read_text());root=Path(__file__).resolve().parents[1]
    if sys.flags.optimize or sys.version!=lock['python']:raise RuntimeError('frozen runtime changed')
    if digest(output/'frozen_manifest.json')!=lock['manifest_sha256']:raise RuntimeError('manifest changed')
    for p,h in lock['source_hashes'].items():
        if digest(root/p)!=h:raise RuntimeError('source changed: '+p)
    m=json.loads((output/'frozen_manifest.json').read_text())
    if m['cells']!=design():raise RuntimeError('design mismatch')
    return m


def worker(task):
    """Pure file job: no SQLite calls, scheduling, or progress/manifest writes."""
    start=time.perf_counter();cell=task['cell'];path=Path(task['path'])
    if task.get('fixture'):
        config=StressConfig(**task['fixture'])
        result=run(config,task['seed'],path,rounds=task['rounds'],population=task['population'],
                   namespace='deferred-parallel-validation',budget=StorageBudget(limit_bytes=QUOTA))
        logs=list(iter_logs(path))
        return dict(path=str(path),sha256=digest(path),logs=logs,bytes=path.stat().st_size)
    if cell['new']:
        config=StressConfig(cell['experiment'],cell['institution'],cell['epsilon'],cell['level'] if cell['experiment']=='organization' else None)
        if not path.exists():
            partial=path.with_suffix(path.suffix+'.partial')
            if partial.exists():partial.rename(partial.with_name(partial.name+f'.interrupted-{time.time_ns()}'))
            result=run(config,task['seed'],path,budget=StorageBudget(limit_bytes=task['lease_bytes']))
            cache=result['cache']
        else:cache=dict(adopted_orphan=True)
        header=read_header(path)
        if header['config']!=asdict(config) or header['seed']!=task['seed'] or header['namespace']!='production' or header['rounds']!=500 or len(header['schedules'])!=20:
            raise RuntimeError('orphan provenance does not match frozen key')
        summary=aggregate(iter_logs(path))
    else:
        if digest(path)!=task['expected_sha256']:raise RuntimeError('baseline changed')
        summary=aggregate(ordinary_logs(old_logs(path)))
        cache=dict(reused_baseline=True)
    return dict(seed=task['seed'],cell=cell['id'],path=str(path),sha256=digest(path),summary=summary,
        seconds=time.perf_counter()-start,stored_bytes=path.stat().st_size,peak_rss=high_water_rss(),cache=cache,
        source='new' if cell['new'] else 'primary')


def process_worker(connection):
    while True:
        task=connection.recv()
        if task is None:break
        try:connection.send(dict(ok=True,result=worker(task)))
        except BaseException as exc:
            import traceback
            connection.send(dict(ok=False,error=repr(exc),traceback=traceback.format_exc()))
    connection.close()


def create_workers():
    ctx=mp.get_context('spawn');slots=[]
    for _ in range(4):
        parent,child=ctx.Pipe();process=ctx.Process(target=process_worker,args=(child,));process.start();child.close()
        slots.append(dict(process=process,pipe=parent,task=None))
    return slots


def close_workers(slots):
    for slot in slots:
        p=slot['process']
        if p.is_alive() and slot['task'] is None:
            try:slot['pipe'].send(None)
            except (BrokenPipeError,EOFError):pass
        elif p.is_alive():p.terminate()
    for slot in slots:
        slot['process'].join(timeout=5)
        if slot['process'].is_alive():slot['process'].kill();slot['process'].join()
        slot['pipe'].close()


def execute(output):
    import subprocess
    m=verify(output);primary=Path(m['primary_path']);root=Path(m['artifact_root'])
    with (output/'preflight.txt').open('a') as handle:
        result=subprocess.run([sys.executable,'-m','pytest','-q'],stdout=handle,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('prelaunch validation failed')
    db=connect(output);original=sqlite3.connect(f'file:{primary}/campaign.sqlite?mode=ro',uri=True)
    original_manifest=json.loads((primary/'frozen_manifest.json').read_text())
    tasks=[]
    for seed in m['seeds']:
        directory=output/'events'/f'{seed:03d}';directory.mkdir(parents=True,exist_ok=True)
        for cell in m['cells']:
            old=db.execute('SELECT path,sha256 FROM runs WHERE seed=? AND cell=?',(seed,cell['id'])).fetchone()
            if old:
                if digest(old[0])!=old[1]:raise RuntimeError('completed evidence changed')
                continue
            task=dict(seed=seed,cell=cell,lease_bytes=QUOTA)
            if cell['new']:task['path']=str(directory/f"{cell['id']:02d}.stress.gz")
            else:
                r=.1 if cell['experiment']=='organization' else 0;z=cell['experiment']=='organization'
                index=next(i for i,c in enumerate(original_manifest['cells']) if c['institution']==cell['institution'] and c['migration']==.25
                    and c['involuntary_replacement']==r and c['voluntary_replacement_enabled']==z and c['experimentation']==cell['epsilon'])
                relative,checksum=original.execute('SELECT path,sha256 FROM runs WHERE seed=? AND cell=?',(seed,index)).fetchone()
                task.update(path=str(primary/relative),expected_sha256=checksum)
            tasks.append(task)
    original.close();slots=create_workers();cursor=0;done=5000-len(tasks);start=time.perf_counter();heartbeat=0
    peak_rss=peak_footprint=0;new_seconds=0;new_finished=0
    print(f'Frozen final stresses: {len(tasks)} keys remaining, four workers; 3000 new runs total. No interim inference.',flush=True)
    try:
        while cursor<len(tasks) or any(s['task'] for s in slots):
            own=memory_usage(os.getpid());rss,foot=own
            for s in slots:
                if not s['process'].is_alive():raise RuntimeError('worker process died')
                a,b=memory_usage(s['process'].pid);rss+=a;foot+=b
            from multiprocessing import resource_tracker
            tracker_pid=resource_tracker._resource_tracker._pid
            if tracker_pid:
                a,b=memory_usage(tracker_pid);rss+=a;foot+=b
            peak_rss=max(peak_rss,rss);peak_footprint=max(peak_footprint,foot)
            if max(rss,foot)>LIMIT-64*1024**2:raise RuntimeError('aggregate memory reserve reached')
            for slot in slots:
                if slot['task'] and slot['pipe'].poll():
                    message=slot['pipe'].recv();task=slot['task'];slot['task']=None
                    if not message['ok']:
                        db.execute('INSERT INTO failures VALUES(?,?,?,?)',(datetime.now(timezone.utc).isoformat(),task['seed'],task['cell']['id'],message['traceback']));db.commit()
                        raise RuntimeError(message['error'])
                    r=message['result']
                    if digest(r['path'])!=r['sha256']:raise RuntimeError('worker output changed before commit')
                    if r['summary']['audit']['count']!=10000:raise RuntimeError('incomplete audit')
                    db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?)',(r['seed'],r['cell'],r['path'],r['sha256'],encode_summary(r['summary']),
                        r['seconds'],r['stored_bytes'],r['peak_rss'],json.dumps(r['cache']),r['source']));db.commit();done+=1
                    if r['source']=='new':new_seconds+=r['seconds'];new_finished+=1
                if slot['task'] is None and cursor<len(tasks):
                    # Disjoint leases plus a shared controller reserve prevent
                    # concurrent writers each claiming the same remaining bytes.
                    used=total_usage(root)
                    reserved=sum(QUOTA for s in slots if s['task'])
                    admit(used,reserved)
                    task=tasks[cursor];cursor+=1;slot['task']=task;slot['pipe'].send(task)
            if time.perf_counter()-heartbeat>=30:
                used=total_usage(root)
                if used+RESERVE>=LIMIT:raise RuntimeError('shared storage ceiling approached')
                counts=dict(db.execute('SELECT source,COUNT(*) FROM runs GROUP BY source'))
                elapsed=time.perf_counter()-start
                remaining=3000-counts.get('new',0)
                # Observed controller wall throughput includes baseline audits,
                # disk accounting, database commits and process contention.
                completed_invocation=done-(5000-len(tasks))
                eta=elapsed/completed_invocation*(5000-done) if completed_invocation else None
                progress=dict(status='running',completed=done,total=5000,new_complete=counts.get('new',0),new_total=3000,
                    baseline_complete=counts.get('primary',0),elapsed_seconds=elapsed,estimated_remaining_seconds=eta,
                    peak_aggregate_rss=peak_rss,peak_aggregate_footprint=peak_footprint,allocated_all_artifacts=used,
                    active_workers=sum(bool(s['task']) for s in slots),interim_inference=False)
                write_json(output/'progress.json',progress)
                with (output/'progress.jsonl').open('a') as journal:journal.write(json.dumps(progress,sort_keys=True)+'\n')
                print(json.dumps(progress,sort_keys=True),flush=True);heartbeat=time.perf_counter()
            time.sleep(.05)
        assert done==5000
        write_json(output/'progress.json',dict(status='all_final_stress_runs_complete',completed=5000,new_complete=3000,baseline_complete=2000,
            elapsed_seconds=time.perf_counter()-start,peak_aggregate_rss=peak_rss,peak_aggregate_footprint=peak_footprint,
            allocated_all_artifacts=total_usage(root)))
    except BaseException as exc:
        write_json(output/'interruption.json',dict(reason=repr(exc),completed=done,resume=f'python3 -m agentonomics.deferred_campaign --run {output}',
                                                  registered_design_unchanged=True))
        raise
    finally:
        close_workers(slots);db.execute('PRAGMA wal_checkpoint(TRUNCATE)');db.close()
    from .deferred_report import report
    report(output)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',type=Path);parser.add_argument('--secondary',type=Path)
    parser.add_argument('--output',type=Path);parser.add_argument('--run',type=Path);parser.add_argument('--report',type=Path);args=parser.parse_args()
    if args.freeze:freeze(args.freeze.resolve(),args.secondary.resolve(),args.output.resolve())
    elif args.run:execute(args.run.resolve())
    elif args.report:
        from .deferred_report import report
        report(args.report.resolve())
    else:parser.error('specify --freeze, --run or --report')
