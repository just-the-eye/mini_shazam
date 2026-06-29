# Mini Shazam Offline

A fully offline music identification app built with Python and Kivy. Works entirely on-device — no cloud, no internet.

## How It Works

### Core Algorithm

1. **Audio loading** — Offline audio files (.mp3, .wav, .flac, .m4a) are loaded using `librosa`.

2. **Short-Time Fourier Transform (STFT)** — Each audio signal is transformed into the frequency domain using `librosa.stft`, producing a spectrogram (time vs frequency vs magnitude).

3. **Peak detection** — Local maxima in the magnitude spectrogram are found using a 3×3 maximum filter. Only peaks above the 99th percentile of non-zero magnitudes are kept — these represent the most prominent spectral features.

4. **Fingerprinting** — Each peak is stored as a `(frequency_bin, time_bin)` tuple. The full set of these tuples is the song's fingerprint.

5. **Matching** — A 5-second query recording goes through the same pipeline. Its peak *frequency bins* (ignoring exact time alignment) are intersected with each song's frequency bins. The song with the largest set overlap wins.

6. **Confidence score** — `confidence = overlap / len(query_fingerprint)`

### What is the Fourier Transform?

The Fourier Transform decomposes a time-domain signal (audio waveform) into its constituent frequencies. STFT (Short-Time Fourier Transform) does this in short overlapping windows, producing a spectrogram that shows how frequency content changes over time. This is the foundation of audio fingerprinting.

## Requirements

- Python 3.12+
- Packages listed in `requirements.txt`
- On Linux, `libportaudio2` for `sounddevice`:
  ```bash
  sudo apt-get install libportaudio2
  ```
- A microphone for recording audio snippets

## Installation

```bash
cd mini_shazam
pip install -r requirements.txt
```

## Usage

The launcher script tries Kivy GUI first, then web UI, then CLI:

```bash
cd mini_shazam
bash launch.sh
```

### Web UI (recommended for desktop)

```bash
cd mini_shazam
pip install flask
python server.py
# Open http://127.0.0.1:8080 in your browser
```

1. **Select Music Folder** — Type the path or use the browse dialog
2. **Build Fingerprint Database** — Scans all supported audio files (.mp3, .wav, .flac, .m4a), computes fingerprints, saves to `fingerprints.pkl`
3. **Record and Identify Song** — Click the button, play a 5-second snippet near the microphone. The app matches it and plays the identified song.

### Kivy GUI

```bash
python main.py
```

### CLI Test Mode

```bash
python test_cli.py
```

## Android Build

### Prerequisites

Install Buildozer and its dependencies:

```bash
pip install buildozer
sudo apt-get install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev
```

### Build APK

```bash
cd mini_shazam
buildozer android debug
```

The APK will be placed in `bin/`.

### Notes for Android

- `sounddevice` is excluded from the Android build — recording uses `android.media.MediaRecorder` via PyJNIus instead.
- `librosa` on Android runs without `numba` (it will be slower but functional). Set `NUMBA_DISABLE_JIT=1` if numba is accidentally pulled in.
- On Android 10+ (scoped storage), the app may not have direct filesystem access to arbitrary folders. You can grant "Manage all files" permission in system settings, or use the app's internal storage.
- Supported audio formats depend on system codecs. WAV and FLAC are most reliable.

## Project Structure

```
mini_shazam/
├── main.py              # Kivy application entry point
├── server.py            # Flask web server (desktop web UI)
├── fingerprint.py       # Audio fingerprinting (STFT, peak detection)
├── database.py          # Fingerprint storage and matching
├── recorder.py          # Audio recording (desktop + Android)
├── mini_shazam.kv       # Kivy UI layout
├── requirements.txt     # Python dependencies
├── buildozer.spec       # Android build configuration
├── launch.sh            # Launcher script (auto-detects available UI)
├── fingerprints.pkl     # Saved fingerprint database (generated)
├── templates/
│   └── index.html       # Web UI HTML template
├── static/
│   └── style.css        # Web UI stylesheet
└── README.md
```

## Limitations

- The fingerprinting algorithm is a simplified academic implementation. It works best on distinct, isolated audio snippets.
- Background noise significantly reduces match accuracy.
- Database is rebuilt from scratch each time — incremental updates are not supported.
- Very large music libraries may take several minutes to fingerprint on mobile hardware.
