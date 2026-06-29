#!/usr/bin/env python3
"""CLI test mode for Mini Shazam Offline.
Run this to test fingerprinting when Kivy is not available."""
import os
import sys
import numpy as np

SAMPLE_RATE = 22050

def generate_test_signal(freq_hz, duration_sec):
    t = np.linspace(0, duration_sec, int(SAMPLE_RATE * duration_sec), endpoint=False)
    return np.sin(2 * np.pi * freq_hz * t)

def test_fingerprinting():
    print("Testing fingerprint module...")
    from fingerprint import compute_fingerprint, fingerprint_file

    fp1 = compute_fingerprint(generate_test_signal(440, 180), SAMPLE_RATE)
    fp2 = compute_fingerprint(generate_test_signal(880, 180), SAMPLE_RATE)
    fp_q = compute_fingerprint(generate_test_signal(440, 5), SAMPLE_RATE)

    print(f"  440Hz song fingerprint: {len(fp1)} peaks")
    print(f"  880Hz song fingerprint: {len(fp2)} peaks")
    print(f"  440Hz query fingerprint: {len(fp_q)} peaks")
    print("  fingerprint.py OK")

def test_database():
    print("Testing database module...")
    from database import FingerprintDatabase

    db = FingerprintDatabase()
    db.fingerprints['song_440hz'] = compute_fingerprint(generate_test_signal(440, 180), SAMPLE_RATE)
    db.fingerprints['song_880hz'] = compute_fingerprint(generate_test_signal(880, 180), SAMPLE_RATE)

    q = compute_fingerprint(generate_test_signal(440, 5), SAMPLE_RATE)
    match, conf = db.identify(q)
    print(f"  Query 440Hz → matched: {match} (confidence: {conf:.1%})")

    q2 = compute_fingerprint(generate_test_signal(880, 5), SAMPLE_RATE)
    match2, conf2 = db.identify(q2)
    print(f"  Query 880Hz → matched: {match2} (confidence: {conf2:.1%})")

    db_path = os.path.join(os.path.dirname(__file__), 'fingerprints.pkl')
    db.save(db_path)
    db2 = FingerprintDatabase()
    db2.load(db_path)
    print(f"  Saved & reloaded {db2.get_song_count()} songs")
    os.remove(db_path)
    print("  database.py OK")

def test_real_file():
    print("Testing real audio file loading...")
    from fingerprint import load_audio, compute_fingerprint
    import glob

    music_dir = input("  Enter path to a test audio file (or press Enter to skip): ").strip()
    if not music_dir or not os.path.isfile(music_dir):
        print("  Skipped")
        return

    try:
        y, sr = load_audio(music_dir)
        print(f"  Loaded: {len(y)} samples at {sr}Hz ({len(y)/sr:.1f}s)")
        fp = compute_fingerprint(y, sr)
        print(f"  Fingerprint: {len(fp)} peaks")
        print("  Real file loading OK")
    except Exception as e:
        print(f"  Error: {e}")

if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

    print("=" * 50)
    print("  Mini Shazam Offline — CLI Test Mode")
    print("=" * 50)
    print()

    from fingerprint import compute_fingerprint

    test_fingerprinting()
    print()
    test_database()
    print()
    test_real_file()

    print()
    print("All tests complete!")
    print()
    print("To run the GUI, install Kivy on a Python 3.8-3.13 environment:")
    print("  pip install kivy")
    print("  python main.py")
