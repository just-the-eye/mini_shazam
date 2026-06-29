import os
import numpy as np
from fingerprint import SAMPLE_RATE

DURATION = 5


def record_audio(duration=DURATION, sr=SAMPLE_RATE):
    try:
        return _record_sounddevice(duration, sr)
    except Exception:
        pass

    try:
        return _record_android(duration, sr)
    except Exception:
        pass

    raise RuntimeError("No audio recording method available")


def _record_sounddevice(duration, sr):
    import sounddevice as sd
    rec = sd.rec(int(duration * sr), samplerate=sr, channels=1, dtype='float64')
    sd.wait()
    return rec.flatten()


def _record_android(duration, sr):
    from jnius import autoclass
    import time

    MediaRecorder = autoclass('android.media.MediaRecorder')
    AudioSource = autoclass('android.media.MediaRecorder$AudioSource')
    OutputFormat = autoclass('android.media.MediaRecorder$OutputFormat')
    AudioEncoder = autoclass('android.media.MediaRecorder$AudioEncoder')

    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    activity = PythonActivity.mActivity
    files_dir = activity.getFilesDir().getAbsolutePath()
    file_path = os.path.join(files_dir, 'recording.mp4')

    recorder = MediaRecorder()
    recorder.setAudioSource(AudioSource.MIC)
    recorder.setOutputFormat(OutputFormat.MPEG_4)
    recorder.setAudioEncoder(AudioEncoder.AAC)
    recorder.setAudioSamplingRate(sr)
    recorder.setOutputFile(file_path)

    recorder.prepare()
    recorder.start()
    time.sleep(duration)
    recorder.stop()
    recorder.release()

    from fingerprint import load_audio
    y, _ = load_audio(file_path, sr=sr)

    try:
        os.remove(file_path)
    except Exception:
        pass

    return y
