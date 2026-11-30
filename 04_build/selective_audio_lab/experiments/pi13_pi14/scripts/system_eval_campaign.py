#!/usr/bin/env python3
"""Freeze/run the amended external technical evaluation; original gates stay intact."""
from __future__ import annotations
import argparse, csv, hashlib, json, platform, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from pystoi import stoi

from system_eval_prepare import REPO, LAB, SR, N, digest, read_csv, write_csv, write_json
from pi15_confirmatory_campaign import to_rms, metrics, mix_sha, load_pcm
from pi14_analysis_v2 import analyze, cluster_intervals
from src.dsp_class_template import ClassTemplateDSP
from src.m4_scientific.corpus import TARGETS
from src.m4_scientific.model import load_checkpoint, frontend_contract, spectrum, synthesize, features

EXPECTED='c0b34027fe1d4165b062f4145ca7173b3d547cedc39846e17298295e99fb1966'

def validate_files(frozen):
    for entry in frozen['files']:
        p=Path(entry['path'])
        if not p.is_file() or digest(p)!=entry['sha256']:
            raise ValueError(f'changed/missing frozen input: {p}')

def generate_scenes(targets,speeches):
    scenes=[]
    for i,t in enumerate(sorted(targets,key=lambda r:r['candidate_id'])):
        for j,s in enumerate(sorted(speeches,key=lambda r:r['candidate_id'])):
            for level in (-3.,3.):
                scenes.append({'scene_id':f'SYS_EXT_{i+1:03d}_{j+1:02d}_{"M3" if level<0 else "P3"}',
                    'target_candidate_id':t['candidate_id'],'target_class':t['target_class'],
                    'source_group':t['source_group'],'speech_candidate_id':s['candidate_id'],
                    'speaker_group':s['source_group'],'speech_rms_dbfs':-28.,'target_relative_db':level})
    return scenes

def materialize(scene,tmap,smap):
    t=tmap[scene['target_candidate_id']];s=smap[scene['speech_candidate_id']]
    tx,rate=sf.read(t['pcm_path'],dtype='float32');sx,rate2=sf.read(s['pcm_path'],dtype='float32')
    if rate!=SR or rate2!=SR or tx.shape!=(N,) or sx.shape!=(N,): raise ValueError('frozen PCM format')
    speech=to_rms(sx,scene['speech_rms_dbfs'])
    target=to_rms(tx,scene['speech_rms_dbfs']+scene['target_relative_db'])
    mix=(speech+target).astype(np.float32)
    if not np.isfinite(mix).all() or np.max(np.abs(mix))>.98: raise ValueError('mixture peak/nonfinite preflight')
    return mix,target,speech

