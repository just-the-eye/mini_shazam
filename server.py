import os
import sys
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import flask
from flask import Flask, request, jsonify, send_file, render_template

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import database as db
import fingerprint as fp
import recorder as rec

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'fingerprints.db')

_old_pkl = os.path.join(BASE_DIR, 'fingerprints.pkl')
if os.path.exists(_old_pkl):
    os.remove(_old_pkl)

database = None
music_folder = ''
status = {'phase': 'idle', 'message': 'Ready', 'progress': 0}
match_song = None
match_path = None


def set_status(phase, message, progress=0):
    status['phase'] = phase
    status['message'] = message
    status['progress'] = progress


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/status')
def get_status():
    return jsonify(status)


@app.route('/api/scan', methods=['POST'])
def scan_folder():
    global database, music_folder

    folder = request.json.get('folder', '').strip()
    if not folder:
        return jsonify({'error': 'No folder provided'}), 400
    if not os.path.isdir(folder):
        return jsonify({'error': f'Folder not found: {folder}'}), 400

    music_folder = folder
    set_status('scanning', 'Scanning folder...', 0)

    def work():
        global database
        try:
            database = db.FingerprintDatabase()
            database.build(folder, _progress_cb)
            database.save(DB_PATH)
            count = database.get_song_count()
            set_status('idle', f'Database built — {count} songs indexed', 100)
        except Exception as e:
            set_status('error', f'Error: {str(e)}', 0)

    threading.Thread(target=work, daemon=True).start()
    return jsonify({'status': 'started'})


def _progress_cb(value):
    set_status('scanning', f'Scanning... {value:.0f}%', value)


@app.route('/api/identify', methods=['POST'])
def identify():
    global database, match_song, match_path

    set_status('recording', 'Recording 5 seconds...', 0)

    def work():
        global database, match_song, match_path
        try:
            set_status('recording', 'Recording audio...', 10)
            audio = rec.record_audio()
            set_status('recording', 'Computing fingerprint...', 40)

            query_fp = fp.compute_fingerprint(audio, rec.SAMPLE_RATE)

            db_local = database
            if db_local is None:
                if os.path.exists(DB_PATH):
                    db_local = db.FingerprintDatabase()
                    db_local.load(DB_PATH)
                    database = db_local
                else:
                    set_status('error', 'No database found. Scan a folder first.', 0)
                    return

            set_status('matching', f'Matching ({len(query_fp)} features)...', 70)
            song, conf = db_local.identify(query_fp)

            if song:
                match_song = song
                match_path = db_local.get_absolute_path(song) or os.path.join(music_folder, song)
                set_status('match', f'{song}  ({conf:.1%})', 100)
            else:
                match_song = None
                match_path = None
                set_status('idle', 'No match found', 0)
        except Exception as e:
            set_status('error', f'Error: {str(e)}', 0)

    threading.Thread(target=work, daemon=True).start()
    return jsonify({'status': 'started'})


@app.route('/api/hum-identify', methods=['POST'])
def hum_identify():
    global database, match_song, match_path

    set_status('recording', 'Recording 5 seconds for hum/sing...', 0)

    def work():
        global database, match_song, match_path
        try:
            set_status('recording', 'Recording audio...', 10)
            audio = rec.record_audio()
            set_status('recording', 'Extracting melody...', 40)

            import hummatcher as hm
            melody = hm.compute_melody_fingerprint(audio, rec.SAMPLE_RATE)

            if len(melody) < 3:
                set_status('error', 'Could not detect a clear melody', 0)
                return

            db_local = database
            if db_local is None:
                if os.path.exists(DB_PATH):
                    db_local = db.FingerprintDatabase()
                    db_local.load(DB_PATH)
                    database = db_local
                else:
                    set_status('error', 'No database found. Scan a folder first.', 0)
                    return

            set_status('matching', f'Matching melody ({len(melody)} frames)...', 70)
            song, conf = db_local.hum_identify(melody)

            if song:
                match_song = song
                match_path = db_local.get_absolute_path(song) or os.path.join(music_folder, song)
                set_status('match', f'Hum match: {song}  ({conf:.1%})', 100)
            else:
                match_song = None
                match_path = None
                set_status('idle', 'No hum match found', 0)
        except Exception as e:
            set_status('error', f'Error: {str(e)}', 0)

    threading.Thread(target=work, daemon=True).start()
    return jsonify({'status': 'started'})


@app.route('/api/play')
def play_song():
    if not match_path or not os.path.isfile(match_path):
        return jsonify({'error': 'No matched song to play'}), 404
    return send_file(match_path, mimetype='audio/mpeg')


@app.route('/api/browse')
def browse_folders():
    path = request.args.get('path', os.path.expanduser('~'))
    if not os.path.isdir(path):
        path = os.path.expanduser('~')
    items = []
    try:
        for entry in sorted(os.listdir(path)):
            full = os.path.join(path, entry)
            if os.path.isdir(full) and not entry.startswith('.'):
                items.append({'name': entry, 'path': full})
    except PermissionError:
        pass
    return jsonify({'current': path, 'parent': os.path.dirname(path), 'items': items})


@app.route('/api/reset')
def reset():
    global database, match_song, match_path
    database = None
    match_song = None
    match_path = None
    set_status('idle', 'Ready', 0)
    return jsonify({'status': 'ok'})


def main():
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', 8080))
    print(f'Mini Shazam Offline — http://{host}:{port}')
    app.run(host=host, port=port, debug=False)


if __name__ == '__main__':
    main()
