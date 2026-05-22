import json
import os

from src.config import SETTINGS_PATH

DEFAULT_KEY_BINDS = {
    "up": "z",
    "right": "d",
    "down": "s",
    "left": "q",
    "interact": "e",
    "attack": "space",
    "revive": "r",
    "dash": "left shift",
}

DEFAULT_VOLUME_SETTINGS = {
    "master": 0.5,
    "sound_effects": 0.5,
    "music": 0.5,
}


class Settings:
    def __init__(self, settings_path: str):
        self.settings_path = settings_path
        self.screen_size: tuple[int, int] = None
        self.fullscreen: bool = None
        self.key_binds: dict[str, str] = None
        self.volume_settings: dict[str, float] = None
        self.default_pseudo: str = None

    def load_settings(self):
        if os.path.exists(self.settings_path):
            with open(self.settings_path, "r") as f:
                settings = json.load(f)
                self.screen_size = settings["screen_size"]
                self.fullscreen = settings["fullscreen"]
                self.key_binds = settings["key_binds"]
                for key_type, default_key in DEFAULT_KEY_BINDS.items():
                    self.key_binds.setdefault(key_type, default_key)
                # Add default audio sliders to old settings files that do not have them yet.
                self.volume_settings = settings.get("volume_settings", DEFAULT_VOLUME_SETTINGS.copy())
                for volume_type, default_value in DEFAULT_VOLUME_SETTINGS.items():
                    self.volume_settings.setdefault(volume_type, default_value)
                self.default_pseudo = settings["default_pseudo"]
                f.close()
        else:
            print("Settings file not found.\nCreating a new one...")
            with open(self.settings_path, "w") as f:
                keys = DEFAULT_KEY_BINDS.copy()
                volumes = DEFAULT_VOLUME_SETTINGS.copy()
                json.dump(
                    {"screen_size": (1920, 1080), "fullscreen": False,
                     "key_binds": keys, "volume_settings": volumes, "default_pseudo": "Player"},
                    f)
                f.close()
            self.load_settings()  # Reload the settings after creating a new one

    def set_volume(self, volume_type: str, value: float):
        # Slider values are stored from 0.0 to 1.0 so pygame can use them directly.
        if volume_type in DEFAULT_VOLUME_SETTINGS:
            self.volume_settings[volume_type] = max(0.0, min(1.0, value))

    def get_master_volume(self) -> float:
        return self.volume_settings.get("master", DEFAULT_VOLUME_SETTINGS["master"])

    def get_music_volume(self) -> float:
        # Master controls the final output level for all audio categories.
        return self.get_master_volume() * self.volume_settings.get("music", DEFAULT_VOLUME_SETTINGS["music"])

    def get_sound_effects_volume(self) -> float:
        # Sound effects are stored now so future SFX can use the same settings.
        return self.get_master_volume() * self.volume_settings.get("sound_effects",
                                                                  DEFAULT_VOLUME_SETTINGS["sound_effects"])

    def save_settings(self):
        with open(self.settings_path, "w") as f:
            json.dump(
                {"screen_size": self.screen_size, "fullscreen": self.fullscreen,
                 "key_binds": self.key_binds, "volume_settings": self.volume_settings,
                 "default_pseudo": self.default_pseudo}, f)
            f.close()
        print(f"Settings saved successfully.\n"
              f"Settings:\n"
              f"- Screen size: {self.screen_size}\n"
              f"- Fullscreen: {self.fullscreen}\n"
              f"- Key binds:\n"
              f"    Up: {self.key_binds['up']}\n"
              f"    Right: {self.key_binds['right']}\n"
              f"    Down: {self.key_binds['down']}\n"
              f"    Left: {self.key_binds['left']}\n"
              f"    Interact: {self.key_binds['interact']}\n"
              f"    Attack: {self.key_binds['attack']}\n"
              f"    Revive: {self.key_binds['revive']}\n"
              f"    Dash: {self.key_binds['dash']}\n"
              f"- Volume:\n"
              f"    Master: {int(self.volume_settings['master'] * 100)}%\n"
              f"    Sound Effects: {int(self.volume_settings['sound_effects'] * 100)}%\n"
              f"    Music: {int(self.volume_settings['music'] * 100)}%\n"
              f"- Default pseudo: {self.default_pseudo}\n")


SETTINGS: Settings = Settings(SETTINGS_PATH)
SETTINGS.load_settings()