def freeze(data,out):
    if out.exists() or out.with_suffix('.OPENED.json').exists(): raise ValueError('freeze exists')
    prep=json.loads((data/'PREPARATION_COMPLETE.json').read_text())
    if prep['status']!='PREPARED_NOT_OPENED': raise ValueError('data preparation not ready')
    targets=read_csv(data/'target_manifest.csv');speech=read_csv(data/'speech_manifest.csv')
    if len({r['source_group'] for r in targets})!=len(targets) or len(targets)<20: raise ValueError('target groups')
    if len({r['source_group'] for r in speech})!=len(speech) or len(speech)<4: raise ValueError('speaker groups')
    if {r['target_class'] for r in targets}!=set(TARGETS): raise ValueError('target class coverage')
    fp=[r['normalized_pcm_hash'] for r in targets+speech]
    if len(fp)!=len(set(fp)): raise ValueError('new-cohort exact normalized duplicate')
    checkpoint=LAB/'models/m4_sci_real_candidate_v1/selected/candidate.pt'
    if digest(checkpoint)!=EXPECTED: raise ValueError('checkpoint mismatch')
    _,obj=load_checkpoint(checkpoint)
    dsp=ClassTemplateDSP.from_npz(data/'dsp_templates.npz')
    if obj['frontend']!=frontend_contract() or dsp.metadata['frontend']!=frontend_contract(): raise ValueError('frontend parity')
    tmap={r['candidate_id']:r for r in targets};smap={r['candidate_id']:r for r in speech}
    scenes=generate_scenes(targets,speech)
    # Waveform preflight is not model inference. Detect clipping before test opening.
    for s in scenes:
        mix,_,_=materialize(s,tmap,smap);s['expected_mix_sha256']=mix_sha(mix)
    paths=[data/'target_manifest.csv',data/'speech_manifest.csv',data/'target_candidate_disposition.csv',
        data/'PREPARATION_COMPLETE.json',data/'dsp_templates.npz',data/'dsp_build_report.json',
        data/'speech_archive_identity.json',data/'PREFLIGHT_ATTEMPT_01.json',checkpoint,
        REPO/'docs/SYSTEM_EVALUATION_AMENDMENT_2026-11-30.md',
        REPO/'05_evidence/oe1_review_2026-11-29/audit_summary.json',
        REPO/'05_evidence/m4_sci_real_2026-10-27/registry.json',
        REPO/'05_evidence/m4_sci_real_2026-10-27/v2/registry.json']
    paths+=[Path(r['pcm_path']) for r in targets+speech]
    paths+=list((LAB/'src/m4_scientific').glob('*.py'))+[LAB/'src/dsp_class_template.py']
    paths+=[Path(__file__),Path(__file__).with_name('system_eval_prepare.py'),
        Path(__file__).with_name('pi15_confirmatory_campaign.py'),Path(__file__).with_name('pi14_analysis_v2.py')]
    env={'python':sys.version,'platform':platform.platform(),'torch':torch.__version__,
         'numpy':np.__version__,'soundfile':sf.__version__,'threads':4,'pesq':'not installed before freeze; omitted'}
    files=[{'path':str(p.resolve()),'sha256':digest(p)} for p in sorted(set(paths))]
    frozen={'schema':'hesychia.amended-system-evaluation.v1','status':'FROZEN_NOT_OPENED',
        'created_at_utc':datetime.now(timezone.utc).isoformat(),'data_root':str(data.resolve()),
        'checkpoint':str(checkpoint.resolve()),'checkpoint_sha256':EXPECTED,'files':files,
        'environment':env,'target_groups':len(targets),'speaker_groups':len(speech),'scenes':scenes,
        'human_validation':'original received audit unchanged; no new human reviewers',
        'scope':'External technical system evaluation with dataset-labelled pseudo-stems; not original confirmatory protocol',
        'analysis':{'bootstrap':10000,'seed':20261117,'target':'one-sided BCa95 lower>0',
                    'protected':'two-sided BCa95 upper<=1 dB','crossed_sensitivity':'source and speaker independent bootstrap'}}
    write_json(out,frozen)
    print(json.dumps({'status':frozen['status'],'scenes':len(scenes),'targets':len(targets),'speakers':len(speech)}))

def crossed_bootstrap(rows,n_boot=10000,seed=20261130):
    # All factors are fully crossed and balanced by construction.
    src=sorted({r['source_group'] for r in rows});spk=sorted({r['speaker_group'] for r in rows})
    by={}
    for r in rows: by.setdefault((r['source_group'],r['speaker_group'],float(r['target_relative_db'])),{})[r['method']]=r
    cubes=[]
    for metric in ('a_target_db','a_protected_db'):
        cube=np.array([[[float(by[(a,b,l)]['CNN'][metric])-float(by[(a,b,l)]['DSP'][metric])
                      for l in (-3.,3.)] for b in spk] for a in src])
        cubes.append(cube)
    rng=np.random.default_rng(seed);boots=np.empty((n_boot,2))
    for k in range(n_boot):
        si=rng.integers(len(src),size=len(src));pi=rng.integers(len(spk),size=len(spk))
        for m,cube in enumerate(cubes): boots[k,m]=cube[si][:,pi,:].mean()
    return {'method':'independent factor (pigeonhole) percentile bootstrap; approximate crossed sensitivity',
        'n_boot':n_boot,'seed':seed,'source_groups':len(src),'speaker_groups':len(spk),
        'target':{'mean':float(cubes[0].mean()),'ci95':np.quantile(boots[:,0],[.025,.975]).tolist(),
                  'one_sided95_lower':float(np.quantile(boots[:,0],.05))},
        'protected':{'mean':float(cubes[1].mean()),'ci95':np.quantile(boots[:,1],[.025,.975]).tolist()},
        'joint_criterion_met':bool(np.quantile(boots[:,0],.05)>0 and np.quantile(boots[:,1],.975)<=1.)}

