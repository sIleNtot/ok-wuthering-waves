"""Settings for running the PC game through a low-latency stream client.

The game itself runs on another Windows session or machine. This machine only
captures the stream client window (for example Moonlight) and sends real input
to it. The capture path is the normal PC window capture, so the game tasks do
not need a separate device backend.

The settings are read before ok-script creates its device manager: the stream
client has to become the ``windows`` target before the device list is built.
"""

from ok.util.file import get_relative_path, read_json_file

CONFIG_NAME = 'Remote Stream'

REMOTE_STREAM_DEFAULTS = {
    'enabled': False,
    'exe': 'Moonlight.exe',
    'hwnd_class': '',
    'title': '',
    'game_lang': 'zh_CN',
    'interaction': 'PyDirect',
    # Video compression makes the cloud-game recognition paths useful even for
    # a LAN stream. They can be turned off for a very high quality stream.
    'cloud_recognition': True,
}

# Human-readable keys shown in the settings page and stored in the JSON file.
OPTION_DEFAULTS = {
    'Use Stream Client': False,
    'Stream Client Exe': 'Moonlight.exe',
    'Stream Client Window Class': '',
    'Stream Client Window Title': '',
    'Stream Game Language': 'zh_CN',
    'Stream Client Interaction': 'PyDirect',
    'Use Streamed Video Recognition': True,
}

_OPTION_TO_KEY = {
    'Use Stream Client': 'enabled',
    'Stream Client Exe': 'exe',
    'Stream Client Window Class': 'hwnd_class',
    'Stream Client Window Title': 'title',
    'Stream Game Language': 'game_lang',
    'Stream Client Interaction': 'interaction',
    'Use Streamed Video Recognition': 'cloud_recognition',
}


def settings(app_config) -> dict:
    if not isinstance(app_config, dict):
        return {}
    value = app_config.get('remote_stream')
    return value if isinstance(value, dict) else {}


def enabled(app_config) -> bool:
    return bool(settings(app_config).get('enabled'))


def game_lang(app_config):
    value = settings(app_config).get('game_lang')
    return value if isinstance(value, str) and value else None


def use_cloud_recognition(app_config) -> bool:
    current = settings(app_config)
    return bool(current.get('enabled')) and bool(current.get('cloud_recognition', True))


def load(folder: str = 'configs') -> dict:
    """Read the persisted settings without creating the file."""
    data = read_json_file(get_relative_path(folder, f'{CONFIG_NAME}.json'))
    if not isinstance(data, dict):
        data = {}
    result = dict(REMOTE_STREAM_DEFAULTS)
    for option, key in _OPTION_TO_KEY.items():
        if option in data:
            result[key] = data[option]
    # Also accept internal keys, which keeps direct app-config tests simple.
    result.update({key: value for key, value in data.items() if key in result})
    return result


def apply_to_windows(app_config, current: dict = None) -> dict:
    """Expose the stream client as the PC game window before DeviceManager starts.

    ``start_exe`` is disabled because the game is already running on the stream
    host; starting this machine's game launcher would be wrong.
    """
    current = dict(REMOTE_STREAM_DEFAULTS, **(current or settings(app_config)))
    app_config['remote_stream'] = current
    if not current.get('enabled'):
        return current

    windows = app_config.setdefault('windows', {})
    exe = str(current.get('exe') or '').strip()
    windows['exe'] = [exe] if exe else []

    for key in ('hwnd_class', 'title'):
        value = str(current.get(key) or '').strip()
        if value:
            windows[key] = value
        else:
            windows.pop(key, None)

    interaction = str(current.get('interaction') or 'PyDirect').strip() or 'PyDirect'
    # Never keep the fake-activation PostMessage interaction in stream mode.
    windows['interaction'] = [interaction]
    windows['start_exe'] = False
    windows['launch_arguments'] = lambda: ''
    return current


def task_is_streamed(task) -> bool:
    """Whether a task receives video frames from a stream (browser or LAN client).

    This lives on the module, not only on BaseWWTask, so partial test doubles and
    autospec instances keep their old PC behavior unless they provide a stream config.
    """
    try:
        if task.is_browser():
            return True
    except Exception:
        pass
    try:
        return enabled(task.executor.config)
    except Exception:
        return False


def task_use_cloud_recognition(task) -> bool:
    """Whether a task should use the compressed-video recognition paths."""
    try:
        if task.is_browser():
            return True
    except Exception:
        pass
    try:
        return use_cloud_recognition(task.executor.config)
    except Exception:
        return False