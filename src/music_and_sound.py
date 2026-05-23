import os
import random

import pygame

from src.settings import SETTINGS


# Keep the music path absolute so it still works even if the game is started
# from a different working directory.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIC_PATH = os.path.join(PROJECT_ROOT, "assets", "music", "Music.mp3")
SOUNDS_PATH = os.path.join(PROJECT_ROOT, "assets", "sounds")
AMBIENCE_EVENT_FOLDER = "ambience_event"
AMBIENCE_MIN_DELAY_MS = 120_000
AMBIENCE_MAX_DELAY_MS = 300_000
AMBIENCE_VOLUME_MULTIPLIER = 0.25
RAIN_SOUND_NAME = "ambience/Rain.mp3"
RAIN_VOLUME_MULTIPLIER = 0.06
FOOTSTEP_SOUND_NAME = "action/walk.mp3"
FOOTSTEP_DELAY_AFTER_SOUND_MS = 100
DASH_SOUND_NAME = "action/dash.mp3"
REVIVE_SOUND_NAME = "action/revive.mp3"
UI_BUTTON_SOUND_NAME = "action/button_ui.mp3"


class MusicManager:
    # The mixer music channel is global in pygame, so this class stores which
    # part of the app currently owns it.
    current_mode: str | None = None

    # Avoid printing the same audio setup warning every frame.
    warned = False

    @classmethod
    def _ensure_mixer(cls) -> bool:
        # Do not initialize the mixer if the committed music file is missing.
        if not os.path.exists(MUSIC_PATH):
            cls._warn_once(f"Music file not found: {MUSIC_PATH}")
            return False

        try:
            # pygame.mixer can be initialized separately from pygame.init().
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as exc:
            # Audio can fail on machines without an available audio device.
            cls._warn_once(f"Music disabled: {exc}")
            return False

        return True

    @classmethod
    def _warn_once(cls, message: str):
        # Audio failures are non-fatal, but one clear log line helps debugging.
        if cls.warned:
            return
        print(message)
        cls.warned = True

    @classmethod
    def _play(cls, loops: int):
        # Reload before each play so launcher and game can reuse the same file.
        pygame.mixer.music.load(MUSIC_PATH)
        cls.apply_music_volume()
        pygame.mixer.music.play(loops)

    @classmethod
    def apply_music_volume(cls):
        # Apply master and music sliders to pygame's global music channel.
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(SETTINGS.get_music_volume())

    @classmethod
    def start_launcher_music(cls):
        # The launcher music loops forever and should survive menu switches.
        if not cls._ensure_mixer():
            return

        # If the launcher loop is already playing, keep it running without cuts.
        if cls.current_mode == "launcher" and pygame.mixer.music.get_busy():
            return

        # loops=-1 tells pygame to repeat the track continuously.
        cls._play(-1)
        cls.current_mode = "launcher"

    @classmethod
    def stop(cls):
        # Stop launcher music before switching to gameplay.
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        cls.current_mode = None


class SoundManager:
    # Cache loaded Sound objects so repeated effects do not reload files every time.
    sounds: dict[str, pygame.mixer.Sound] = {}
    warned_sounds: set[str] = set()

    @classmethod
    def _ensure_mixer(cls) -> bool:
        try:
            # Sound effects share the pygame mixer with music.
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as exc:
            cls._warn_once("mixer", f"Sound effects disabled: {exc}")
            return False

        return True

    @classmethod
    def _warn_once(cls, key: str, message: str):
        # Missing or invalid sounds should not crash gameplay, but one log helps debugging.
        if key in cls.warned_sounds:
            return
        print(message)
        cls.warned_sounds.add(key)

    @classmethod
    def _load_sound(cls, sound_name: str) -> pygame.mixer.Sound | None:
        # Sounds are addressed relative to assets/sounds, for example objects/Heal.mp3.
        if sound_name in cls.sounds:
            return cls.sounds[sound_name]

        sound_path = os.path.join(SOUNDS_PATH, sound_name)
        if not os.path.exists(sound_path):
            cls._warn_once(sound_name, f"Sound file not found: {sound_path}")
            return None

        try:
            sound = pygame.mixer.Sound(sound_path)
        except pygame.error as exc:
            cls._warn_once(sound_name, f"Could not load sound '{sound_name}': {exc}")
            return None

        sound.set_volume(SETTINGS.get_sound_effects_volume())
        cls.sounds[sound_name] = sound
        return sound

    @classmethod
    def apply_sound_effects_volume(cls):
        # Keep cached sound effects in sync with the Master and Sound Effects sliders.
        for sound in cls.sounds.values():
            sound.set_volume(SETTINGS.get_sound_effects_volume())

    @classmethod
    def play_sound_effect(cls, sound_name: str):
        # Play one short sound effect without interrupting the looping music channel.
        if not cls._ensure_mixer():
            return

        sound = cls._load_sound(sound_name)
        if sound is None:
            return

        sound.set_volume(SETTINGS.get_sound_effects_volume())
        sound.play()


