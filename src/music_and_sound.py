import os
import random

import pygame
from pyreverb.reverb import ReverbManager

from src.settings import SETTINGS


# Keep the music path absolute so it still works  even if the game is started
# from a different working directory.
MUSIC_PATH = os.path.join("assets", "music", "Music.mp3")
SOUNDS_PATH = os.path.join("assets", "sounds")
AMBIENCE_EVENT_FOLDER = "ambience_event"
AMBIENCE_MIN_DELAY_MS = 120_000
AMBIENCE_MAX_DELAY_MS = 300_000
AMBIENCE_VOLUME_MULTIPLIER = 0.25
RAIN_SOUND_NAME = "ambience/Rain.mp3"
RAIN_LOOP_KEY = "gameplay_rain"
RAIN_VOLUME_MULTIPLIER = 0.06
FOOTSTEP_SOUND_NAME = "action/walk.mp3"
FOOTSTEP_DELAY_AFTER_SOUND_MS = 100
DASH_SOUND_NAME = "action/dash.mp3"
REVIVE_SOUND_NAME = "action/revive.mp3"
UI_BUTTON_SOUND_NAME = "action/button_ui.mp3"
VAMPIRE_ATTACK_VOICE_SOUND_NAME = "voices/vampire_marwan.mp3"
ANNIE_DAMAGE_VOICE_SOUND_NAME = "voices/annie_alice.mp3"
DANZO_DAMAGE_VOICE_SOUND_NAME = "voices/danzo_julien.mp3"
FELIX_DAMAGE_VOICE_SOUND_NAME = "voices/felix_adrien.mp3"
FIORA_DAMAGE_VOICE_SOUND_NAME = "voices/fiora_sarah.mp3"
GHOST_VOICE_SOUND_NAME = "voices/ghost_marin.mp3"
HUMANS_VICTORY_SOUND_NAME = "voices/humans_victory.mp3"
VAMPIRE_VICTORY_SOUND_NAME = "voices/vampire_victory.mp3"
HUMAN_DAMAGE_VOICE_SOUND_NAMES = {
    "annie": ANNIE_DAMAGE_VOICE_SOUND_NAME,
    "danzo": DANZO_DAMAGE_VOICE_SOUND_NAME,
    "felix": FELIX_DAMAGE_VOICE_SOUND_NAME,
    "fiora": FIORA_DAMAGE_VOICE_SOUND_NAME,
}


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
    loop_channels: dict[str, pygame.mixer.Channel] = {}
    loop_volume_multipliers: dict[str, float] = {}
    loop_sound_names: dict[str, str] = {}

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
        looped_sound_names = set(cls.loop_sound_names.values())
        for sound_name, sound in cls.sounds.items():
            if sound_name in looped_sound_names:
                continue
            sound.set_volume(SETTINGS.get_sound_effects_volume())
        for loop_key, channel in cls.loop_channels.items():
            multiplier = cls.loop_volume_multipliers.get(loop_key, 1.0)
            channel.set_volume(SETTINGS.get_sound_effects_volume() * multiplier)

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

    @classmethod
    def play_loop(cls, sound_name: str, loop_key: str | None = None,
                  volume_multiplier: float = 1.0) -> pygame.mixer.Channel | None:
        # Start a looped sound effect on its own channel so it can be stopped later.
        if not cls._ensure_mixer():
            return None

        loop_key = loop_key or sound_name
        cls.loop_volume_multipliers[loop_key] = volume_multiplier
        cls.loop_sound_names[loop_key] = sound_name
        channel = cls.loop_channels.get(loop_key)
        if channel is not None and channel.get_busy():
            channel.set_volume(SETTINGS.get_sound_effects_volume() * volume_multiplier)
            return channel

        sound = cls._load_sound(sound_name)
        if sound is None:
            return None

        sound.set_volume(1.0)
        channel = pygame.mixer.find_channel()
        if channel is None:
            cls._warn_once("no_free_channel", f"No free mixer channel for looped sound: {sound_name}")
            return None

        channel.set_volume(SETTINGS.get_sound_effects_volume() * volume_multiplier)
        channel.play(sound, loops=-1)
        cls.loop_channels[loop_key] = channel
        return channel

    @classmethod
    def stop_loop(cls, loop_key: str):
        channel = cls.loop_channels.pop(loop_key, None)
        cls.loop_volume_multipliers.pop(loop_key, None)
        cls.loop_sound_names.pop(loop_key, None)
        if channel is not None:
            channel.stop()

    @classmethod
    def stop_all_loops(cls):
        for channel in cls.loop_channels.values():
            channel.stop()
        cls.loop_channels.clear()
        cls.loop_volume_multipliers.clear()
        cls.loop_sound_names.clear()


