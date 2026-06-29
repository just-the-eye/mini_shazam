"""Fingerprint a single audio file in an isolated subprocess."""
import sys
import os
import pickle

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fingerprint as fp
import hummatcher as hm

file_path, rel, output_dir = sys.argv[1], sys.argv[2], sys.argv[3]
peaks = fp.fingerprint_file(file_path)
hashes = fp.generate_hashes(peaks)
melody = hm.melody_fingerprint_file(file_path)
safe = rel.replace('/', '_').replace('\\', '_') + '.fp'
with open(os.path.join(output_dir, safe), 'wb') as f:
    pickle.dump((rel, hashes, melody), f)
