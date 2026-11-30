"""Development-only checks: metrics, tampering, scene parity and blocking."""
import sys
from pathlib import Path
import numpy as np
import pytest
import torch

SCRIPTS=Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import system_eval_campaign as c
from src.m4_scientific.inference import predict_wave

def test_metric_identity_and_fixed_gain():
    rng=np.random.default_rng(41)
    t=np.arange(c.N)/c.SR
    voice=(.05*np.sin(2*np.pi*170*t)+.01*rng.normal(size=c.N)).astype('float32')
    noise=(.05*np.sin(2*np.pi*900*t)).astype('float32')
    mix=voice+noise
    spec=c.spectrum(torch.from_numpy(mix))[0]
    for factor,expected in [(1.,0.),(.5,6.020599913)]:
        gain=torch.full_like(spec.real,factor)
        m=c.metrics(mix,noise,voice,gain)
        assert m['a_target_db']==pytest.approx(expected,abs=1e-4)
        assert m['a_protected_db']==pytest.approx(expected,abs=1e-4)
        wave=c.synthesize((spec*gain)[None],len(mix)).cpu().numpy()[0]
        assert wave.shape==mix.shape
        assert np.max(np.abs(wave-mix*factor))<1e-6

def test_frozen_input_tampering_rejected(tmp_path):
    p=tmp_path/'data';p.write_bytes(b'original')
    frozen={'files':[{'path':str(p),'sha256':c.digest(p)}]}
    c.validate_files(frozen)
    p.write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed/missing'): c.validate_files(frozen)

def test_scene_plan_is_balanced_and_blind():
    ts=[{'candidate_id':f't{i}','target_class':'chainsaw','source_group':f'g{i}'} for i in range(3)]
    ss=[{'candidate_id':f's{i}','source_group':f'speaker{i}'} for i in range(4)]
    scenes=c.generate_scenes(ts,ss)
    assert len(scenes)==24
    assert len({r['scene_id'] for r in scenes})==24
    assert all(sum(x['source_group']==t['source_group'] for x in scenes)==8 for t in ts)
    assert all(sum(x['speaker_group']==s['source_group'] for x in scenes)==6 for s in ss)

def test_crossed_resampling_keeps_constant_effect():
    rows=[]
    for i in range(3):
        for j in range(4):
            for level in (-3.,3.):
                for method,at,ap in [('CNN',2.,.2),('DSP',1.,.1),('ORACLE',8.,.5)]:
                    rows.append({'source_group':str(i),'speaker_group':str(j),'target_relative_db':level,
                                 'method':method,'a_target_db':at,'a_protected_db':ap})
    result=c.crossed_bootstrap(rows,n_boot=100)
    assert result['target']['ci95']==pytest.approx([1,1])
    assert result['protected']['ci95']==pytest.approx([.1,.1])
    assert result['joint_criterion_met']

def test_protected_bypass_does_not_load_checkpoint(tmp_path):
    audio=np.random.default_rng(19).normal(0,.01,c.N).astype('float32')
    output,meta=predict_wave(audio,tmp_path/'missing.pt','chainsaw',block_protected=True)
    assert np.array_equal(audio,output)
    assert meta['model_called'] is False

def test_opened_campaign_refuses_second_inference(tmp_path):
    freeze=tmp_path/'freeze.json';c.write_json(freeze,{'status':'FROZEN_NOT_OPENED'})
    c.write_json(freeze.with_suffix('.OPENED.json'),{'status':'OPENED_DO_NOT_TUNE'})
    with pytest.raises(ValueError,match='already opened'): c.run(freeze,tmp_path/'out')

def test_full_development_campaign_with_synthetic_data(tmp_path):
    from src.dsp_class_template import fit_class_templates, save_templates
    rng=np.random.default_rng(20261130)
    t=np.arange(c.N)/c.SR
    targets=[];speakers=[]
    clips={0:[],1:[]}
    for i in range(3):
        x=(.1*np.sin(2*np.pi*(700+i*110)*t)+.005*rng.normal(size=c.N)).astype('float32')
        p=tmp_path/f't{i}.wav';c.scipy_write(p,x)
        targets.append({'candidate_id':f't{i}','target_class':'chainsaw','source_group':f'g{i}',
                        'pcm_path':str(p),'pcm_sha256':c.digest(p)})
        clips[1].append(x)
        clips[0].append((.1*np.sin(2*np.pi*(200+i*80)*t)).astype('float32'))
        s=(.1*np.sin(2*np.pi*(130+i*30)*t)*(1+.3*np.sin(2*np.pi*4*t))+.005*rng.normal(size=c.N)).astype('float32')
        p=tmp_path/f's{i}.wav';c.scipy_write(p,s)
        speakers.append({'candidate_id':f's{i}','source_group':f'speaker{i}',
                         'pcm_path':str(p),'pcm_sha256':c.digest(p)})
    c.write_csv(tmp_path/'target_manifest.csv',targets);c.write_csv(tmp_path/'speech_manifest.csv',speakers)
    save_templates(tmp_path/'dsp_templates.npz',fit_class_templates(clips,class_ids=(0,1)),{'test_fixture':True})
    scenes=c.generate_scenes(targets,speakers)
    tm={r['candidate_id']:r for r in targets};sm={r['candidate_id']:r for r in speakers}
    for row in scenes:
        mix,_,_=c.materialize(row,tm,sm);row['expected_mix_sha256']=c.mix_sha(mix)
    ck=c.LAB/'models/m4_sci_real_candidate_v1/selected/candidate.pt'
    files=[tmp_path/'target_manifest.csv',tmp_path/'speech_manifest.csv',tmp_path/'dsp_templates.npz',ck]
    frozen={'status':'FROZEN_NOT_OPENED','data_root':str(tmp_path),'checkpoint':str(ck),
            'scenes':scenes,'files':[{'path':str(p),'sha256':c.digest(p)} for p in files],
            'scope':'SYNTHETIC DEVELOPMENT FIXTURE ONLY','environment':{'fixture':True}}
    p=tmp_path/'freeze.json';c.write_json(p,frozen)
    c.run(p,tmp_path/'results')
    report=c.json.loads((tmp_path/'results/run_manifest.json').read_text())
    assert report['status']=='COMPLETE_DO_NOT_TUNE'
    assert report['scene_count']==18
    assert len(c.read_csv(tmp_path/'results/system_by_scene.csv'))==54
    assert c.json.loads((tmp_path/'results/cp10_report.json').read_text())['identical_mixtures']
    assert (tmp_path/'freeze.OPENED.json').exists()