class GameplaySoundManager:
    @staticmethod
    def play_sound_globally(sound_name: str | None):
        # Server-side helper: every connected client receives this gameplay sound.
        if sound_name is None or ReverbManager.REVERB_CONNECTION is None:
            return

        ReverbManager.REVERB_CONNECTION.send_to_all("play_sound_effect", sound_name)

    @staticmethod
    def play_loop_globally(sound_name: str | None, loop_key: str | None = None, volume_multiplier: float = 1.0):
        if sound_name is None or ReverbManager.REVERB_CONNECTION is None:
            return

        ReverbManager.REVERB_CONNECTION.send_to_all(
            "play_sound_loop",
            sound_name,
            loop_key or sound_name,
            volume_multiplier
        )

    @staticmethod
    def stop_loop_globally(loop_key: str):
        if ReverbManager.REVERB_CONNECTION is None:
            return

        ReverbManager.REVERB_CONNECTION.send_to_all("stop_sound_loop", loop_key)

    @staticmethod
    def play_sound_for_player(player, sound_name: str | None):
        # Server-side helper: only the owning client of this player receives this sound.
        if sound_name is None or ReverbManager.REVERB_CONNECTION is None:
            return

        player_membership = getattr(player, "belonging_membership", None)
        for client_socket in list(ReverbManager.REVERB_CONNECTION.clients.values()):
            try:
                if client_socket.getpeername()[1] == player_membership:
                    ReverbManager.REVERB_CONNECTION.send_to(client_socket, "play_sound_effect", sound_name)
                    return
            except OSError:
                continue

    @staticmethod
    def play_sound_in_room(source_player, sound_name: str | None, include_self: bool = False):
        # Server-side helper: clients hear the sound only if they can currently see the source room.
        if sound_name is None or ReverbManager.REVERB_CONNECTION is None:
            return

        audible_memberships = GameplaySoundManager._get_audible_memberships(source_player, include_self)
        if not audible_memberships:
            return

        for client_socket in list(ReverbManager.REVERB_CONNECTION.clients.values()):
            try:
                if client_socket.getpeername()[1] in audible_memberships:
                    ReverbManager.REVERB_CONNECTION.send_to(client_socket, "play_sound_effect", sound_name)
            except OSError:
                continue

    @staticmethod
    def play_loop_in_room(source_player, sound_name: str | None, loop_key: str | None = None,
                          volume_multiplier: float = 1.0, include_self: bool = False):
        if sound_name is None:
            return

        GameplaySoundManager._send_to_audible_memberships(
            source_player,
            "play_sound_loop",
            [sound_name, loop_key or sound_name, volume_multiplier],
            include_self
        )

    @staticmethod
    def stop_loop_in_room(source_player, loop_key: str, include_self: bool = False):
        GameplaySoundManager._send_to_audible_memberships(
            source_player,
            "stop_sound_loop",
            [loop_key],
            include_self
        )

    @staticmethod
    def _send_to_audible_memberships(source_player, event_name: str, event_args: list, include_self: bool = False):
        if ReverbManager.REVERB_CONNECTION is None:
            return

        audible_memberships = GameplaySoundManager._get_audible_memberships(source_player, include_self)
        if not audible_memberships:
            return

        for client_socket in list(ReverbManager.REVERB_CONNECTION.clients.values()):
            try:
                if client_socket.getpeername()[1] in audible_memberships:
                    ReverbManager.REVERB_CONNECTION.send_to(client_socket, event_name, *event_args)
            except OSError:
                continue

    @staticmethod
    def _get_audible_memberships(source_player, include_self: bool = False) -> set[int]:
        own_membership = getattr(source_player, "belonging_membership", None)
        current_room_key = getattr(source_player, "current_room_key", None)
        if current_room_key is None:
            return set()

        own_room = tuple(current_room_key.value)
        audible_memberships = set()
        if include_self and own_membership is not None:
            audible_memberships.add(own_membership)

        for player in ReverbManager.REVERB_OBJECTS.values():
            if player == "DESTROYED" or player is source_player:
                continue
            if getattr(player, "belonging_membership", None) == own_membership:
                continue
            visible_room_keys = getattr(player, "visible_room_keys", None)
            if visible_room_keys is None:
                continue
            visible_rooms = [tuple(room) for room in visible_room_keys.value if room is not None]
            if own_room in visible_rooms:
                audible_memberships.add(player.belonging_membership)

        return audible_memberships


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
        SoundManager.stop_loop(RAIN_LOOP_KEY)
        cls.next_play_at = 0
        cls.last_sound_name = None
        cls.rain_channel = None

    @classmethod
    def apply_volume(cls):
        # Keep rain at a fixed low channel volume relative to the sound-effects slider.
        if cls.rain_channel is not None:
            cls.rain_channel.set_volume(SETTINGS.get_sound_effects_volume() * RAIN_VOLUME_MULTIPLIER)

    @classmethod
    def start_rain(cls):
        # Rain is a continuous low-volume ambience bed during gameplay only.
        cls.rain_channel = SoundManager.play_loop(RAIN_SOUND_NAME, RAIN_LOOP_KEY, RAIN_VOLUME_MULTIPLIER)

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
