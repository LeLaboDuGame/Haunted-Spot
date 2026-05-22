import os

import pygame

from src.settings import SETTINGS


# Keep the music path absolute so it still works even if the game is started
# from a different working directory.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIC_PATH = os.path.join(PROJECT_ROOT, "assets", "music", "Music.mp3")
SOUNDS_PATH = os.path.join(PROJECT_ROOT, "assets", "sounds")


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
        # Stop any current music before switching from launcher to gameplay.
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        cls.current_mode = None

    @classmethod
    def start_game_music(cls):
        # Gameplay music loops forever while the game is running.
        if not cls._ensure_mixer():
            return

        # loops=-1 tells pygame to repeat the track continuously.
        cls._play(-1)
        cls.current_mode = "game"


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
        # Sounds are addressed by filename inside assets/sounds, for example Heal.mp3.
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
