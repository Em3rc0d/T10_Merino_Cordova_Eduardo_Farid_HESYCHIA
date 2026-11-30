import csv
import importlib.util
from pathlib import Path
import wave

import unittest
import tempfile

path=Path(__file__).resolve().parents[1]/'scripts/pi13_review_workbench_fast.py'
spec=importlib.util.spec_from_file_location('fast_review',path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def payload(wb,value='yes',event_id='answer-0001'):
    return dict(manifest_sha256=wb.manifest_sha256,events=[dict(event_id=event_id,asset_id='sample',field='main_event_audible',value=value)])


class FastReviewDraftTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        tmp_path=Path(self.directory.name)
        audio=tmp_path/'audio';audio.mkdir()
        path=audio/'sample.wav'
        with wave.open(str(path),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b'\0'*160)
        manifest=tmp_path/'manifest.csv'
        with manifest.open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=['asset_id','pcm_sha256','acoustic_class','split'])
            writer.writeheader();writer.writerow(dict(asset_id='sample',pcm_sha256=module.digest(path),acoustic_class='rain',split='train'))
        self.workbench=module.Workbench(manifest,audio,tmp_path/'reviews','person_A')


    def test_partial_persists_without_completing_or_inventing_fields(self):
        wb=self.workbench;wb.save_drafts(payload(wb))
        assert wb.drafts=={'sample':{'main_event_audible':'yes'}}
        assert wb.reviews=={} and not wb.output.exists()
        restored=module.Workbench(wb.manifest,wb.audio_root,wb.output.parent,'person_A')
        assert restored.drafts==wb.drafts and restored.reviews=={}
        other=module.Workbench(wb.manifest,wb.audio_root,wb.output.parent,'person_B')
        assert other.drafts=={}


    def test_retry_is_idempotent_but_cannot_change_existing_event(self):
        wb=self.workbench
        wb.save_drafts(payload(wb));before=wb.draft_output.read_bytes()
        wb.save_drafts(payload(wb));assert wb.draft_output.read_bytes()==before
        with self.assertRaises(ValueError):wb.save_drafts(payload(wb,value='no'))
        assert wb.draft_output.read_bytes()==before


    def test_invalid_batch_does_not_write_any_event(self):
        wb=self.workbench;data=payload(wb)
        data['events'].append(dict(event_id='answer-0002',asset_id='sample',field='review_decision',value='eligible'))
        with self.assertRaises(ValueError):wb.save_drafts(data)
        assert wb.drafts=={} and not wb.draft_output.exists()
