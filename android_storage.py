"""
Android Storage Access Framework helper.
Provides SAF-based folder picking, file listing, and audio decoding via content URIs.
Only import this on Android (guarded by ImportError).
"""

import os

SUPPORTED_EXT = ('.mp3', '.wav', '.flac', '.m4a', '.aac', '.ogg', '.opus')

_REQ_FOLDER = 9001
_folder_callback = None
_folder_uri = None
_init_done = False


def _get_classes():
    from jnius import autoclass, cast
    if not hasattr(_get_classes, '_cache'):
        cache = {}
        cache['PythonActivity'] = autoclass('org.kivy.android.PythonActivity')
        cache['mActivity'] = cast('android.app.Activity', cache['PythonActivity'].mActivity)
        cache['Intent'] = autoclass('android.content.Intent')
        cache['Uri'] = autoclass('android.net.Uri')
        cache['DocumentsContract'] = autoclass('android.provider.DocumentsContract')
        cache['MediaExtractor'] = autoclass('android.media.MediaExtractor')
        cache['MediaFormat'] = autoclass('android.media.MediaFormat')
        cache['MediaCodec'] = autoclass('android.media.MediaCodec')
        cache['ByteBuffer'] = autoclass('java.nio.ByteBuffer')
        cache['BufferInfo'] = autoclass('android.media.MediaCodec$BufferInfo')
        cache['DocumentFile'] = autoclass('androidx.documentfile.provider.DocumentFile')
        _get_classes._cache = cache
    return _get_classes._cache


def _on_activity_result(req, res, data):
    global _folder_uri, _folder_callback
    if req != _REQ_FOLDER:
        return
    cb = _folder_callback
    _folder_callback = None
    if res == -1 and data is not None:
        cls = _get_classes()
        uri = data.getData()
        cls['mActivity'].getContentResolver().takePersistableUriPermission(
            uri, cls['Intent'].FLAG_GRANT_READ_URI_PERMISSION
        )
        _folder_uri = uri.toString()
        if cb:
            cb(_folder_uri)
    else:
        if cb:
            cb(None)


def init():
    global _init_done
    if _init_done:
        return
    from android import activity
    activity.bind(on_activity_result=_on_activity_result)
    _init_done = True


def pick_folder(callback):
    global _folder_callback
    init()
    _folder_callback = callback
    cls = _get_classes()
    intent = cls['Intent'](cls['Intent'].ACTION_OPEN_DOCUMENT_TREE)
    intent.addFlags(cls['Intent'].FLAG_GRANT_READ_URI_PERMISSION | cls['Intent'].FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
    cls['mActivity'].startActivityForResult(intent, _REQ_FOLDER)


def get_saved_folder_uri():
    return _folder_uri


def set_folder_uri(uri_string):
    global _folder_uri
    _folder_uri = uri_string


def list_audio_files(tree_uri_string):
    from jnius import autoclass
    cls = _get_classes()
    tree_uri = cls['Uri'].parse(tree_uri_string)
    root = cls['DocumentFile'].fromTreeUri(cls['mActivity'], tree_uri)
    results = []
    _walk(root, '', results)
    return results


def _walk(doc, prefix, results):
    for child in doc.listFiles():
        name = child.getName()
        if name is None:
            continue
        if child.isDirectory():
            _walk(child, os.path.join(prefix, name), results)
        elif child.isFile() and name.lower().endswith(SUPPORTED_EXT):
            results.append((os.path.join(prefix, name), child.getUri().toString()))


def get_private_dir():
    cls = _get_classes()
    return cls['mActivity'].getFilesDir().getAbsolutePath()


def _resample(y, orig_sr, target_sr):
    import numpy as np
    if orig_sr == target_sr:
        return y
    target_len = int(len(y) * target_sr / orig_sr)
    x_old = np.linspace(0, 1, len(y))
    x_new = np.linspace(0, 1, target_len)
    return np.interp(x_new, x_old, y).astype(np.float32)


def read_audio(uri_string, sr=8000):
    import numpy as np
    cls = _get_classes()

    extractor = cls['MediaExtractor']()

    if str(uri_string).startswith('content://'):
        context = cls['mActivity'].getApplicationContext()
        uri = cls['Uri'].parse(str(uri_string))
        extractor.setDataSource(context, uri, None)
    else:
        extractor.setDataSource(str(uri_string))

    track_index = -1
    for i in range(extractor.getTrackCount()):
        fmt = extractor.getTrackFormat(i)
        mime = fmt.getString(cls['MediaFormat'].KEY_MIME)
        if mime and mime.startswith('audio/'):
            track_index = i
            break

    if track_index < 0:
        extractor.release()
        raise RuntimeError("No audio track found")

    extractor.selectTrack(track_index)
    fmt = extractor.getTrackFormat(track_index)
    mime = fmt.getString(cls['MediaFormat'].KEY_MIME)

    codec = cls['MediaCodec'].createDecoderByType(mime)
    codec.configure(fmt, None, None, 0)
    codec.start()

    all_pcm = []
    input_bufs = codec.getInputBuffers()
    output_bufs = codec.getOutputBuffers()
    input_done = False
    saw_output_eos = False
    info = cls['BufferInfo']()

    while not saw_output_eos:
        if not input_done:
            in_idx = codec.dequeueInputBuffer(10000)
            if in_idx >= 0:
                if extractor.getSampleFlags() == 4:
                    codec.queueInputBuffer(in_idx, 0, 0, 0, 4)
                    input_done = True
                else:
                    buf = input_bufs[in_idx]
                    sample_size = extractor.readSampleData(buf, 0)
                    if sample_size < 0:
                        codec.queueInputBuffer(in_idx, 0, 0, 0, 4)
                        input_done = True
                    else:
                        codec.queueInputBuffer(in_idx, 0, sample_size, extractor.getSampleTime(), 0)
                        extractor.advance()

        out_idx = codec.dequeueOutputBuffer(info, 10000)
        if out_idx >= 0:
            if info.flags & 4:
                saw_output_eos = True
            if info.size > 0:
                buf = output_bufs[out_idx]
                pcm = bytearray(info.size)
                buf.position(info.offset)
                buf.get(pcm, 0, info.size)
                all_pcm.append(bytes(pcm))
            codec.releaseOutputBuffer(out_idx, False)
        elif out_idx == -1:
            continue

    codec.stop()
    codec.release()
    extractor.release()

    if not all_pcm:
        raise RuntimeError("No decoded audio data")

    raw = b''.join(all_pcm)
    y = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0

    if fmt.containsKey(cls['MediaFormat'].KEY_CHANNEL_COUNT):
        channels = fmt.getInteger(cls['MediaFormat'].KEY_CHANNEL_COUNT)
        if channels > 1:
            y = y.reshape(-1, channels).mean(axis=1)

    orig_sr = fmt.getInteger(cls['MediaFormat'].KEY_SAMPLE_RATE) if fmt.containsKey(cls['MediaFormat'].KEY_SAMPLE_RATE) else sr
    if orig_sr != sr:
        y = _resample(y, orig_sr, sr)
    return y.astype(np.float32), sr
