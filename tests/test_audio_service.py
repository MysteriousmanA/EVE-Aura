from __future__ import annotations

import types
import unittest
from unittest import mock

from eve_aura.services.audio import AudioService


class _Sound:
    def __init__(self) -> None:
        self.play_count = 0

    def play(self) -> None:
        self.play_count += 1


class _Mixer:
    def __init__(self, initialized=False, events=None) -> None:
        self.initialized = initialized
        self.events = events if events is not None else []
        self.init_count = 0
        self.quit_count = 0
        self.sounds: list[_Sound] = []

    def get_init(self):
        return (22050, -16, 1) if self.initialized else None

    def init(self, **_kwargs) -> None:
        self.events.append("mixer.init")
        self.init_count += 1
        self.initialized = True

    def quit(self) -> None:
        self.events.append("mixer.quit")
        self.quit_count += 1
        self.initialized = False

    def Sound(self, **_kwargs):
        sound = _Sound()
        self.sounds.append(sound)
        return sound


def _pygame(mixer: _Mixer):
    return types.SimpleNamespace(
        mixer=mixer,
        time=types.SimpleNamespace(wait=lambda _milliseconds: None),
    )


class AudioServiceTests(unittest.TestCase):
    def test_initialize_reuses_an_existing_mixer_without_resetting_it(self) -> None:
        mixer = _Mixer(initialized=True)
        with mock.patch.dict("sys.modules", {"pygame": _pygame(mixer)}):
            service = AudioService()
            self.assertTrue(service.initialize())

        self.assertEqual(mixer.init_count, 0)
        self.assertEqual(mixer.quit_count, 0)
        self.assertTrue(service.is_initialized)

    def test_play_beep_uses_the_shared_mixer(self) -> None:
        mixer = _Mixer()
        with mock.patch.dict("sys.modules", {"pygame": _pygame(mixer)}):
            service = AudioService()
            self.assertTrue(service.play_beep(800, 0.3, 0.4))

        self.assertEqual(mixer.init_count, 1)
        self.assertEqual(len(mixer.sounds), 1)
        self.assertEqual(mixer.sounds[0].play_count, 1)

    def test_async_beep_submits_a_zero_argument_task(self) -> None:
        submitted = []
        pool = types.SimpleNamespace(
            submit=lambda name, fn: submitted.append((name, fn))
        )
        service = AudioService()
        service.play_beep = mock.Mock(return_value=True)

        with mock.patch("eve_aura.services.audio._get_audio_pool", return_value=pool):
            service.play_beep_async("region-1", 900, 0.2, 0.5)

        self.assertEqual(submitted[0][0], "region-1")
        submitted[0][1]()
        service.play_beep.assert_called_once_with(900, 0.2, 0.5)

    def test_initialize_recovers_if_mixer_was_released_externally(self) -> None:
        mixer = _Mixer(initialized=False)
        service = AudioService()
        service._pygame = _pygame(mixer)
        service._initialized = True

        with mock.patch.dict("sys.modules", {"pygame": service._pygame}):
            self.assertTrue(service.initialize())

        self.assertEqual(mixer.init_count, 1)

    def test_shutdown_drains_audio_tasks_before_quitting_mixer(self) -> None:
        events: list[str] = []
        mixer = _Mixer(initialized=True, events=events)
        service = AudioService()
        service._pygame = _pygame(mixer)
        service._initialized = True

        with mock.patch(
            "eve_aura.services.audio.shutdown_audio_pool",
            side_effect=lambda **_kwargs: events.append("pool.shutdown") or True,
        ):
            service.shutdown()

        self.assertEqual(events, ["pool.shutdown", "mixer.quit"])


if __name__ == "__main__":
    unittest.main()
