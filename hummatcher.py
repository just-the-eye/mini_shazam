import numpy as np
from fingerprint import SAMPLE_RATE, compute_fingerprint, generate_hashes, load_audio

HOP_LENGTH = 512
MIN_FREQ = 80
MAX_FREQ = 2000
FRAME_LENGTH = 2048


def _autocorrelation_pitch(frame, sr):
    frame = frame - np.mean(frame)
    corr = np.correlate(frame, frame, mode='same')
    center = len(corr) // 2
    corr = corr[center:]
    if len(corr) < 2 or np.max(corr) < 1e-6:
        return 0.0
    corr = corr / corr[0]
    min_idx = max(1, int(sr / MAX_FREQ))
    max_idx = min(len(corr), int(sr / MIN_FREQ))
    if min_idx >= max_idx:
        return 0.0
    peak_region = corr[min_idx:max_idx]
    if len(peak_region) == 0:
        return 0.0
    peak_idx = np.argmax(peak_region) + min_idx
    peak_val = corr[peak_idx]
    if peak_val < 0.2:
        return 0.0
    if peak_idx > 0:
        frac = (corr[peak_idx + 1] - corr[peak_idx - 1]) / (2 * (2 * corr[peak_idx] - corr[peak_idx - 1] - corr[peak_idx + 1]))
        peak_idx = peak_idx + frac
    return sr / peak_idx


def extract_melody(y, sr=SAMPLE_RATE):
    hop = HOP_LENGTH
    n_frames = (len(y) - FRAME_LENGTH) // hop + 1
    if n_frames < 1:
        return np.array([])
    pitches = np.zeros(n_frames)
    for i in range(n_frames):
        start = i * hop
        frame = y[start:start + FRAME_LENGTH]
        if len(frame) < FRAME_LENGTH:
            frame = np.pad(frame, (0, FRAME_LENGTH - len(frame)))
        pitches[i] = _autocorrelation_pitch(frame, sr)
    return pitches


def pitch_to_contour(pitches):
    voiced = pitches > 0
    if not np.any(voiced):
        return np.array([])
    freqs = pitches[voiced]
    semitones = 12 * np.log2(freqs / np.mean(freqs))
    return semitones - semitones[0]


def compute_melody_fingerprint(y, sr=SAMPLE_RATE):
    pitches = extract_melody(y, sr)
    return pitch_to_contour(pitches)


def melody_fingerprint_file(file_path, sr=SAMPLE_RATE):
    y, sr = load_audio(file_path, sr)
    return compute_melody_fingerprint(y, sr)


def _dtw_cost(a, b):
    na, nb = len(a), len(b)
    if na == 0 or nb == 0:
        return float('inf')
    dtw = np.full((na + 1, nb + 1), np.inf)
    dtw[0, 0] = 0
    for i in range(1, na + 1):
        for j in range(1, nb + 1):
            cost = abs(a[i - 1] - b[j - 1])
            dtw[i, j] = cost + min(dtw[i - 1, j], dtw[i, j - 1], dtw[i - 1, j - 1])
    return dtw[na, nb] / max(na, nb)


def match_contour(query_contour, db_contours, top_n=5):
    if len(query_contour) < 3:
        return []
    scores = []
    for name, contour in db_contours:
        if len(contour) < 3:
            continue
        cost = _dtw_cost(query_contour, contour)
        scores.append((cost, name))
    scores.sort(key=lambda x: x[0])
    return [(name, cost) for cost, name in scores[:top_n]]
