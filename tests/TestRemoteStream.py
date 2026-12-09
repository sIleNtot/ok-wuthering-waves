import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from src import remote_stream
from src.task.BaseWWTask import BaseWWTask


def windows_config():
    return {
        'windows': {
            'exe': ['Client-Win64-Shipping.exe'],
            'hwnd_class': 'UnrealWindow',
            'interaction': ['PostMessage', 'Pynput'],
        }
    }


class TestApplyRemoteStream(unittest.TestCase):

    def test_disabled_does_not_change_windows_target(self):
        config = windows_config()

        remote_stream.apply_to_windows(config, {'enabled': False, 'exe': 'Moonlight.exe'})

        self.assertEqual(['Client-Win64-Shipping.exe'], config['windows']['exe'])
        self.assertEqual('UnrealWindow', config['windows']['hwnd_class'])
        self.assertEqual(['PostMessage', 'Pynput'], config['windows']['interaction'])
        self.assertFalse(remote_stream.enabled(config))

    def test_enabled_targets_stream_client_window_without_post_message(self):
        config = windows_config()

        remote_stream.apply_to_windows(config, {
            'enabled': True,
            'exe': 'Moonlight.exe',
            'hwnd_class': 'SDL_app',
            'title': 'Moonlight',
            'interaction': 'PyDirect',
        })

        self.assertEqual(['Moonlight.exe'], config['windows']['exe'])
        self.assertEqual('SDL_app', config['windows']['hwnd_class'])
        self.assertEqual('Moonlight', config['windows']['title'])
        self.assertEqual(['PyDirect'], config['windows']['interaction'])
        self.assertTrue(remote_stream.enabled(config))

    def test_enabled_disables_local_game_launch(self):
        config = windows_config()

        remote_stream.apply_to_windows(config, {'enabled': True, 'exe': 'Moonlight.exe'})

        self.assertFalse(config['windows']['start_exe'])
        self.assertEqual('', config['windows']['launch_arguments']())

    def test_empty_exe_falls_back_to_window_enumeration(self):
        config = windows_config()

        remote_stream.apply_to_windows(config, {'enabled': True, 'exe': '', 'title': 'Moonlight'})

        self.assertEqual([], config['windows']['exe'])
        self.assertEqual('Moonlight', config['windows']['title'])

    def test_cloud_recognition_defaults_on_for_streamed_video(self):
        config = windows_config()

        remote_stream.apply_to_windows(config, {'enabled': True, 'exe': 'Moonlight.exe'})

        self.assertTrue(remote_stream.use_cloud_recognition(config))

    def test_cloud_recognition_can_be_disabled(self):
        config = windows_config()

        remote_stream.apply_to_windows(config, {
            'enabled': True,
            'exe': 'Moonlight.exe',
            'cloud_recognition': False,
        })

        self.assertFalse(remote_stream.use_cloud_recognition(config))


class TestLoadRemoteStream(unittest.TestCase):

    def test_missing_file_returns_disabled_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            settings = remote_stream.load(temp)

        self.assertFalse(settings['enabled'])
        self.assertEqual('PyDirect', settings['interaction'])

    def test_existing_file_is_merged_with_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'Remote Stream.json'
            path.write_text(json.dumps({'enabled': True, 'exe': 'Moonlight.exe'}), encoding='utf-8')

            settings = remote_stream.load(temp)

        self.assertTrue(settings['enabled'])
        self.assertEqual('Moonlight.exe', settings['exe'])
        self.assertEqual('PyDirect', settings['interaction'])
        self.assertEqual('zh_CN', settings['game_lang'])


class TestBaseWWTaskStreaming(unittest.TestCase):

    def task_with_config(self, remote_config):
        task = BaseWWTask.__new__(BaseWWTask)
        task._executor = SimpleNamespace(
            config={'remote_stream': remote_config},
            device_manager=SimpleNamespace(hwnd_window=SimpleNamespace(hwnd_title='Moonlight')),
        )
        task.is_browser = lambda: False
        return task

    def test_streamed_client_uses_configured_game_language(self):
        task = self.task_with_config({'enabled': True, 'game_lang': 'zh_TW'})

        self.assertEqual('zh_TW', task.game_lang)

    def test_pc_mode_keeps_existing_language_detection(self):
        task = self.task_with_config({'enabled': False, 'game_lang': 'zh_TW'})
        task._executor.device_manager.hwnd_window.hwnd_title = 'Wuthering Waves'

        self.assertEqual('en_US', task.game_lang)

    def test_streamed_video_is_detected_without_browser_device(self):
        task = self.task_with_config({'enabled': True})

        self.assertTrue(task.is_streamed())

    def test_streamed_video_can_use_pc_recognition(self):
        task = self.task_with_config({'enabled': True, 'cloud_recognition': False})

        self.assertFalse(task.use_cloud_recognition())

    def test_settings_page_keys_are_mapped_to_runtime_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'Remote Stream.json'
            path.write_text(json.dumps({
                'Use Stream Client': True,
                'Stream Client Exe': 'Moonlight.exe',
                'Stream Game Language': 'zh_TW',
            }), encoding='utf-8')

            settings = remote_stream.load(temp)

        self.assertTrue(settings['enabled'])
        self.assertEqual('Moonlight.exe', settings['exe'])
        self.assertEqual('zh_TW', settings['game_lang'])

if __name__ == '__main__':
    unittest.main()