class AmbienceManager:
    # Ambience events are short random sounds played in gameplay without overlapping each other.
    channel: pygame.mixer.Channel | None = None
    rain_channel: pygame.mixer.Channel | None = None
    next_play_at = 0
    sound_names: list[str] | None = None
    last_sound_name: str | None = None

    @classmethod
    def reset(cls):
        # Start each game session with a fresh random delay before the first ambience event.
        cls.next_play_at = pygame.time.get_ticks() + random.randint(AMBIENCE_MIN_DELAY_MS, AMBIENCE_MAX_DELAY_MS)
        cls.start_rain()

    @classmethod
    def stop(cls):
        # Prevent ambience sounds from continuing after leaving gameplay.
        if cls.channel is not None:
            cls.channel.stop()
        if cls.rain_channel is not None:
            cls.rain_channel.stop()
        cls.next_play_at = 0
        cls.last_sound_name = None
        cls.rain_channel = None

    @classmethod
    def apply_volume(cls):
        # Keep rain at a fixed low channel volume; do not multiply it twice through the Sound object.
        if cls.rain_channel is not None:
            rain_sound = SoundManager.sounds.get(RAIN_SOUND_NAME)
            if rain_sound is not None:
                rain_sound.set_volume(1.0)
            cls.rain_channel.set_volume(RAIN_VOLUME_MULTIPLIER)

    @classmethod
    def start_rain(cls):
        # Rain is a continuous low-volume ambience bed during gameplay only.
        if not SoundManager._ensure_mixer():
            return

        if cls.rain_channel is not None and cls.rain_channel.get_busy():
            cls.apply_volume()
            return

        rain_sound = SoundManager._load_sound(RAIN_SOUND_NAME)
        if rain_sound is None:
            return

        rain_sound.set_volume(1.0)
        cls.rain_channel = pygame.mixer.find_channel()
        if cls.rain_channel is not None:
            cls.rain_channel.set_volume(RAIN_VOLUME_MULTIPLIER)
            cls.rain_channel.play(rain_sound, loops=-1)

    @classmethod
    def _load_sound_names(cls) -> list[str]:
        # Cache the ambience filenames so the update loop does not scan the folder every frame.
        if cls.sound_names is not None:
            return cls.sound_names

        folder_path = os.path.join(SOUNDS_PATH, AMBIENCE_EVENT_FOLDER)
        if not os.path.isdir(folder_path):
            SoundManager._warn_once("ambience_folder", f"Ambience folder not found: {folder_path}")
            cls.sound_names = []
            return cls.sound_names

        cls.sound_names = [
            os.path.join(AMBIENCE_EVENT_FOLDER, filename).replace("\\", "/")
            for filename in os.listdir(folder_path)
            if filename.lower().endswith((".mp3", ".wav", ".ogg"))
        ]
        return cls.sound_names

    @classmethod
    def _choose_sound_name(cls, sound_names: list[str]) -> str:
        # Avoid repeating the exact same ambience event twice in a row when alternatives exist.
        choices = [sound_name for sound_name in sound_names if sound_name != cls.last_sound_name]
        if not choices:
            choices = sound_names
        return random.choice(choices)

    @classmethod
    def update(cls):
        # Ambience only runs during gameplay, so GameRenderer calls this once per frame.
        if not SoundManager._ensure_mixer():
            return

        cls.start_rain()

        if cls.channel is not None and cls.channel.get_busy():
            return

        now = pygame.time.get_ticks()
        if cls.next_play_at == 0:
            cls.reset()
            return

        if now < cls.next_play_at:
            return

        sound_names = cls._load_sound_names()
        if not sound_names:
            cls.reset()
            return

        sound_name = cls._choose_sound_name(sound_names)
        sound = SoundManager._load_sound(sound_name)
        if sound is None:
            cls.reset()
            return

        sound.set_volume(SETTINGS.get_sound_effects_volume() * AMBIENCE_VOLUME_MULTIPLIER)

        # find_channel chooses a free channel so ambience does not interrupt pickup/use sounds.
        cls.channel = pygame.mixer.find_channel()
        if cls.channel is not None:
            cls.channel.play(sound)
            cls.last_sound_name = sound_name

        cls.reset()


class FootstepManager:
    # Footsteps are local-only and wait until the previous walk sound has finished before delaying the next step.
    walk_channel: pygame.mixer.Channel | None = None
    next_walk_sound_at = 0

    @classmethod
    def reset(cls):
        # Full reset is only for entering/leaving gameplay, not for tiny gaps between movement keys.
        cls.walk_channel = None
        cls.next_walk_sound_at = 0

    @classmethod
    def update_walking(cls, is_walking: bool):
        now = pygame.time.get_ticks()

        if cls.walk_channel is not None and cls.walk_channel.get_busy():
            return

        if cls.walk_channel is not None:
            # The 0.10s interval starts after the previous footstep sound has fully finished.
            cls.walk_channel = None
            cls.next_walk_sound_at = now + FOOTSTEP_DELAY_AFTER_SOUND_MS
            return

        if not is_walking:
            # Keep next_walk_sound_at intact so rapid key switches cannot bypass the footstep interval.
            return

        if now < cls.next_walk_sound_at:
            return

        if not SoundManager._ensure_mixer():
            return

        walk_sound = SoundManager._load_sound(FOOTSTEP_SOUND_NAME)
        if walk_sound is None:
            return

        walk_sound.set_volume(SETTINGS.get_sound_effects_volume())
        cls.walk_channel = walk_sound.play()
