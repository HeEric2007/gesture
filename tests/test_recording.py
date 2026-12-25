import numpy as np

from gesture.recording import Recorder


def test_recording_keeps_times_joints_and_gaps(tmp_path):
    recorder = Recorder()
    recorder.add(1.0, np.ones((21, 3)))
    recorder.add(1.1, None)
    saved = np.load(recorder.save(tmp_path))
    assert saved["times"].tolist() == [1.0, 1.1]
    assert (saved["points"][0] == 1).all()
    assert np.isnan(saved["points"][1]).all()


def test_empty_recording_is_not_saved(tmp_path):
    assert Recorder().save(tmp_path) is None
    assert list(tmp_path.iterdir()) == []
