import importlib.util
from pathlib import Path

import unittest

SCRIPTS=Path(__file__).resolve().parents[1]/'scripts'
spec=importlib.util.spec_from_file_location('review_snapshot',SCRIPTS/'pi13_review_snapshot.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class ReviewSnapshotTests(unittest.TestCase):
    def test_constant_labels_are_not_perfect_kappa(self):
        result=module.agreement([('eligible','eligible')]*3)
        assert result['observed_agreement']==1
        assert result['chance_agreement']==1
        assert result['cohen_kappa'] is None
        assert result['kappa_status']=='UNDEFINED_CONSTANT_LABELS'


    def test_balanced_chance_agreement(self):
        result=module.agreement([('yes','yes'),('yes','no'),('no','yes'),('no','no')])
        assert result['agreements']==2 and result['cohen_kappa']==0


    def test_cannot_pair_reviews_of_different_audio_bytes(self):
        row=dict(asset_id='one',pcm_sha256='a'*64,reviewer_id='person_A',
                 review_decision='eligible',purity_judgement='isolated',
                 main_event_audible='yes',speech_present='no',alarm_present='no')
        with self.assertRaisesRegex(ValueError,'different audio identity'):
            module.validate_review([row],{'one':{'pcm_sha256':'b'*64}})


    def test_snapshot_preserves_missing_rows_and_originals(self):
        source=Path(__file__).resolve().parents[5]/'05_evidence/oe1_review_2026-11-29'
        before={p.name:module.sha256(p) for p in source.glob('*.csv')}
        report,disagreements,flagged,identity=module.summarize(source)
        assert report['coverage']==dict(selected_assets=93,reviewer_A=93,reviewer_B=62,
                                       paired=62,only_A=31,only_B=0,saved_reviews=155,
                                       partial_events_recovered=0)
        assert report['agreement_by_field']['review_decision']['cohen_kappa'] is None
        assert report['agreement_by_field']['speech_present']['disagreements']==29
        assert report['agreement_by_field']['alarm_present']['disagreements']==7
        self.assertAlmostEqual(report['agreement_by_field']['alarm_present']['cohen_kappa'],0.5651302605210421)
        assert report['audio_identity']['changed_pcm_sha256']==93
        assert report['audio_identity']['historical_canonical_sha256']=='e35b8cdd91c015e335dbb6ee6fd652476efefa277f5df164f972910fd93898da'
        assert len(identity)==93 and len(flagged)==44 and len(disagreements)==36
        assert report['final_consensus_created'] is False
        assert report['test_unsealing_authorized'] is False
        assert before=={p.name:module.sha256(p) for p in source.glob('*.csv')}
