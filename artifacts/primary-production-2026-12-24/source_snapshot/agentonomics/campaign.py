"""Frozen, serial, resumable PRIMARY production campaign (SPEC §§8–9).

No secondary launcher, interim inference, sample-size adaptation or random
seed replacement. SQLite commits only after a full streaming audit. Orphan
complete streams are adopted after audit; interrupted partials are preserved.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import gc
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import time

from .aggregation import aggregate
from .economics import EconomicParameters
from .length_benchmark import primary_cells, primary_contrasts
from .pilot import high_water_rss, memory_usage, stop_child, write_json
from .planning import PlanningParameters
from .policies import Policy
from .randomness import EventRandomness
from .reputation import Institution, ReputationParameters
from .runner import OrganizationSchedule, initialize_market
from .statistics import cell_key
from .streaming import StorageBudget, StreamingRunner, iter_logs, read_header

LIMIT=2*1024**3
RESERVE=64*1024**2


def digest(path):
    h=sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda:handle.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def allocated(path):
    path=Path(path)
    return path.stat().st_blocks*512+sum(p.stat().st_blocks*512 for p in path.rglob('*'))


def validate_manifest(m):
    if sys.flags.optimize:
        raise RuntimeError('validation requires Python assertions enabled')
    assert m['namespace']=='production' and m['replication_seeds']==list(range(100))
    assert (m['organizations'],m['workers_per_organization'],m['rounds'],m['planning_horizon'])==(20,2,500,3)
    assert m['marketplaces']==['left','right']
    assert m['transient_rounds']==[1,100] and m['primary_rounds']==[101,500] and m['full_run_rounds']==[1,500]
    assert m['cells']==primary_cells() and m['primary_contrasts']==primary_contrasts()
    assert (m['price'],m['service_value'],m['delivery_cost'],m['replacement_cost'],m['discount'])==(1,2,.4,.1,.95)
    assert (m['alpha'],m['beta'],m['agent_weight'],m['report_error'])==(1,1,.5,0)
    assert m['runs']==8000 and m['opportunities']==80000000
    assert m['execution']['concurrency']==1 and m['execution']['cache_capacity']==32768
    assert m['storage']['ceiling_bytes']==LIMIT
    assert m['policy']=='optimizer'


def freeze(approved,output):
    m=json.loads(approved.read_text())
    validate_manifest(m)
    output.mkdir(parents=True,exist_ok=False)
    (output/'approved_manifest.json').write_bytes(approved.read_bytes())
    m.update(status='FROZEN_PRIMARY_USER_APPROVED',approved_manifest_sha256=digest(approved),
             frozen_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output/'frozen_manifest.json',m)
    (output/'frozen_manifest.sha256').write_text(digest(output/'frozen_manifest.json')+'\n')
    (output/'frozen_manifest.json').chmod(0o444)
    root=Path(__file__).resolve().parents[1]
    sources=[*root.glob('agentonomics/*.py'),*root.glob('tests/*.py'),
             *[root/x for x in ('SPECIFICATION.md','ASSUMPTIONS.md','ANALYSIS_CONVENTIONS.md','pyproject.toml')]]
    hashes={str(p.relative_to(root)):digest(p) for p in sources}
    for relative in hashes:
        dst=output/'source_snapshot'/relative
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes((root/relative).read_bytes())
    write_json(output/'execution_lock.json',dict(manifest_sha256=digest(output/'frozen_manifest.json'),
        source_hashes=hashes,python=sys.version,platform=platform.platform(),
        randomness_version=EventRandomness.VERSION,policy_implementation=Policy.OPTIMIZER.value,
        statistical_methods='ANALYSIS_CONVENTIONS.md; frozen before first run',
        memory_ceiling_bytes=LIMIT,storage_ceiling_bytes=LIMIT,secondary_execution=False))
    connect(output).close()


def verify(output):
    lock=json.loads((output/'execution_lock.json').read_text())
    if sys.version!=lock['python'] or EventRandomness.VERSION!=lock['randomness_version']:
        raise RuntimeError('frozen execution environment changed')
    if digest(output/'frozen_manifest.json')!=lock['manifest_sha256']:
        raise RuntimeError('frozen manifest changed')
    root=Path(__file__).resolve().parents[1]
    for relative,expected in lock['source_hashes'].items():
        if digest(root/relative)!=expected:
            raise RuntimeError('execution source changed: '+relative)
    m=json.loads((output/'frozen_manifest.json').read_text())
    validate_manifest(m)
    return m


def connect(output):
    db=sqlite3.connect(output/'campaign.sqlite',timeout=60)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS runs(seed INTEGER,cell INTEGER,path TEXT,sha256 TEXT,metrics BLOB,draw_sha256 TEXT,seconds REAL,stored_bytes INTEGER,peak_rss INTEGER,cache TEXT,PRIMARY KEY(seed,cell))')
    db.execute('CREATE TABLE IF NOT EXISTS failures(time TEXT,seed INTEGER,cell INTEGER,reason TEXT)')
    db.commit()
    return db


def encode_summary(summary):
    return gzip.compress(json.dumps(summary,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),mtime=0)


def decode_summary(payload):
    return json.loads(gzip.decompress(payload))


def run_seed(output,seed):
    m=verify(output)
    if seed not in m['replication_seeds']:
        raise ValueError('unregistered seed')
    db=connect(output)
    schedules=tuple(OrganizationSchedule(f'org-{i}',f'principal-{i}',(f'slot-{i}-1',f'slot-{i}-2')) for i in range(1,21))
    orgs=tuple(s.organization_id for s in schedules)
    source=EventRandomness(m['namespace'],seed)
    initial=initialize_market(schedules,tuple(m['marketplaces']),source)
    directory=output/'events'/f'{seed:03d}'
    directory.mkdir(parents=True,exist_ok=True)
    for index,cell in enumerate(m['cells']):
        path=directory/f'{index:02d}.agn.gz'
        old=db.execute('SELECT sha256,path FROM runs WHERE seed=? AND cell=?',(seed,index)).fetchone()
        if old:
            if old[1]!=str(path.relative_to(output)) or not path.exists() or digest(path)!=old[0]:
                raise RuntimeError('completed evidence missing or changed; no seed substitution permitted')
            continue
        started=time.perf_counter()
        try:
            used=allocated(output)
            if used+RESERVE>=LIMIT:
                raise RuntimeError('storage reserve reached; campaign incomplete')
            parameters=PlanningParameters(Institution(cell['institution']),cell['voluntary_replacement_enabled'],
                horizon=m['planning_horizon'],discount=m['discount'],migration=cell['migration'],
                involuntary_replacement=cell['involuntary_replacement'],experimentation=cell['experimentation'],report_error=m['report_error'])
            if not path.exists():
                partial=path.with_suffix(path.suffix+'.partial')
                if partial.exists():
                    # Preserve interrupted evidence; restart the same complete run.
                    partial.rename(partial.with_name(partial.name+f'.interrupted-{time.time_ns()}'))
                runner=StreamingRunner(parameters,schedules,source,
                    EconomicParameters(m['price'],m['service_value'],m['delivery_cost'],m['replacement_cost']),
                    ReputationParameters(m['alpha'],m['beta'],m['agent_weight']),cache_capacity=32768)
                runner.run_to_disk(initial,m['rounds'],path,budget=StorageBudget(limit_bytes=LIMIT-RESERVE,used_bytes=used))
                cache=runner._planner.cache_info()._asdict()
                del runner
                gc.collect()
            else:
                cache={'adopted_complete_orphan':True}
            header=read_header(path)
            assert header['namespace']==m['namespace'] and header['replication']==seed and header['rounds']==500
            assert header['settings']==asdict(parameters)
            assert header['markets']==m['marketplaces']
            assert header['schedules']==json.loads(json.dumps([asdict(s) for s in schedules]))
            assert header['economics']==asdict(EconomicParameters())
            assert header['reputation']==asdict(ReputationParameters())
            assert header['policy']==Policy.OPTIMIZER.value and header['initial']['kind']=='keyed-empty'
            summary=aggregate(iter_logs(path),orgs,experimentation=cell['experimentation'])
            assert [summary[w]['counts']['offers'] for w in ('full','transient','primary')]==[10000,2000,8000]
            draw_hash=summary['audit']['draw_sha256']
            previous=db.execute('SELECT draw_sha256 FROM runs WHERE seed=? LIMIT 1',(seed,)).fetchone()
            if previous and previous[0]!=draw_hash:
                raise RuntimeError('paired exogenous draws differ')
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?)',(seed,index,str(path.relative_to(output)),
                digest(path),encode_summary(summary),draw_hash,time.perf_counter()-started,path.stat().st_size,
                high_water_rss(),json.dumps(cache,sort_keys=True)))
            db.commit()
            if allocated(output)>=LIMIT:
                raise RuntimeError('storage ceiling reached; no further runs permitted')
            del summary
            gc.collect()
        except BaseException as exc:
            db.execute('INSERT INTO failures VALUES(?,?,?,?)',(datetime.now(timezone.utc).isoformat(),seed,index,repr(exc)))
            db.commit()
            raise
    db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    db.close()


def execute(output):
    m=verify(output)
    root=Path(__file__).resolve().parents[1]
    # Validation always precedes production or resume. It contains only fixtures.
    with (output/'preflight.txt').open('a') as handle:
        checked=subprocess.run([sys.executable,'-m','pytest','-q'],cwd=root,stdout=handle,stderr=subprocess.STDOUT)
    if checked.returncode:
        raise RuntimeError('prelaunch validation failed')
    db=connect(output)
    peak_rss=peak_footprint=0
    child=None
    started=time.perf_counter()
    reason=None
    with (output/'campaign_events.jsonl').open('a') as journal:
        journal.write(json.dumps(dict(event='invocation_started',time=datetime.now(timezone.utc).isoformat(),
            completed=db.execute('SELECT COUNT(*) FROM runs').fetchone()[0]))+'\n')
    print('Preflight passed. Executing frozen 8,000-run primary campaign; no interim inference.',flush=True)
    try:
        for seed in m['replication_seeds']:
            with (output/'workers.log').open('a') as handle:
                child=subprocess.Popen([sys.executable,'-m','agentonomics.campaign','--worker',str(output),'--seed',str(seed)],
                                       stdout=handle,stderr=subprocess.STDOUT,cwd=root)
                heartbeat=0
                while child.poll() is None:
                    try:
                        own,other=memory_usage(os.getpid()),memory_usage(child.pid)
                        peak_rss=max(peak_rss,own[0]+other[0]);peak_footprint=max(peak_footprint,own[1]+other[1])
                        if max(own[0]+other[0],own[1]+other[1])>=LIMIT:
                            reason='memory_ceiling'
                    except ProcessLookupError:
                        if child.poll() is None:
                            reason='memory_monitor_unavailable'
                    if time.perf_counter()-heartbeat>=30:
                        count=db.execute('SELECT COUNT(*) FROM runs').fetchone()[0]
                        used=allocated(output)
                        if used>=LIMIT:
                            reason='storage_ceiling'
                        progress=dict(completed=count,total=8000,seed_in_progress=seed,
                            invocation_seconds=time.perf_counter()-started,allocated_bytes=used,
                            aggregate_peak_rss_bytes=peak_rss,aggregate_peak_footprint_bytes=peak_footprint,
                            interim_inference=False,status='running',stop_reason=reason)
                        write_json(output/'progress.json',progress)
                        print(json.dumps(progress,sort_keys=True),flush=True)
                        heartbeat=time.perf_counter()
                    if reason:
                        stop_child(child)
                        break
                    time.sleep(.1)
                code=child.wait()
                if code or reason:
                    raise RuntimeError(reason or f'worker_failed_seed_{seed}; inspect workers.log')
        count=db.execute('SELECT COUNT(*) FROM runs').fetchone()[0]
        assert count==8000
        write_json(output/'progress.json',dict(completed=count,total=8000,status='primary_runs_complete',
            invocation_seconds=time.perf_counter()-started,allocated_bytes=allocated(output),
            aggregate_peak_rss_bytes=peak_rss,aggregate_peak_footprint_bytes=peak_footprint,
            interim_inference=False,secondary_complete=False))
    except BaseException as exc:
        interruption=dict(reason=repr(exc),resume_command=f'python3 -m agentonomics.campaign --run {output}',
                   registered_design_unchanged=True,completed=db.execute('SELECT COUNT(*) FROM runs').fetchone()[0])
        write_json(output/'interruption.json',interruption)
        with (output/'campaign_events.jsonl').open('a') as journal:
            journal.write(json.dumps(dict(event='interrupted',time=datetime.now(timezone.utc).isoformat(),**interruption))+'\n')
        raise
    finally:
        if child:
            stop_child(child)
        db.close()
    from .primary_report import report
    report(output)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--run',type=Path)
    parser.add_argument('--worker',type=Path)
    parser.add_argument('--seed',type=int)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    if args.freeze:
        if not args.output:
            parser.error('--freeze requires --output')
        freeze(args.freeze,args.output.resolve())
    elif args.worker:
        run_seed(args.worker,args.seed)
    elif args.run:
        execute(args.run.resolve())
    elif args.report:
        verify(args.report)
        from .primary_report import report
        report(args.report)
    else:
        parser.error('specify --freeze, --run, --worker, or --report')
