import os
import pickle

SUPPORTED_EXT = ('.mp3', '.wav', '.flac', '.m4a')

try:
    import android
    _USE_SUBPROCESS = False
except ImportError:
    _USE_SUBPROCESS = True


class FingerprintDatabase:
    def __init__(self, fp_dir=None):
        self._fp_dir = fp_dir
        self._base_path = None

    @property
    def base_path(self):
        return self._base_path

    @property
    def fp_dir(self):
        if self._fp_dir:
            return self._fp_dir
        if self._base_path:
            return os.path.join(self._base_path, '.minishazam_fp')
        return None

    def build(self, folder_path, content_uri=None, progress_callback=None, log_callback=None,
              force_inline=False, cancel_check=None):
        import fingerprint as fp
        import hummatcher as hm

        if content_uri:
            from android_storage import list_audio_files, read_audio, get_private_dir
            self._base_path = content_uri
            if not self._fp_dir:
                self._fp_dir = os.path.join(get_private_dir(), '.minishazam_fp')
            os.makedirs(self._fp_dir, exist_ok=True)
            all_files = list_audio_files(content_uri)
            if not all_files:
                raise ValueError("No supported audio files found")
            audio_info = []
            for rel, file_uri in all_files:
                safe = rel.replace('/', '_').replace('\\', '_') + '.fp'
                out = os.path.join(self._fp_dir, safe)
                if not os.path.exists(out):
                    audio_info.append((rel, file_uri, out))
            if not audio_info:
                print("All songs already fingerprinted — nothing to do")
                return
            total = len(audio_info)
            for i, (rel, file_uri, out) in enumerate(audio_info):
                if cancel_check and cancel_check():
                    return
                if log_callback:
                    log_callback(rel, i + 1, total)
                try:
                    y, sr = read_audio(file_uri)
                    peaks = fp.compute_fingerprint(y, sr)
                    hashes = fp.generate_hashes(peaks)
                    melody = hm.compute_melody_fingerprint(y, sr)
                    with open(out, 'wb') as f:
                        pickle.dump((rel, hashes, melody), f)
                except Exception as e:
                    print(f"Error fingerprinting {rel}: {e}")
                if progress_callback:
                    progress_callback((i + 1) / total * 100)
        else:
            self._base_path = os.path.abspath(folder_path)
            if not self._fp_dir:
                self._fp_dir = os.path.join(self._base_path, '.minishazam_fp')
            os.makedirs(self._fp_dir, exist_ok=True)
            all_audio_files = []
            for root, dirs, files in os.walk(folder_path):
                for f in files:
                    if f.lower().endswith(SUPPORTED_EXT):
                        all_audio_files.append(os.path.join(root, f))
            if not all_audio_files:
                raise ValueError("No supported audio files found")
            audio_files = []
            for file_path in all_audio_files:
                rel = os.path.relpath(file_path, folder_path)
                safe = rel.replace('/', '_').replace('\\', '_') + '.fp'
                out = os.path.join(self._fp_dir, safe)
                if not os.path.exists(out):
                    audio_files.append(file_path)
            if not audio_files:
                print("All songs already fingerprinted — nothing to do")
                return
            total = len(audio_files)
            for i, file_path in enumerate(audio_files):
                if cancel_check and cancel_check():
                    return
                rel = os.path.relpath(file_path, folder_path)
                safe = rel.replace('/', '_').replace('\\', '_') + '.fp'
                out = os.path.join(self._fp_dir, safe)
                if log_callback:
                    log_callback(rel, i + 1, total)
                try:
                    if not force_inline and _USE_SUBPROCESS:
                        import subprocess, sys
                        worker = os.path.join(os.path.dirname(__file__), '_fingerprint_worker.py')
                        subprocess.run(
                            [sys.executable, worker, file_path, rel, self._fp_dir],
                            check=True, capture_output=True, timeout=300
                        )
                    else:
                        y, sr = fp.load_audio(file_path)
                        peaks = fp.compute_fingerprint(y, sr)
                        hashes = fp.generate_hashes(peaks)
                        melody = hm.compute_melody_fingerprint(y, sr)
                        with open(out, 'wb') as f:
                            pickle.dump((rel, hashes, melody), f)
                except Exception as e:
                    print(f"Error fingerprinting {file_path}: {e}")
                if progress_callback:
                    progress_callback((i + 1) / total * 100)

    def identify(self, query_fp):
        import fingerprint as fp
        d = self.fp_dir
        if not d:
            return None, 0.0

        q_hashes = fp.generate_hashes(query_fp)
        if not q_hashes:
            return None, 0.0

        q_hash_vals = {h for h, _ in q_hashes}
        best_name = None
        best_score = 0

        try:
            for fname in os.listdir(d):
                if not fname.endswith('.fp'):
                    continue
                with open(os.path.join(d, fname), 'rb') as f:
                    data = pickle.load(f)
                    name, song_hashes = data[0], data[1]
                s_hash_vals = {h for h, _ in song_hashes}
                overlap = len(q_hash_vals & s_hash_vals)
                if overlap > best_score:
                    best_score = overlap
                    best_name = name
        except FileNotFoundError:
            return None, 0.0

        if best_name is None:
            return None, 0.0
        confidence = min(best_score / max(len(q_hashes), 1), 1.0)
        return best_name, confidence

    def hum_identify(self, query_contour):
        import hummatcher as hm
        d = self.fp_dir
        if not d:
            return None, 0.0
        contours = []
        try:
            for fname in os.listdir(d):
                if not fname.endswith('.fp'):
                    continue
                with open(os.path.join(d, fname), 'rb') as f:
                    data = pickle.load(f)
                    melody = data[2] if len(data) > 2 else None
                    if melody is not None and len(melody) > 0:
                        contours.append((data[0], melody))
        except (FileNotFoundError, IndexError):
            return None, 0.0
        if not contours:
            return None, 0.0
        results = hm.match_contour(query_contour, contours, top_n=1)
        if results:
            name, cost = results[0]
            similarity = max(0.0, 1.0 - cost / 10.0)
            return name, similarity
        return None, 0.0

    def save(self, path):
        meta = {'base_path': self._base_path, 'fp_dir': self._fp_dir}
        with open(path, 'wb') as f:
            pickle.dump(meta, f)

    def load(self, path):
        with open(path, 'rb') as f:
            meta = pickle.load(f)
        self._base_path = meta.get('base_path', '')
        self._fp_dir = meta.get('fp_dir')
        if not self._fp_dir and self._base_path:
            self._fp_dir = os.path.join(self._base_path, '.minishazam_fp')

    def get_song_count(self):
        d = self.fp_dir
        if not d:
            return 0
        try:
            return len([f for f in os.listdir(d) if f.endswith('.fp')])
        except FileNotFoundError:
            return 0

    def get_absolute_path(self, rel):
        if self._base_path and rel and not self._base_path.startswith('content://'):
            return os.path.join(self._base_path, rel)
        return None
