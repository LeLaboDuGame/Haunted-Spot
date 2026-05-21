import json
import os

from src.config import SETTINGS_PATH


class Settings:
    def __init__(self, settings_path: str):
        self.settings_path = settings_path
        self.screen_size: tuple[int, int] = None
        self.fullscreen: bool = None
        self.key_binds: dict[str, str] = None
        self.default_pseudo: str = None

    def load_settings(self):
        if os.path.exists(self.settings_path):
            with open(self.settings_path, "r") as f:
                settings = json.load(f)
                self.screen_size = settings["screen_size"]
                self.fullscreen = settings["fullscreen"]
                self.key_binds = settings["key_binds"]
                self.default_pseudo = settings["default_pseudo"]
                f.close()
        else:
            print("Settings file not found.\nCreating a new one...")
            with open(self.settings_path, "w") as f:
                keys = {"up": "z", "right": "d", "down": "s", "left": "q",
                        "interact": "e", "dash": "left shift", "resurrect": "r"}
                json.dump(
                    {"screen_size": (1920, 1080), "fullscreen": False,
                     "key_binds": keys, "default_pseudo": "Player"},
                    f)
                f.close()
            self.load_settings()  # Reload the settings after creating a new one

    def save_settings(self):
        with open(self.settings_path, "w") as f:
            json.dump(
                {"screen_size": self.screen_size, "fullscreen": self.fullscreen,
                 "key_binds": self.key_binds, "default_pseudo": self.default_pseudo}, f)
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
              f"- Default pseudo: {self.default_pseudo}\n")


SETTINGS: Settings = Settings(SETTINGS_PATH)
SETTINGS.load_settings()
