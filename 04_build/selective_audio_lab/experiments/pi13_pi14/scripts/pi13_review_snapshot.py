#!/usr/bin/env python3
"""Describe a closed, incomplete A/B audit without manufacturing consensus.

The original review CSVs are read-only. Outputs distinguish source-recording
identity, missing B rows, constant-label kappa, and annotation inconsistencies.
No output from this script authorizes a confirmatory test.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path

QUESTIONS = ('main_event_audible', 'purity_judgement', 'speech_present', 'alarm_present')
FIELDS = ('review_decision', 'purity_judgement', 'main_event_audible', 'speech_present', 'alarm_present')
ALARM_CLASSES = {'clock_alarm', 'siren'}


def read_rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(rows):
    text=''.join(f"{row['asset_id']}|{row['pcm_sha256'].lower()}\n" for row in sorted(rows,key=lambda r:r['asset_id']))
    return hashlib.sha256(text.encode()).hexdigest()


def unique_index(rows):
    result={}
    for row in rows:
        aid=row.get('asset_id','')
        if not aid or aid in result:
            raise ValueError('Missing or duplicate asset_id')
        result[aid]=row
    return result


def agreement(pairs):
    if not pairs:
        return dict(n=0,agreements=0,disagreements=0,observed_agreement=None,
                    chance_agreement=None,cohen_kappa=None,kappa_status='NO_PAIRED_ROWS')
    n=len(pairs);a=Counter(x for x,_ in pairs);b=Counter(y for _,y in pairs)
    matches=sum(x==y for x,y in pairs)
    p0=matches/n;pe=sum(a[label]/n*b[label]/n for label in a.keys()|b.keys())
    defined=not math.isclose(pe,1.0,rel_tol=0,abs_tol=1e-12)
    return dict(n=n,agreements=matches,disagreements=n-matches,
                observed_agreement=p0,chance_agreement=pe,
                cohen_kappa=(p0-pe)/(1-pe) if defined else None,
                kappa_status='ESTIMABLE' if defined else 'UNDEFINED_CONSTANT_LABELS',
                counts_A=dict(a),counts_B=dict(b))


def flags(row,acoustic_class):
    found=[]
    if row['main_event_audible']=='yes':
        if acoustic_class=='speech' and row['speech_present']=='no':
            found.append('expected_speech_audible_but_voice_marked_no')
        if acoustic_class in ALARM_CLASSES and row['alarm_present']=='no':
            found.append('expected_alarm_audible_but_alarm_marked_no')
    if row['purity_judgement']=='isolated':
        if acoustic_class!='speech' and row['speech_present']=='yes':
            found.append('isolated_with_secondary_voice_reported')
        if acoustic_class not in ALARM_CLASSES and row['alarm_present']=='yes':
            found.append('isolated_with_secondary_alarm_reported')
    return found


def validate_review(rows,manifest):
    by=unique_index(rows)
    reviewers={r.get('reviewer_id','') for r in rows}
    if len(reviewers)!=1 or not next(iter(reviewers)):
        raise ValueError('Each file must contain one named reviewer')
    for aid,row in by.items():
        if aid not in manifest or row['pcm_sha256'].lower()!=manifest[aid]['pcm_sha256'].lower():
            raise ValueError('Review refers to a different audio identity: '+aid)
        if row['review_decision'] not in {'eligible','restricted','reject'}:
            raise ValueError('Invalid decision')
        if row['purity_judgement'] not in {'isolated','minor_contamination','mixed','undetermined'}:
            raise ValueError('Invalid purity')
        if any(row[name] not in {'yes','no','unsure'} for name in ('main_event_audible','speech_present','alarm_present')):
            raise ValueError('Missing or invalid answer')
    return by,next(iter(reviewers))


def annotation_nonisolated(rows):
    n=len(rows)
    k=sum(row['purity_judgement']!='isolated' or row['review_decision']!='eligible' for row in rows)
    if not n:return {'n':0,'non_isolated':None,'proportion':None,'nominal_wilson_ci95':None}
    z=1.959963984540054;p=k/n;den=1+z*z/n
    center=(p+z*z/(2*n))/den;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return dict(n=n,non_isolated=k,proportion=p,
                nominal_wilson_ci95=[max(0,center-half),min(1,center+half)])


def summarize(source_dir):
    source_dir=Path(source_dir)
    paths={key:source_dir/name for key,name in {
        'A':'reviewer_A.csv','B':'reviewer_B.csv',
        'review_audio_manifest':'audit_93_review_manifest.csv',
        'historical_manifest':'historical_audit_93.csv',
    }.items()}
    manifest_rows=read_rows(paths['review_audio_manifest']);manifest=unique_index(manifest_rows)
    history_rows=read_rows(paths['historical_manifest']);history=unique_index(history_rows)
    if set(manifest)!=set(history):raise ValueError('Historical and review selections contain different IDs')
    if any(manifest[aid]['origin']!=history[aid]['origin'] for aid in manifest):
        raise ValueError('Source origins changed')
    A,ra=validate_review(read_rows(paths['A']),manifest)
    B,rb=validate_review(read_rows(paths['B']),manifest)
    if ra==rb:raise ValueError('Two distinct reviewer IDs are required')
    shared=sorted(A.keys()&B.keys());only_a=sorted(A.keys()-B.keys());only_b=sorted(B.keys()-A.keys())
    mismatches=[]
    for aid in shared:
        for field in FIELDS:
            if A[aid][field]!=B[aid][field]:
                mismatches.append(dict(asset_id=aid,acoustic_class=manifest[aid]['acoustic_class'],
                                       field=field,answer_A=A[aid][field],answer_B=B[aid][field]))
    flagged=[]
    for name,records in [('A',A),('B',B)]:
        for aid,row in sorted(records.items()):
            for reason in flags(row,manifest[aid]['acoustic_class']):
                flagged.append(dict(reviewer=name,asset_id=aid,
                                    acoustic_class=manifest[aid]['acoustic_class'],flag=reason))
    identity=[dict(asset_id=aid,acoustic_class=manifest[aid]['acoustic_class'],origin=manifest[aid]['origin'],
                   historical_pcm_sha256=history[aid]['pcm_sha256'],review_audio_sha256=manifest[aid]['pcm_sha256'],
                   byte_identical=str(history[aid]['pcm_sha256'].lower()==manifest[aid]['pcm_sha256'].lower()).lower())
              for aid in sorted(manifest)]
    result={
        'schema':'hesychia.closed-review-snapshot.v1',
        'collection_status':'CLOSED_BY_RESEARCHER_WITH_NO_FURTHER_LISTENERS',
        'coverage':dict(selected_assets=len(manifest),reviewer_A=len(A),reviewer_B=len(B),
                        paired=len(shared),only_A=len(only_a),only_B=len(only_b),
                        saved_reviews=len(A)+len(B),partial_events_recovered=0),
        'reviewer_ids':[ra,rb],
        'input_sha256':{key:sha256(path) for key,path in paths.items()},
        'audio_identity':dict(historical_canonical_sha256=canonical(history_rows),
                              reviewed_source_canonical_sha256=canonical(manifest_rows),
                              same_asset_ids=True,same_origin_urls=True,
                              changed_pcm_sha256=sum(row['byte_identical']=='false' for row in identity),
                              interpretation='Source-recording audit; not byte-exact verification of the historical processed PCM.'),
        'agreement_by_field':{field:agreement([(A[aid][field],B[aid][field]) for aid in shared]) for field in FIELDS},
        'annotation_nonisolated':dict(A=annotation_nonisolated(list(A.values())),B=annotation_nonisolated(list(B.values())),
            definition='purity_judgement != isolated OR review_decision != eligible',
            interpretation='Describes supplied answers only; not adjudicated contamination or an adjusted stratified/cluster estimate.'),
        'consistency':dict(flag_events=len(flagged),flagged_reviews=len({(r['reviewer'],r['asset_id']) for r in flagged}),
                         flagged_assets=len({r['asset_id'] for r in flagged}),
                         paired_assets_with_any_disagreement=len({r['asset_id'] for r in mismatches}),
                         human_adjudication_performed=False),
        'coverage_by_class':{cls:dict(selected=sum(r['acoustic_class']==cls for r in manifest.values()),
            A=sum(manifest[aid]['acoustic_class']==cls for aid in A),
            B=sum(manifest[aid]['acoustic_class']==cls for aid in B),
            paired=sum(manifest[aid]['acoustic_class']==cls for aid in shared))
            for cls in sorted({r['acoustic_class'] for r in manifest.values()})},
        'missing_from_B':only_a,'missing_from_A':only_b,
        'protocol_deviations':['93/62 instead of the planned 93/93 paired reviews',
            'Decision, purity and main-event labels are constant in the paired subset; kappa is undefined.',
            'Review audio uses official source recordings/native-rate lossless speech decoding; all historical processed-PCM hashes differ.'],
        'independent_reviewers_verified_by_software':False,
        'final_consensus_created':False,'test_unsealing_authorized':False,
        'limitations':['B coverage is incomplete and cannot be assumed missing at random.',
            'Observed decision agreement does not establish acoustic purity or agreement in other questions.',
            'Flags are automated consistency observations, not replacement human answers.',
            'The original two-reviewer/93-pair numeric gate is not satisfied; no numeric kappa has been invented.'],
    }
    return result,mismatches,flagged,identity


def write_csv(path,rows,columns):
    with path.open('w',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=columns);writer.writeheader();writer.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir',type=Path,required=True)
    parser.add_argument('--out-dir',type=Path,required=True)
    args=parser.parse_args()
    result,disagreements,flagged,identity=summarize(args.source_dir)
    args.out_dir.mkdir(parents=True,exist_ok=True)
    (args.out_dir/'audit_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    k=result['agreement_by_field']['review_decision']
    kappa=dict(schema='hesychia.pi13-kappa.v1',pairs=k['n'],reviewer_column_order=result['reviewer_ids'],
               observed_agreement=k['observed_agreement'],chance_agreement=k['chance_agreement'],
               cohen_kappa=k['cohen_kappa'],warning='Undefined: constant paired decisions; coverage is 62, not 93.',
               independent_reviews_verified_by_software=False)
    (args.out_dir/'kappa_shared62.json').write_text(json.dumps(kappa,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    write_csv(args.out_dir/'field_disagreements.csv',disagreements,['asset_id','acoustic_class','field','answer_A','answer_B'])
    write_csv(args.out_dir/'annotation_flags.csv',flagged,['reviewer','asset_id','acoustic_class','flag'])
    write_csv(args.out_dir/'review_audio_identity.csv',identity,['asset_id','acoustic_class','origin','historical_pcm_sha256','review_audio_sha256','byte_identical'])
    print(json.dumps(dict(coverage=result['coverage'],consistency=result['consistency'],test_unsealing_authorized=False),ensure_ascii=False))


if __name__=='__main__':main()
