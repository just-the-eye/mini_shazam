import os
import threading
import time
from datetime import datetime

from kivy.app import App
from kivy.config import Config
Config.set('graphics', 'width', '600')
Config.set('graphics', 'height', '550')

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.filechooser import FileChooserListView
from kivy.clock import Clock
from kivy.core.audio import SoundLoader


class MiniShazamLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.database = None
        self._first_log = True
        self._match_song = None
        self._match_path = None
        self._sound = None
        self._build_running = False
        self._build_cancel = threading.Event()
        self.orientation = 'vertical'
        self.spacing = 8
        self.padding = 12

        self._build_ui()

    def _build_ui(self):
        title = Label(
            text='Mini Shazam Offline',
            font_size='26sp',
            bold=True,
            color=(0.8, 0.05, 0.2, 1),
            size_hint_y=0.1
        )
        self.add_widget(title)

        folder_row = BoxLayout(size_hint_y=0.08, spacing=5)
        self.folder_input = TextInput(
            hint_text='Path to music folder',
            multiline=False,
            size_hint_x=0.75,
            background_color=(1, 1, 1, 1),
            foreground_color=(0, 0, 0, 1),
            cursor_color=(0.8, 0.05, 0.2, 1),
            padding=(8, 8)
        )
        self.browse_btn = Button(
            text='Browse',
            size_hint_x=0.25,
            background_color=(0.3, 0.4, 0.7, 1),
            color=(1, 1, 1, 1),
            on_release=self.select_folder_dialog
        )
        folder_row.add_widget(self.folder_input)
        folder_row.add_widget(self.browse_btn)
        self.add_widget(folder_row)

        self.build_btn = Button(
            text='Build Fingerprint Database',
            size_hint_y=0.09,
            background_color=(0.3, 0.4, 0.7, 1),
            color=(1, 1, 1, 1),
            on_press=self.build_database
        )
        self.add_widget(self.build_btn)

        self.progress = ProgressBar(
            value=0,
            size_hint_y=0.04
        )
        self.add_widget(self.progress)

        self.status_label = Label(
            text='',
            size_hint_y=0.05,
            color=(0.3, 0.3, 0.3, 1),
            font_size='11sp',
            halign='center',
            valign='middle'
        )
        self.status_label.bind(width=lambda inst, val: setattr(inst, 'text_size', (val, None)))
        self.add_widget(self.status_label)

        self.record_btn = Button(
            text='Record and Identify Song',
            size_hint_y=0.09,
            background_color=(0.8, 0.05, 0.2, 1),
            color=(1, 1, 1, 1),
            on_press=self.record_and_identify
        )
        self.add_widget(self.record_btn)

        self.hum_btn = Button(
            text='Hum / Sing to Search',
            size_hint_y=0.09,
            background_color=(0.1, 0.7, 0.3, 1),
            color=(1, 1, 1, 1),
            on_press=self.hum_and_identify
        )
        self.add_widget(self.hum_btn)

        self.result_label = Label(
            text='No song identified yet',
            size_hint_y=0.08,
            color=(0, 0, 0, 1),
            font_size='14sp',
            halign='center',
            valign='middle'
        )
        self.result_label.bind(width=lambda inst, val: setattr(inst, 'text_size', (val, None)))
        self.add_widget(self.result_label)

        self.play_btn = Button(
            text='Play Matched Song',
            size_hint_y=0.08,
            background_color=(0.5, 0.2, 0.7, 1),
            color=(1, 1, 1, 1),
            disabled=True,
            on_press=self.play_matched_song
        )
        self.add_widget(self.play_btn)

        log_header = Label(
            text='Log',
            size_hint_y=0.04,
            color=(0.8, 0.05, 0.2, 1),
            font_size='12sp',
            bold=True
        )
        self.add_widget(log_header)

        scroll = ScrollView()
        self.log_output = Label(
            text='Ready.',
            size_hint_y=None,
            color=(0.2, 0.2, 0.2, 1),
            font_size='11sp',
            padding=(4, 4)
        )
        self.log_output.bind(width=lambda inst, val: setattr(inst, 'text_size', (val, None)))
        self.log_output.bind(texture_size=lambda inst, val: setattr(self.log_output, 'height', val[1] if isinstance(val, list) else val))
        scroll.add_widget(self.log_output)
        self.add_widget(scroll)

    def _on_android(self):
        try:
            import android
            return True
        except ImportError:
            return False

    def select_folder_dialog(self, *args):
        if self._on_android():
            from android_storage import pick_folder
            self.log('Opening folder picker...')
            pick_folder(callback=self._folder_picked_android)
        else:
            self._desktop_folder_dialog()

    def _desktop_folder_dialog(self):
        box = BoxLayout(orientation='vertical')
        fc = FileChooserListView(dirselect=True)
        box.add_widget(fc)

        btn_box = BoxLayout(size_hint_y=0.1, spacing=10)
        popup = Popup(
            title='Select Music Folder',
            content=box,
            size_hint=(0.95, 0.95)
        )
        btn_box.add_widget(Button(
            text='Select',
            on_release=lambda x: self._folder_selected(fc.selection, popup)
        ))
        btn_box.add_widget(Button(
            text='Cancel',
            on_release=lambda x: popup.dismiss()
        ))
        box.add_widget(btn_box)
        popup.open()

    def _folder_selected(self, selection, popup):
        if selection:
            path = selection[0]
            if path.startswith('/'):
                self.folder_input.text = path
            else:
                self.log(f'Folder selected but path may not be usable: {path}')
        popup.dismiss()

    def _folder_picked_android(self, uri_string):
        if uri_string:
            self.folder_input.text = uri_string
            self.log(f'Folder access granted')
        else:
            self.log('Folder selection cancelled')

    def log(self, message):
        def _do(dt):
            ts = datetime.now().strftime('%H:%M:%S')
            if self._first_log:
                self.log_output.text = f'[{ts}] {message}'
                self._first_log = False
            else:
                self.log_output.text += f'\n[{ts}] {message}'
        Clock.schedule_once(_do)

    def _build_finished(self, stopped=False, count=None):
        self._build_running = False
        self.build_btn.text = 'Build Fingerprint Database'
        if stopped:
            self.status_label.text = 'Scanning stopped'
            self.log('Scanning stopped')
        elif count is not None:
            self.status_label.text = f'Ready — {count} songs indexed'

    def build_database(self, *args):
        if self._build_running:
            self._build_cancel.set()
            self.build_btn.text = 'Stopping...'
            self.build_btn.disabled = True
            self.log('Stopping scan after current song...')
            return

        folder = self.folder_input.text.strip()
        if not folder:
            self.log('Error: Please select or enter a music folder')
            return

        is_content_uri = folder.startswith('content://')
        if not is_content_uri and not os.path.isdir(folder):
            self.log(f'Error: Folder not found: {folder}')
            return

        self.log('Building fingerprint database...')
        self.progress.value = 0
        self.status_label.text = 'Scanning folder...'
        self._build_running = True
        self._build_cancel.clear()
        self.build_btn.text = 'Stop Scanning'

        import database as db

        def work():
            stopped = False
            start = time.time()
            current_rel = ['']
            try:
                if is_content_uri:
                    from android_storage import get_private_dir
                    fp_dir = os.path.join(get_private_dir(), '.minishazam_fp')
                    database = db.FingerprintDatabase(fp_dir=fp_dir)
                else:
                    database = db.FingerprintDatabase()

                def on_progress(pct):
                    elapsed = time.time() - start
                    done = pct / 100.0
                    remaining_s = (elapsed / done) * (1.0 - done) if done > 0 else 0
                    if remaining_s < 120:
                        eta = f'{remaining_s:.0f}s'
                    else:
                        eta = f'{remaining_s / 60:.1f}m'

                    def update(dt):
                        self.progress.value = pct / 100.0
                        self.status_label.text = f'[{pct:.0f}%] {current_rel[0]} — ETA: {eta}'
                    Clock.schedule_once(update)

                def on_log(rel, index, total):
                    current_rel[0] = rel
                    self.log(f'[{index}/{total}] Fingerprinting: {rel}')

                database.build(
                    folder,
                    content_uri=folder if is_content_uri else None,
                    progress_callback=on_progress,
                    log_callback=on_log,
                    force_inline=True,
                    cancel_check=lambda: self._build_cancel.is_set()
                )

                stopped = self._build_cancel.is_set()
                if not stopped:
                    db_path = os.path.join(
                        os.path.dirname(os.path.abspath(__file__)),
                        'fingerprints.db'
                    )
                    database.save(db_path)
                    self.database = database
                    count = database.get_song_count()
                    self.log(f'Database ready — {count} songs indexed')
                    Clock.schedule_once(lambda dt: self._build_finished(count=count))
                else:
                    Clock.schedule_once(lambda dt: self._build_finished(stopped=True))
            except Exception as e:
                self.log(f'Error: {str(e)}')
                Clock.schedule_once(lambda dt: self._build_finished(stopped=True))
            finally:
                Clock.schedule_once(lambda dt: setattr(self.build_btn, 'disabled', False))

        threading.Thread(target=work, daemon=True).start()

    def _update_progress(self, value):
        Clock.schedule_once(lambda dt: setattr(self.progress, 'value', value))

    def record_and_identify(self, *args):
        self.log('Recording 5 seconds...')
        self.result_label.text = 'Recording...'
        self.record_btn.disabled = True

        import recorder as rec
        import fingerprint as fp

        def work():
            try:
                audio = rec.record_audio()
                self.log('Recording complete. Computing fingerprint...')

                query_fp = fp.compute_fingerprint(audio, rec.SAMPLE_RATE)
                self.log(f'Query has {len(query_fp)} peak features')

                if self.database is None:
                    db_path = os.path.join(
                        os.path.dirname(os.path.abspath(__file__)),
                        'fingerprints.db'
                    )
                    if os.path.exists(db_path):
                        import database as db
                        self.database = db.FingerprintDatabase()
                        self.database.load(db_path)
                        self.log(f'Loaded {self.database.get_song_count()} fingerprints')
                    else:
                        self.log('No database found. Build one first.')
                        Clock.schedule_once(lambda dt: setattr(self.record_btn, 'disabled', False))
                        return

                song, conf = self.database.identify(query_fp)

                if song:
                    res = f'{song}  ({conf:.1%})'
                    self.log(f'Match: {song} (confidence: {conf:.1%})')
                    self._match_song = song
                    self._match_path = self.database.get_absolute_path(song)
                    if not self._match_path:
                        self._match_path = os.path.join(
                            self.folder_input.text.strip(), song
                        )
                    Clock.schedule_once(lambda dt: setattr(self.play_btn, 'disabled', False))
                else:
                    res = 'No match found'
                    self.log('No matching song found')
                    self._match_song = None
                    self._match_path = None
                    Clock.schedule_once(lambda dt: setattr(self.play_btn, 'disabled', True))

                Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', res))
            except Exception as e:
                self.log(f'Error: {str(e)}')
                Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', 'Error during identification'))
            finally:
                Clock.schedule_once(lambda dt: setattr(self.record_btn, 'disabled', False))

        threading.Thread(target=work, daemon=True).start()

    def hum_and_identify(self, *args):
        self.log('Recording 5 seconds for hum/sing recognition...')
        self.result_label.text = 'Listening...'
        self.hum_btn.disabled = True

        import recorder as rec
        import hummatcher as hm

        def work():
            try:
                audio = rec.record_audio(duration=5)
                self.log('Recording complete. Extracting melody...')

                melody = hm.compute_melody_fingerprint(audio, rec.SAMPLE_RATE)
                self.log(f'Melody contour has {len(melody)} frames')

                if len(melody) < 3:
                    self.log('Could not extract a clear melody from your recording')
                    Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', 'Could not detect melody'))
                    return

                if self.database is None:
                    db_path = os.path.join(
                        os.path.dirname(os.path.abspath(__file__)),
                        'fingerprints.db'
                    )
                    if os.path.exists(db_path):
                        import database as db
                        self.database = db.FingerprintDatabase()
                        self.database.load(db_path)
                        self.log(f'Loaded {self.database.get_song_count()} fingerprints')
                    else:
                        self.log('No database found. Build one first.')
                        return

                song, conf = self.database.hum_identify(melody)

                if song:
                    res = f'Hum match: {song}  ({conf:.1%})'
                    self.log(f'Hum match: {song} (confidence: {conf:.1%})')
                    self._match_song = song
                    self._match_path = self.database.get_absolute_path(song)
                    if not self._match_path:
                        self._match_path = os.path.join(
                            self.folder_input.text.strip(), song
                        )
                    Clock.schedule_once(lambda dt: setattr(self.play_btn, 'disabled', False))
                else:
                    res = 'No hum match found'
                    self.log('No matching song found for your hum/singing')
                    self._match_song = None
                    self._match_path = None
                    Clock.schedule_once(lambda dt: setattr(self.play_btn, 'disabled', True))

                Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', res))
            except Exception as e:
                self.log(f'Error: {str(e)}')
                Clock.schedule_once(lambda dt: setattr(self.result_label, 'text', 'Error during hum identification'))
            finally:
                Clock.schedule_once(lambda dt: setattr(self.hum_btn, 'disabled', False))

        threading.Thread(target=work, daemon=True).start()

    def play_matched_song(self, *args):
        if self._sound and self._sound.state == 'play':
            self._sound.stop()
            self._sound.unload()
            self._sound = None
            self.play_btn.text = 'Play Matched Song'
            return

        if not self._match_path or not os.path.isfile(self._match_path):
            self.log(f'File not found: {self._match_path}')
            self.play_btn.disabled = True
            return

        self.log(f'Playing: {self._match_song}')
        try:
            self._sound = SoundLoader.load(self._match_path)
            if self._sound:
                self._sound.bind(on_stop=lambda s: Clock.schedule_once(
                    lambda dt: setattr(self.play_btn, 'text', 'Play Matched Song')
                ))
                self._sound.play()
                self.play_btn.text = 'Stop'
            else:
                self.log('Error: could not load audio file for playback')
        except Exception as e:
            self.log(f'Playback error: {str(e)}')


class MiniShazamApp(App):
    def build(self):
        self.title = 'Mini Shazam Offline'
        from kivy.core.window import Window
        Window.clearcolor = (0.9, 0.9, 0.95, 1)
        return MiniShazamLayout()


if __name__ == '__main__':
    MiniShazamApp().run()