def run(freeze_path,out):
    frozen=json.loads(freeze_path.read_text());opened=freeze_path.with_suffix('.OPENED.json')
    if frozen['status']!='FROZEN_NOT_OPENED' or opened.exists() or out.exists(): raise ValueError('already opened/output exists')
    validate_files(frozen)
    data=Path(frozen['data_root']);targets=read_csv(data/'target_manifest.csv');speech=read_csv(data/'speech_manifest.csv')
    tmap={r['candidate_id']:r for r in targets};smap={r['candidate_id']:r for r in speech}
    model,_=load_checkpoint(Path(frozen['checkpoint']));model.eval();torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    dsp=ClassTemplateDSP.from_npz(data/'dsp_templates.npz')
    # Readiness checks happen before creating the opening receipt.
    for scene in frozen['scenes']:
        mix,_,_=materialize(scene,tmap,smap)
        if mix_sha(mix)!=scene['expected_mix_sha256']: raise ValueError('preflight mixture changed')
    out.mkdir(parents=True,exist_ok=False)
    with opened.open('x') as f:
        json.dump({'status':'OPENED_DO_NOT_TUNE','opened_at_utc':datetime.now(timezone.utc).isoformat(),
            'freeze_sha256':digest(freeze_path),'output':str(out.resolve())},f,indent=2)
    rows=[];cp02=[];example_classes=set()
    # Stream rows to disk so a technical failure cannot erase completed observations.
    with (out/'system_by_scene.csv').open('x',newline='',encoding='utf-8') as csvfile:
        writer=None
        for idx,scene in enumerate(frozen['scenes']):
            mix,target,voice=materialize(scene,tmap,smap);mh=mix_sha(mix)
            spec=spectrum(torch.from_numpy(mix))[0];feat=features(spec)[None]
            cid=TARGETS.index(scene['target_class']);label=torch.tensor([cid])
            with torch.inference_mode():
                cg=model.gain(model(feat,label)[0]);wg=model.gain(model(feat,torch.tensor([1-cid]))[0])
            dg=torch.from_numpy(dsp.gain(dsp.predict(mix,cid)))
            ts=spectrum(torch.from_numpy(target))[0];vs=spectrum(torch.from_numpy(voice))[0]
            og=(1-ts.abs()/(ts.abs()+vs.abs()+1e-8)).clamp_min(10**(-12/20))
            correct=None
            example=scene['target_class'] not in example_classes
            if example:
                e=out/'examples'/scene['scene_id'];e.mkdir(parents=True)
                scipy_write(e/'input.wav',mix);scipy_write(e/'speech_reference.wav',voice)
            for method,gain in (('CNN',cg),('DSP',dg),('ORACLE',og)):
                result=metrics(mix,target,voice,gain)
                output=synthesize((spec*gain)[None],len(mix)).cpu().numpy()[0]
                result['stoi_output_full']=float(stoi(voice,output,SR,extended=False))
                result['stoi_input_full']=float(stoi(voice,mix,SR,extended=False))
                result['stoi_delta_full']=result['stoi_output_full']-result['stoi_input_full']
                row={**{k:v for k,v in scene.items() if k!='expected_mix_sha256'},
                     'method':method,'mix_sha256':mix_sha(mix),'expected_mix_sha256':mh,**result}
                if not np.isfinite([row['a_target_db'],row['a_protected_db']]).all(): raise ValueError('nonfinite primary metric')
                if writer is None: writer=csv.DictWriter(csvfile,fieldnames=list(row),lineterminator='\n');writer.writeheader()
                writer.writerow(row);csvfile.flush();rows.append(row)
                if method=='CNN': correct=result['a_target_db']
                if example: scipy_write(e/f'{method}.wav',output)
            wrong=metrics(mix,target,voice,wg)
            cp02.append({'scene_id':scene['scene_id'],'source_group':scene['source_group'],
                'speaker_group':scene['speaker_group'],'correct_target_db':correct,
                'permuted_target_db':wrong['a_target_db'],'delta_db':correct-wrong['a_target_db']})
            example_classes.add(scene['target_class'])
            if idx%20==0: print(f'completed {idx+1}/{len(frozen["scenes"])} scenes',flush=True)
    write_csv(out/'cp02_by_scene.csv',cp02)
    analysis=analyze(out/'system_by_scene.csv',n_boot=10000,seed=20261117)
    # Old helper vocabulary is preserved under an explicit historical-helper field.
    analysis['scope']=frozen['scope'];analysis['schema']='hesychia.amended-system-analysis.v1'
    analysis['original_helper_decision_unilateral_voice']=analysis.pop('joint_decision')
    target=analysis['estimands']['cnn_minus_dsp_target_db'];protected=analysis['estimands']['cnn_minus_dsp_protected_loss_db']
    analysis['primary_decision']={'target_superiority':target['bca_one_sided95']['lower']>0,
        'voice_noninferiority':protected['bca_ci95'][1]<=1.,'voice_margin_db':1.,
        'rule':'target lower one-sided BCa95>0 AND protected upper two-sided BCa95<=1'}
    analysis['primary_decision']['joint_met']=bool(analysis['primary_decision']['target_superiority'] and analysis['primary_decision']['voice_noninferiority'])
    analysis['crossed_sensitivity']=crossed_bootstrap(rows)
    analysis['robust_joint_met']=bool(analysis['primary_decision']['joint_met'] and analysis['crossed_sensitivity']['joint_criterion_met'])
    for method in ('CNN','DSP','ORACLE'):
        rr=[r for r in rows if r['method']==method]
        for k in ('a_target_db','a_protected_db','si_sdri_protected_db','stoi_output_full','stoi_input_full','stoi_delta_full'):
            vals=[r[k] for r in rr if r[k] is not None]
            analysis['method_means'][method][k+'_median']=float(np.median(vals))
            analysis['method_means'][method][k+'_mean']=float(np.mean(vals))
    analysis['notes']=[n.replace('pre-specified decision uses one-sided 95% BCa bounds','historical helper uses one-sided 95% BCa bounds; amended primary voice criterion uses two-sided upper bound') for n in analysis['notes']]
    cstats=cluster_intervals([r['delta_db'] for r in cp02],[r['source_group'] for r in cp02],seed=20261119,n_boot=10000)
    write_json(out/'analysis.json',analysis)
    write_json(out/'cp02_report.json',{'status':'EXECUTED','correct_minus_permuted_db':cstats,
        'criterion_met':cstats['bca_one_sided95']['lower']>0,'scope':frozen['scope']})
    write_json(out/'cp10_report.json',{'status':'EXECUTED','scene_count':len(frozen['scenes']),
        'identical_mixtures':all(r['mix_sha256']==r['expected_mix_sha256'] for r in rows),
        'unique_mixtures':len({r['mix_sha256'] for r in rows})})
    validate_files(frozen)
    write_json(out/'run_manifest.json',{'status':'COMPLETE_DO_NOT_TUNE','scope':frozen['scope'],
        'completed_at_utc':datetime.now(timezone.utc).isoformat(),'freeze_sha256':digest(freeze_path),
        'checkpoint_sha256':digest(Path(frozen['checkpoint'])),'scene_count':len(frozen['scenes']),
        'outputs':{str(p.relative_to(out)):digest(p) for p in out.rglob('*') if p.is_file()},
        'environment':frozen['environment'],'primary_decision':analysis['primary_decision'],
        'cp02_criterion_met':cstats['bca_one_sided95']['lower']>0})
    print(json.dumps({'status':'COMPLETE','scenes':len(frozen['scenes']),'primary_decision':analysis['primary_decision']},indent=2),flush=True)

def scipy_write(p,x):
    from scipy.io.wavfile import write
    write(p,SR,np.asarray(x,dtype=np.float32))

def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest='command',required=True)
    f=sp.add_parser('freeze');f.add_argument('--data',type=Path,required=True);f.add_argument('--out',type=Path,required=True)
    r=sp.add_parser('run');r.add_argument('--freeze',type=Path,required=True);r.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.command=='freeze': freeze(a.data,a.out)
    else: run(a.freeze,a.out)

if __name__=='__main__': main()
