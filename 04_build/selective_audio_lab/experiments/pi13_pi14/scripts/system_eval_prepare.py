#!/usr/bin/env python3
"""Prepare new system-only data under the explicit 2026-11-30 amendment.

No model inference. Human review files and original confirmatory gates are untouched.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, math, re, sys, tarfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import scipy.io.wavfile
import scipy.signal
import soundfile as sf

REPO=Path(__file__).resolve().parents[5]
LAB=REPO/'04_build/selective_audio_lab'
sys.path.insert(0,str(LAB))
from src.dsp_class_template import fit_class_templates, save_templates
from src.m4_scientific.corpus import TARGETS

SR=16000
N=4*SR
EVIDENCE=REPO/'05_evidence'

def digest(p,kind='sha256'):
    h=hashlib.new(kind)
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def read_csv(p):
    with Path(p).open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))

def write_csv(p,rows):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(rows)

def write_json(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def download(url,p,limit=500_000_000):
    p=Path(p)
    if p.exists(): return p
    p.parent.mkdir(parents=True,exist_ok=True)
    part=p.with_suffix(p.suffix+'.part')
    req=urllib.request.Request(url,headers={'User-Agent':'HESYCHIA-system-evaluation/1'})
    with urllib.request.urlopen(req,timeout=120) as r,part.open('wb') as f:
        total=0
        while b:=r.read(1024*1024):
            total+=len(b)
            if total>limit: raise ValueError('download size exceeded')
            f.write(b)
    part.replace(p)
    return p

def mono16(p):
    x,rate=sf.read(p,dtype='float32',always_2d=True)
    x=x.mean(axis=1)
    if rate!=SR:
        g=math.gcd(rate,SR);x=scipy.signal.resample_poly(x,SR//g,rate//g).astype(np.float32)
    if not len(x) or not np.isfinite(x).all(): raise ValueError('empty/nonfinite waveform')
    return x.astype(np.float32)

def fingerprint(x):
    x=np.asarray(x,dtype=np.float32)
    z=x/max(float(np.max(np.abs(x))),1e-8)
    return hashlib.sha256(np.round(z*4096).astype('<i2').tobytes()).hexdigest()

def best_window(x):
    if len(x)<N: raise ValueError('TOO_SHORT_LT_4S')
    starts=list(range(0,len(x)-N+1,SR//2))
    if starts[-1]!=len(x)-N: starts.append(len(x)-N)
    start=max(starts,key=lambda s:(float(np.mean(x[s:s+N].astype(np.float64)**2)),-s))
    return x[start:start+N],start

def historical():
    paths=[EVIDENCE/'m4_sci_real_2026-10-27/registry.json',EVIDENCE/'m4_sci_real_2026-10-27/v2/registry.json']
    regs=[json.loads(p.read_text()) for p in paths]
    assets=[a for r in regs for a in r['assets']]
    fids={a['source_group'].split(':')[-1] for a in assets if a['source_group'].startswith('freesound:')}
    speakers={a.get('speaker_id','') for a in assets if a.get('speaker_id')}
    fps={a.get('normalized_pcm_hash') for a in assets if a.get('normalized_pcm_hash')}
    uploaders=set()
    for a in assets:
        m=re.search(r'freesound.org/people/([^/]+)/',a.get('attribution',''))
        if m: uploaders.add(m.group(1).casefold())
    return regs[0]['assets'],fids,speakers,fps,uploaders,paths

def prepare_targets(out,fids,fps,uploaders):
    source=EVIDENCE/'PI15_EXTERNAL_TARGET_RESERVE_POOL_V2_2026-11-17.csv'
    rows=read_csv(source)
    def one(row):
        r=dict(row);r['human_audit_status']='NOT_REVIEWED';r['review_basis']='DATASET_COLLECTION_LABEL_ONLY'
        labels=(r['ground_truth_labels']+','+r['collection_labels']).casefold()
        if any(x in labels for x in ('speech','human_voice','alarm','siren')):
            return {**r,'preparation_status':'EXCLUDED_DECLARED_PROTECTED_EVENT'}
        if r['freesound_id'] in fids or r['uploader'].casefold() in uploaders:
            return {**r,'preparation_status':'EXCLUDED_HISTORICAL_ID_OR_UPLOADER'}
        part='eval' if r['source_partition'].endswith('eval') else 'dev'
        url=f"https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/clips/{part}/{r['freesound_id']}.wav"
        try:
            raw=download(url,out/'targets/raw'/f"{r['freesound_id']}.wav",30_000_000)
            x=mono16(raw)
            r.update(download_url=url,raw_sha256=digest(raw),original_duration_s=len(x)/SR)
            segment,start=best_window(x)
            rms=float(np.sqrt(np.mean(segment.astype(np.float64)**2)))
            clipped=float(np.mean(np.abs(segment)>=.999))
            r.update(rms=rms,clipped_fraction=clipped)
            if rms<1e-5: raise ValueError('NEAR_SILENT')
            if clipped>.01: raise ValueError('CLIPPED_FRACTION_GT_1_PERCENT')
            fp=fingerprint(segment)
            if fp in fps or fingerprint(x) in fps: raise ValueError('HISTORICAL_NORMALIZED_PCM_DUPLICATE')
            p=out/'targets/pcm'/f"{r['candidate_id']}.wav";p.parent.mkdir(parents=True,exist_ok=True)
            scipy.io.wavfile.write(p,SR,segment)
            r.update(pcm_path=str(p.resolve()),pcm_sha256=digest(p),normalized_pcm_hash=fp,
                     segment_start_sample=start,target_class=r['target_class'].casefold(),
                     preparation_status='ELIGIBLE_TECHNICAL_ONLY',audio_acquired='YES')
        except Exception as e:
            r.update(preparation_status='EXCLUDED_OR_UNAVAILABLE',reason=f'{type(e).__name__}: {e}')
        print(r['candidate_id'],r['preparation_status'],flush=True)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool: prepared=list(pool.map(one,rows))
    write_csv(out/'target_candidate_disposition.csv',prepared)
    eligible=[r for r in prepared if r['preparation_status']=='ELIGIBLE_TECHNICAL_ONLY']
    write_csv(out/'target_manifest.csv',eligible)
    return eligible

def prepare_speech(out,speakers,fps):
    source=EVIDENCE/'PI15_EXTERNAL_SPEECH_CANDIDATES_2026-11-17.csv'
    candidates=read_csv(source)
    if any(r['speaker_id'] in speakers for r in candidates): raise ValueError('historical speaker overlap')
    archive=download('https://www.openslr.org/resources/12/test-clean.tar.gz',out/'speech/raw/test-clean.tar.gz')
    if digest(archive,'md5')!='32fa31d27d2e1cad72775fee3f4849a9': raise ValueError('OpenSLR MD5 mismatch')
    allowed={r['reader_id']:r for r in candidates};chosen={}
    pattern=re.compile(r'LibriSpeech/test-clean/(\d+)/(\d+)/(\d+-\d+-\d+\.flac)')
    with tarfile.open(archive,'r:gz') as tf:
        for member in tf:
            m=pattern.fullmatch(member.name)
            if not m or m[1] not in allowed or not member.isfile(): continue
            if member.size>30_000_000: raise ValueError('oversized FLAC')
            raw=tf.extractfile(member).read()
            x,rate=sf.read(io.BytesIO(raw),dtype='float32')
            if rate!=SR or x.ndim!=1 or len(x)<N or not np.isfinite(x).all(): continue
            key=(len(x),member.name)
            if m[1] not in chosen or key>chosen[m[1]][0]: chosen[m[1]]=(key,raw,x)
    prepared=[]
    for sid,row in sorted(allowed.items()):
        if sid not in chosen: continue
        key,raw,x=chosen[sid];segment,start=best_window(x)
        if fingerprint(segment) in fps: raise ValueError('historical speech PCM duplicate')
        p=out/'speech/pcm'/f"{row['candidate_id']}.wav";p.parent.mkdir(parents=True,exist_ok=True)
        scipy.io.wavfile.write(p,SR,segment)
        prepared.append({**row,'pcm_path':str(p.resolve()),'pcm_sha256':digest(p),
                        'source_flac':key[1],'source_flac_sha256':hashlib.sha256(raw).hexdigest(),
                        'segment_start_sample':start,'normalized_pcm_hash':fingerprint(segment),
                        'human_audit_status':'NOT_REVIEWED','review_basis':'OFFICIAL_DATASET_SPEECH',
                        'audio_acquired':'YES'})
    write_csv(out/'speech_manifest.csv',prepared)
    write_json(out/'speech_archive_identity.json',{'url':'https://www.openslr.org/resources/12/test-clean.tar.gz',
               'md5':digest(archive,'md5'),'sha256':digest(archive),'speaker_count':len(prepared)})
    return prepared

def prepare_dsp(out,assets):
    training=[a for a in assets if a['split']=='train' and a['class'] in TARGETS]
    def one(a):
        raw=download(a['origin'],out/'training/raw'/f"{a['asset_id']}.wav",3_000_000)
        if digest(raw)!=a['raw_sha256']: raise ValueError(f"training raw SHA mismatch: {a['asset_id']}")
        x=mono16(raw)
        if fingerprint(x)!=a['normalized_pcm_hash']: raise ValueError(f"training waveform mismatch: {a['asset_id']}")
        return a,x
    with ThreadPoolExecutor(max_workers=4) as pool: loaded=list(pool.map(one,training))
    clips={i:[x for a,x in loaded if a['class']==cls] for i,cls in enumerate(TARGETS)}
    templates=fit_class_templates(clips,class_ids=(0,1))
    report={'schema':'hesychia.system-eval-dsp.v1','training_counts':{cls:len(clips[i]) for i,cls in enumerate(TARGETS)},
            'training_asset_ids':[a['asset_id'] for a,x in loaded],
            'source':'historical training partition only; raw SHA and normalized waveform verified',
            'human_review':'No new approval/adjudication; same pseudo-stem limitation as fixed CNN training',
            'test_stems_used':False}
    report['template_sha256']=save_templates(out/'dsp_templates.npz',templates,report)
    write_json(out/'dsp_build_report.json',report)
    print('DSP templates ready',report['training_counts'],flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/'PREPARATION_COMPLETE.json').exists(): raise ValueError('already prepared; refusing overwrite')
    assets,fids,speakers,fps,uploaders,registry_paths=historical()
    # Acquisition is parallel; no outputs from any model influence data preparation.
    with ThreadPoolExecutor(max_workers=3) as pool:
        ft=pool.submit(prepare_targets,out,fids,fps,uploaders)
        fs=pool.submit(prepare_speech,out,speakers,fps)
        fd=pool.submit(prepare_dsp,out,assets)
        targets=ft.result();speech=fs.result();fd.result()
    report={'prepared_at_utc':datetime.now(timezone.utc).isoformat(),'target_groups':len({r['source_group'] for r in targets}),
            'target_classes':sorted({r['target_class'] for r in targets}),'speakers':len(speech),
            'registry_sha256':{str(p.relative_to(REPO)):digest(p) for p in registry_paths},
            'source_id_overlap':0,'declared_uploader_overlap':0,'speaker_id_overlap':0,
            'scope':'Exact identifiers and normalized PCM; near-duplicate independence and purity not certified',
            'model_inference_executed':False}
    passed=report['target_groups']>=20 and report['speakers']>=4 and set(report['target_classes'])==set(TARGETS)
    report['status']='PREPARED_NOT_OPENED' if passed else 'BLOCKED_INSUFFICIENT_ELIGIBLE_DATA'
    write_json(out/'PREPARATION_COMPLETE.json',report)
    print(json.dumps(report,ensure_ascii=False),flush=True)
    if not passed: raise SystemExit(2)

if __name__=='__main__': main()
