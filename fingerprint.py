import numpy as np

SAMPLE_RATE = 8000
N_FFT = 1024
HOP_LENGTH = 512
FAN_VALUE = 3
PEAK_THRESHOLD = 99.5
MAX_PEAKS = 500
MAX_DURATION = 30


def _resample(y, orig_sr, target_sr):
    if orig_sr == target_sr:
        return y
    target_len = int(len(y) * target_sr / orig_sr)
    x_old = np.linspace(0, 1, len(y))
    x_new = np.linspace(0, 1, target_len)
    return np.interp(x_new, x_old, y).astype(np.float32)


def load_audio(file_path, sr=SAMPLE_RATE):
    err = None
    if _on_android() or str(file_path).startswith('content://'):
        try:
            from android_storage import read_audio
            return read_audio(str(file_path), sr)
        except ImportError:
            pass
        except Exception:
            pass
    try:
        return _load_wav(file_path, sr)
    except Exception as e:
        err = e
    try:
        return _load_audioread(file_path, sr)
    except Exception:
        if _on_android():
            raise RuntimeError("Cannot load audio")
        raise RuntimeError(f"Cannot load audio: {err}")


def _on_android():
    try:
        import android
        return True
    except ImportError:
        return False


def _load_wav(file_path, sr):
    import wave
    with wave.open(file_path, 'rb') as wf:
        nchannels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    dtype = {1: np.uint8, 2: np.int16, 3: np.int32, 4: np.int32}[sampwidth]
    y = np.frombuffer(raw, dtype=dtype).astype(np.float64)

    if nchannels > 1:
        y = y.reshape(-1, nchannels).mean(axis=1)

    if sampwidth == 1:
        y = (y - 128) / 128.0
    else:
        y /= 2 ** (8 * sampwidth - 1)

    if framerate != sr:
        y = _resample(y, framerate, sr)
    return y.astype(np.float32), sr


def _load_audioread(file_path, sr):
    import audioread
    with audioread.audio_open(file_path) as f:
        raw = b''.join(buf for buf in f)
        y = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
        if f.channels > 1:
            y = y.reshape(-1, f.channels).mean(axis=1)
        if f.samplerate != sr:
            y = _resample(y, f.samplerate, sr)
    return y.astype(np.float32), sr


def _stft(y, n_fft, hop_length):
    pad = n_fft // 2
    y = np.pad(y, (pad, pad), mode='reflect')
    n_frames = 1 + (len(y) - n_fft) // hop_length
    window = np.hanning(n_fft).astype(np.float64)

    frames = np.zeros((n_frames, n_fft), dtype=np.float64)
    for i in range(n_frames):
        start = i * hop_length
        frames[i] = y[start:start + n_fft] * window

    spectrum = np.fft.rfft(frames, n=n_fft)
    return np.abs(spectrum).T.astype(np.float32)


def _max_filter(arr, size):
    pad = size // 2
    padded = np.pad(arr, pad, mode='reflect')
    from numpy.lib.stride_tricks import sliding_window_view
    windows = sliding_window_view(padded, (size, size))
    return windows.max(axis=(-2, -1))


def compute_fingerprint(y, sr=SAMPLE_RATE, max_duration_sec=MAX_DURATION, max_peaks=MAX_PEAKS):
    if max_duration_sec and len(y) > sr * max_duration_sec:
        y = y[:int(sr * max_duration_sec)]
    magnitude = _stft(y, N_FFT, HOP_LENGTH)
    del y

    local_max = magnitude == _max_filter(magnitude, 3)

    amp = magnitude[magnitude > 0]
    threshold = np.percentile(amp, PEAK_THRESHOLD) if len(amp) else 0.0
    del amp

    peak_mask = local_max & (magnitude > threshold)
    del local_max

    rows, cols = np.where(peak_mask)
    del peak_mask

    if len(rows) > max_peaks:
        vals = magnitude[rows, cols]
        top = np.argpartition(vals, -max_peaks)[-max_peaks:]
        rows, cols = rows[top], cols[top]

    del magnitude
    return set(zip(rows.astype(np.int32), cols.astype(np.int32)))


def generate_hashes(peaks, fan_value=FAN_VALUE):
    peaks = sorted(peaks, key=lambda x: (int(x[1]), int(x[0])))
    hashes = []
    for i in range(len(peaks)):
        f1, t1 = int(peaks[i][0]), int(peaks[i][1])
        for j in range(1, fan_value + 1):
            if i + j >= len(peaks):
                break
            f2, t2 = int(peaks[i + j][0]), int(peaks[i + j][1])
            dt = t2 - t1
            if dt <= 0:
                continue
            hashes.append(((f1 << 20) | (f2 << 10) | dt, t1))
    return hashes


def fingerprint_file(file_path, sr=SAMPLE_RATE, max_duration_sec=MAX_DURATION):
    y, sr = load_audio(file_path, sr)
    result = compute_fingerprint(y, sr, max_duration_sec)
    del y
    return result
