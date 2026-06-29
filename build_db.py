"""Standalone database builder — logs to build.log"""
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build.log')


def log(msg):
    line = f'[{datetime.now().strftime("%H:%M:%S")}] {msg}'
    print(line)
    with open(LOG, 'a') as f:
        f.write(line + '\n')


def main():
    with open(LOG, 'w') as f:
        f.write('=== Build started ===\n')

    if len(sys.argv) < 2:
        folder = input("Path to music folder: ").strip()
    else:
        folder = sys.argv[1]

    log(f'Folder: {folder}')

    if not os.path.isdir(folder):
        log(f'ERROR: Folder not found: {folder}')
        sys.exit(1)

    log('Importing fingerprint...')
    from database import FingerprintDatabase

    log('Starting build...')
    db = FingerprintDatabase()

    try:
        db.build(folder)
    except Exception as e:
        log(f'BUILD FAILED: {e}')
        import traceback
        traceback.print_exc()
        sys.exit(1)

    count = db.get_song_count()
    log(f'Done — {count} songs indexed')

    meta_path = os.path.join(os.path.dirname(__file__), 'fingerprints.db')
    db.save(meta_path)
    log(f'Metadata saved')
    log(f'Fingerprints in: {db._fp_dir}')
    log('=== Build finished ===')


if __name__ == '__main__':
    main()
