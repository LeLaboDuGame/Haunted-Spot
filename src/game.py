import os
import random
import socket
import time

import pygame
from colorama.ansi import Fore, Back, Style
from pygame import Vector2
from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import client_event_registry

from src.config import *
from src.entities.ghost import Ghost
from src.entities.human import Human

from src.entities.vampire import Vampire
from src.game_state import GAME_STATE
from src.music_and_sound import (
    AmbienceManager,
    HUMANS_VICTORY_SOUND_NAME,
    MusicManager,
    SoundManager,
    VAMPIRE_VICTORY_SOUND_NAME,
)
from src.items.items import ITEM_MANAGER
from src.items.saltcellar_item import SaltROItem
from src.room import ROOM_MANAGER, Room, load_room_manager
from src.settings import SETTINGS
from src.ui import UIButton, scale_surface_9_slice, UIText, UISlider, Menu, MenuManager
from src.utils.HUD import *
from src.utils.timer import Timer
from src.utils.sync_lock import install_ordered_client_sync
from typing import TYPE_CHECKING
from src.entities.player import Player


FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"
NOTICE_FONT_PATH = "assets/fonts/KiwiSoda.ttf"
PLAY_MENU_IMAGE_BTN_STYLE = ("white", (0, 0, 0, 0), "white", (0, 0, 0, 0), "white", (0, 0, 0, 0))
PLAY_MENU_BACK_BUTTON_SIZE = (250, 100)
PLAY_MENU_BACK_BUTTON_OFFSET = Vector2(650, 400)

game_over_result = "None"


def print_game(msg):
    print(f"{Back.LIGHTRED_EX + Fore.RED}[{Fore.RESET}GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


def clear_local_reverb_objects():
    """
    Drop objects left from a previous client-side game session.
    PyReverb keeps these in a static registry, so they otherwise survive
    when the launcher returns to the menu and starts another connection.
    """
    if ReverbManager.REVERB_SIDE != ReverbSide.CLIENT:
        return

    for ro in list(ReverbManager.REVERB_OBJECTS.values()):
        if ro != "DESTROYED":
            ro.is_alive = False
    ReverbManager.REVERB_OBJECTS.clear()
    GameRenderer.bottom_notices.clear()


class Camera:

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.x = 0
        self.y = 0
        self.blit_count = 0
        self.init_time = pygame.time.get_ticks()

    def follow(self, target_x, target_y):
        self.x = target_x - self.width // 2
        self.y = target_y - self.height // 2

    def world_to_screen(self, x, y):
        return x - self.x, y - self.y

    def draw(self, screen, surface, x, y):
        screen_pos = self.world_to_screen(x, y)
        screen.blit(surface, screen_pos)
        self.blit_count += 1

    def draw_rect(self, screen, color, rect):
        x, y = self.world_to_screen(rect.x, rect.y)
        pygame.draw.rect(screen, color, (x, y, rect.width, rect.height))

    def get_mean_blit_count(self) -> float:
        """
        Get the mean blit count per second
        :return: The mean blit count per second
        """
        current_time = pygame.time.get_ticks()
        return self.blit_count / (current_time - self.init_time)


class InGamePauseRootMenu(Menu):
    def __init__(self, manager: MenuManager, pause_menu):
        super().__init__(manager)
        self.pause_menu = pause_menu
        rect = self.pause_menu.rect
        center_x = rect.centerx
        start_y = rect.centery - 40
        pause_button_size = (350, 60)

        self.title_text = UIText("Pause", FONT_PATH, 50, (center_x, rect.centery - 210),
                                 anchor="center", align="center")
        self.btn_groups = pygame.sprite.Group(
            self.pause_menu.make_text_button((center_x, start_y - 70), pause_button_size,
                                             "Back to Game", self.pause_menu.close_pause),
            self.pause_menu.make_text_button((center_x, start_y + 15), pause_button_size,
                                             "Options", self.pause_menu.open_options),
            self.pause_menu.make_text_button((center_x, start_y + 100), pause_button_size,
                                             "Disconnect", self.pause_menu.open_disconnect_confirmation)
        )

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.pause_menu.close_pause()
            return
        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        self.title_text.draw(screen)
        self.btn_groups.draw(screen)


class InGameOptionsMenu(Menu):
    def __init__(self, manager: MenuManager, pause_menu):
        super().__init__(manager)
        self.pause_menu = pause_menu
        self.lesson_for_key = False
        self.key_type_to_set = ""
        self.key_bind_buttons: dict[str, UIButton] = {}
        self.btn_groups = pygame.sprite.Group()
        self._build_buttons()

    def _build_buttons(self):
        rect = self.pause_menu.rect
        center_x = rect.centerx
        options_start_y = rect.centery - 220
        col_offset = 180
        row_gap = 62

        self.music_and_sound_btn = self.pause_menu.make_text_button(
            (center_x, options_start_y), (380, 60),
            "Music and Sounds", self.pause_menu.open_audio_options
        )
        self.screen_size_btn = self.pause_menu.make_text_button(
            (center_x, options_start_y + 70), (300, 60),
            self.pause_menu.get_screen_size_label(), self.on_screen_size_btn
        )
        self.fullscreen_btn = self.pause_menu.make_text_button(
            (center_x, options_start_y + 140), (350, 60),
            self.pause_menu.get_fullscreen_label(), self.on_fullscreen_btn
        )
        self.key_bind_buttons = {
            "up": self.pause_menu.make_text_button((center_x - col_offset, options_start_y + 210), (250, 60),
                                                   self.pause_menu.get_key_label("up"), self.on_key_set_btn, ["up"]),
            "down": self.pause_menu.make_text_button((center_x + col_offset, options_start_y + 210), (250, 60),
                                                     self.pause_menu.get_key_label("down"), self.on_key_set_btn,
                                                     ["down"]),
            "left": self.pause_menu.make_text_button(
                (center_x - col_offset, options_start_y + 210 + row_gap), (250, 60),
                self.pause_menu.get_key_label("left"), self.on_key_set_btn, ["left"]
            ),
            "right": self.pause_menu.make_text_button(
                (center_x + col_offset, options_start_y + 210 + row_gap), (250, 60),
                self.pause_menu.get_key_label("right"), self.on_key_set_btn, ["right"]
            ),
            "interact": self.pause_menu.make_text_button(
                (center_x - col_offset, options_start_y + 210 + row_gap * 2), (280, 60),
                self.pause_menu.get_key_label("interact"), self.on_key_set_btn, ["interact"]
            ),
            "attack": self.pause_menu.make_text_button(
                (center_x + col_offset, options_start_y + 210 + row_gap * 2), (280, 60),
                self.pause_menu.get_key_label("attack"), self.on_key_set_btn, ["attack"]
            ),
            "revive": self.pause_menu.make_text_button(
                (center_x - col_offset, options_start_y + 210 + row_gap * 3), (280, 60),
                self.pause_menu.get_key_label("revive"), self.on_key_set_btn, ["revive"]
            ),
            "dash": self.pause_menu.make_text_button(
                (center_x + col_offset, options_start_y + 210 + row_gap * 3), (280, 60),
                self.pause_menu.get_key_label("dash"), self.on_key_set_btn, ["dash"]
            ),
        }
        self.options_back_btn = self.pause_menu.build_back_button(self.pause_menu.rect, self.manager.quit_menu)
        self.btn_groups.add(
            self.music_and_sound_btn, self.screen_size_btn, self.fullscreen_btn,
            *self.key_bind_buttons.values(), self.options_back_btn
        )

    def on_opening(self):
        self.lesson_for_key = False
        self.screen_size_btn.text.set_text(self.pause_menu.get_screen_size_label())
        self.fullscreen_btn.text.set_text(self.pause_menu.get_fullscreen_label())
        for key_type, button in self.key_bind_buttons.items():
            button.text.set_text(self.pause_menu.get_key_label(key_type))

    def on_quitting(self):
        self.lesson_for_key = False
        SETTINGS.save_settings()

    def on_screen_size_btn(self):
        self.pause_menu.screen_size_index = (self.pause_menu.screen_size_index + 1) % len(self.pause_menu.screen_sizes)
        SETTINGS.screen_size = self.pause_menu.screen_sizes[self.pause_menu.screen_size_index]
        self.screen_size_btn.text.set_text(self.pause_menu.get_screen_size_label())

    def on_key_set_btn(self, key_type):
        self.key_type_to_set = key_type
        self.lesson_for_key = True

    def on_fullscreen_btn(self):
        SETTINGS.fullscreen = not SETTINGS.fullscreen
        self.fullscreen_btn.text.set_text(self.pause_menu.get_fullscreen_label())

    def handle_event(self, event):
        if self.lesson_for_key and event.type == pygame.KEYDOWN:
            key_name = pygame.key.name(event.key)
            SETTINGS.key_binds[self.key_type_to_set] = key_name
            key_label = self.pause_menu.get_key_label(self.key_type_to_set)
            self.key_bind_buttons[self.key_type_to_set].text.set_text(key_label)
            self.lesson_for_key = False
            return

        super().handle_event(event)
        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        self.btn_groups.draw(screen)


class InGameAudioMenu(Menu):
    def __init__(self, manager: MenuManager, pause_menu):
        super().__init__(manager)
        self.pause_menu = pause_menu
        rect = self.pause_menu.rect
        center_x = rect.centerx

        self.slider_groups = pygame.sprite.Group(
            UISlider((center_x, rect.centery - 120), (560, 90), "Master Volume",
                     SETTINGS.volume_settings["master"], FONT_PATH, 36,
                     self.on_volume_slider_changed, ["master"]),
            UISlider((center_x, rect.centery), (560, 90), "Sound Effects",
                     SETTINGS.volume_settings["sound_effects"], FONT_PATH, 36,
                     self.on_volume_slider_changed, ["sound_effects"]),
            UISlider((center_x, rect.centery + 120), (560, 90), "Music",
                     SETTINGS.volume_settings["music"], FONT_PATH, 36,
                     self.on_volume_slider_changed, ["music"])
        )
        self.btn_groups = pygame.sprite.Group(
            self.pause_menu.build_back_button(rect, self.manager.quit_menu)
        )

    def on_quitting(self):
        SETTINGS.save_settings()

    def on_volume_slider_changed(self, value: float, volume_type: str):
        SETTINGS.set_volume(volume_type, value)
        MusicManager.apply_music_volume()
        SoundManager.apply_sound_effects_volume()
        AmbienceManager.apply_volume()

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.quit_menu()
            return
        self.slider_groups.update(event)
        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        self.slider_groups.draw(screen)
        self.btn_groups.draw(screen)


class InGameDisconnectConfirmationMenu(Menu):
    def __init__(self, manager: MenuManager, pause_menu):
        super().__init__(manager)
        self.pause_menu = pause_menu
        rect = self.pause_menu.rect
        center_x = rect.centerx
        start_y = rect.centery - 40

        confirm_lines = [
            "Exiting the game will end the session for all players.",
            "Are you sure you want to continue ?"
        ]
        self.confirm_text_lines = [
            UIText(line, FONT_PATH, 38, (center_x, rect.centery - 155 + i * 58),
                   anchor="center", align="center")
            for i, line in enumerate(confirm_lines)
        ]
        confirm_button_size = (160, 60)
        self.btn_groups = pygame.sprite.Group(
            self.pause_menu.make_text_button((center_x - 95, start_y + 130), confirm_button_size,
                                             "Yes", self.pause_menu.disconnect),
            self.pause_menu.make_text_button((center_x + 95, start_y + 130), confirm_button_size,
                                             "No", self.manager.quit_menu)
        )

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        for line_text in self.confirm_text_lines:
            line_text.draw(screen)
        self.btn_groups.draw(screen)


class InGamePauseMenu:
    MENU_PAUSE = "pause"
    MENU_OPTIONS = "options"
    MENU_AUDIO = "audio"
    MENU_DISCONNECT_CONFIRMATION = "disconnect_confirmation"

    def __init__(self, renderer):
        self.renderer = renderer
        self.rect = renderer.screen.get_rect()
        self.options_ui_font_size = 44
        self.blank_button_image = pygame.image.load("assets/textures/play_menu_buttons/blank.bt.png").convert_alpha()
        self.back_button_source_image = pygame.image.load(
            "assets/textures/play_menu_buttons/back_bt.png").convert_alpha()
        self.screen_sizes = [[3840, 2160], [1920, 1080], [1280, 720], [1024, 768], [800, 600], [640, 480]]
        self.screen_size_index = self._get_screen_size_index()
        self._button_style_cache: dict[tuple[int, int], tuple] = {}
        self.menu_manager = MenuManager()
        self._build_menus()

    def _build_menus(self):
        self.menu_manager.add_menu(self.MENU_PAUSE, InGamePauseRootMenu(self.menu_manager, self))
        self.menu_manager.add_menu(self.MENU_OPTIONS, InGameOptionsMenu(self.menu_manager, self))
        self.menu_manager.add_menu(self.MENU_AUDIO, InGameAudioMenu(self.menu_manager, self))
        self.menu_manager.add_menu(
            self.MENU_DISCONNECT_CONFIRMATION,
            InGameDisconnectConfirmationMenu(self.menu_manager, self)
        )
        self.menu_manager.set_default(self.MENU_PAUSE)
        self._set_menu_stack(self.MENU_PAUSE)

    def _set_menu_stack(self, name: str):
        self.menu_manager.open_menus = [name]
        self.menu_manager.set_menu(name, append=False)

    def _get_screen_size_index(self):
        try:
            return self.screen_sizes.index(list(SETTINGS.screen_size))
        except ValueError:
            return 0

    def get_screen_size_label(self):
        return "x".join(map(str, SETTINGS.screen_size))

    def get_fullscreen_label(self):
        return f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}"

    def get_key_label(self, key_type: str):
        return f"{key_type.capitalize()}: {SETTINGS.key_binds[key_type].upper()}"

    def build_option_button_style(self, width: int, height: int):
        cache_key = (width, height)
        if cache_key in self._button_style_cache:
            return self._button_style_cache[cache_key]

        default_surface = scale_surface_9_slice(self.blank_button_image, (width, height))
        hover_surface = default_surface.copy()
        click_surface = default_surface.copy()
        hover_surface.fill((24, 36, 58, 40), special_flags=pygame.BLEND_RGBA_ADD)
        click_surface.fill((0, 0, 0, 55), special_flags=pygame.BLEND_RGBA_SUB)
        style = ("white", default_surface, "white", hover_surface, "white", click_surface)
        self._button_style_cache[cache_key] = style
        return style

    def make_text_button(self, pos, size, label: str, callback, callback_args=None):
        return UIButton(
            pos, size, label, FONT_PATH, self.options_ui_font_size,
            *self.build_option_button_style(*size),
            callback_pressed=callback,
            callback_args=callback_args,
            text_align="center"
        )

    def build_back_button(self, rect: pygame.Rect, callback_pressed):
        size = PLAY_MENU_BACK_BUTTON_SIZE
        image = pygame.transform.smoothscale(self.back_button_source_image, size).convert_alpha()
        half_width = size[0] // 2
        half_height = size[1] // 2
        margin = 24
        desired_pos = Vector2(rect.center) + PLAY_MENU_BACK_BUTTON_OFFSET
        visible_pos = Vector2(
            min(max(desired_pos.x, rect.left + half_width + margin), rect.right - half_width - margin),
            min(max(desired_pos.y, rect.top + half_height + margin), rect.bottom - half_height - margin),
        )
        return UIButton(
            visible_pos,
            size,
            image,
            callback_pressed=callback_pressed,
            *PLAY_MENU_IMAGE_BTN_STYLE
        )

    def enter_pause(self):
        self._set_menu_stack(self.MENU_PAUSE)

    def close_pause(self):
        current_menu = self.menu_manager.current_menu
        if current_menu and self.menu_manager.current_name in (self.MENU_OPTIONS, self.MENU_AUDIO):
            current_menu.on_quitting()
        self._set_menu_stack(self.MENU_PAUSE)
        GAME_STATE.paused = False

    def disconnect(self):
        GAME_STATE.paused = False
        if ReverbManager.REVERB_CONNECTION:
            # Any player can request a full session close; the server notifies every connected client.
            ReverbManager.REVERB_CONNECTION.send("close_the_game")
        GameRenderer.session_closed = True
        GameRenderer.return_to_main_menu = True
        GameRenderer.running = False

    def open_options(self):
        self.menu_manager.set_menu(self.MENU_OPTIONS)

    def open_audio_options(self):
        self.menu_manager.set_menu(self.MENU_AUDIO)

    def open_disconnect_confirmation(self):
        self.menu_manager.set_menu(self.MENU_DISCONNECT_CONFIRMATION)

    def handle_event(self, event):
        self.menu_manager.handle_event(event)

    def update(self):
        self.menu_manager.update()

    def _draw_background(self, surface: pygame.Surface):
        width, height = surface.get_size()
        # Rebuild the blur from the current frame so remote players keep moving behind the menu.
        source = surface.copy()
        blur_size = (max(1, width // 14), max(1, height // 14))
        blurred = pygame.transform.smoothscale(source, blur_size)
        blurred = pygame.transform.smoothscale(blurred, (width, height)).convert_alpha()
        overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 115))
        blurred.blit(overlay, (0, 0))
        surface.blit(blurred, (0, 0))

    def draw(self, surface: pygame.Surface):
        self._draw_background(surface)
        self.menu_manager.draw(surface)


class GameRenderer:
    """
    This class will handle the core of the game.
    """
    running = True
    return_to_main_menu = False
    main_menu_error = ""
    session_closed = False
    bottom_notices = []

    def __init__(self):
        load_room_manager()

        os.environ['SDL_VIDEO_CENTERED'] = '1'  # Center the window
        self.screen = pygame.display.set_mode(SETTINGS.screen_size,
                                              pygame.RESIZABLE | pygame.FULLSCREEN if SETTINGS.fullscreen else 0)
        self.camera = Camera(*SETTINGS.screen_size)
        pygame.display.set_caption(f"Haunted Spot: {'Host' if ReverbManager.IS_HOST else 'Client'}")
        self.clock = pygame.time.Clock()
        self.pause_menu = InGamePauseMenu(self)

        # --- HUD for game ---
        self.health_hud = HealthHUD()
        self.pause_menu = InGamePauseMenu(self)
        self.item_slot_image: pygame.Surface = pygame.image.load("assets/textures/ui/item_slot.png").convert_alpha()

        self.item_name_text: UIText = UIText(
            "",
            NOTICE_FONT_PATH,
            20,
            (5, pygame.display.get_surface().get_height() - 60),
            color="white",
            align="center",
            anchor="bottomleft"
        )
        self.timer_text: UIText = UIText("", FONT_PATH, 40,
                                         (pygame.display.get_surface().get_width() // 2, 0),
                                         color="white",
                                         align="center",
                                         anchor="midtop")

        self.game_timer: Timer = Timer()
        self.ghost_alert_hud = GhostAlertHUD()
        self.dash_hud = DashHUD()
        self.ghost_vision_hud = GhostVisionHUD()
        self.blood_effect_hud = BloodEffectHUD()
        self.ice_effect_hud = IceEffectHUD()
        self.human_last_stand_hud = HumanLastStandEffectHUD()
        self.vampire_last_stand_hud = VampireLastStandEffectHUD()

        self.screen_shake_hud = ScreenShakeHUD()
        self._last_stand_shake_triggered = False


    @classmethod
    def add_bottom_notice(cls, message: str, duration_ms: int = 3500):
        cls.bottom_notices.append({
            "message": str(message),
            "expires_at": pygame.time.get_ticks() + duration_ms,
        })
        cls.bottom_notices = cls.bottom_notices[-3:]

    def events(self):
        """
        This will check for events happening and handle them.
            For example, if we Quit the game, it quits the game
        """
        for events in pygame.event.get():
            if events.type == pygame.QUIT:
                if ReverbManager.REVERB_CONNECTION:
                    # Closing the game window during gameplay is treated like Disconnect.
                    ReverbManager.REVERB_CONNECTION.send("close_the_game")
                GameRenderer.session_closed = True
                GameRenderer.return_to_main_menu = True
                GameRenderer.running = False
            elif events.type == pygame.KEYDOWN and events.key == pygame.K_ESCAPE:
                if GAME_STATE.paused:
                    self.pause_menu.handle_event(events)
                else:
                    self.pause_menu.enter_pause()
                    GAME_STATE.paused = True
            elif GAME_STATE.paused:
                self.pause_menu.handle_event(events)

    def update(self):
        """
        This will update the game by calling the update function
            of each sprite in the game.
        """
        # Gameplay has no background music; ambience events play randomly one at a time.
        AmbienceManager.update()
        if GAME_STATE.paused:
            self.pause_menu.update()
        # TilesManager.ALL_SPRITES_GROUP.update()

    def draw(self):
        self.screen.fill("black")
        local_player: Player = None
        if local_player is None:
            for p in ReverbManager.get_all_ro_by_type(Player):
                try:
                    if p.is_alive and p.is_owner():
                        local_player = p
                except:
                    pass

        if local_player:
            self.camera.follow(local_player.rect.x, local_player.rect.y)

            # --- World Rendering with Screen Shake support ---
            self.screen_shake_hud.update()
            ox, oy = self.screen_shake_hud.offset

            # only create temporary surface if shaking is actually happening
            if ox == 0 and oy == 0:
                draw_surface = self.screen
            else:
                draw_surface = pygame.Surface(self.screen.get_size())
                draw_surface.fill("black")

            # Draw visible rooms of the local player
            visible_rooms = local_player.visible_room_keys.value
            for room_key_list in visible_rooms:
                if room_key_list:
                    room_key = tuple(room_key_list)
                    room = ROOM_MANAGER.rooms.get(room_key)
                    if room:
                        self.camera.draw(draw_surface, room.scaled_surface, *room.position)
                        ITEM_MANAGER.draw_room_items(room_key, draw_surface, self.camera)

            # DRAW PLAYERS (only those in visible rooms)
            for p in ReverbManager.get_all_ro_by_type(Player):
                if p.current_room_key.value in visible_rooms:
                    if p.is_visible.value:
                        self.camera.draw(draw_surface, p.image, *p.rect.topleft)

                    # Special handling for Vampire attack visual
                    if isinstance(p, Vampire) and p.attack_image is not None:
                        attack_x = p.rect.centerx - p.attack_image.get_width() // 2
                        attack_y = p.rect.centery - p.attack_image.get_height() // 2
                        self.camera.draw(draw_surface, p.attack_image, attack_x, attack_y)

            # DRAW GHOSTS
            for g in ReverbManager.get_all_ro_by_type(Ghost):
                if not g.is_active.value:
                    continue

                if tuple(g.current_room_key.value) in [tuple(r) for r in visible_rooms]:
                    g.client_update()
                    self.camera.draw(draw_surface, g.image, *g.rect.topleft)

            # --- Last Stand Triggering ---
            if local_player.last_stand_starting.value:
                if not self._last_stand_shake_triggered:
                    self.screen_shake_hud.trigger(duration=2.0, intensity=12)
                    self._last_stand_shake_triggered = True
            else:
                self._last_stand_shake_triggered = False

            # Blit world to screen if we used a temporary surface for shaking
            if ox != 0 or oy != 0:
                self.screen.blit(draw_surface, (ox, oy))

            # --- Draw the HUD ---
            # Draw the HUD for all Humans
            if isinstance(local_player, Human):
                self.health_hud.update()
                self.health_hud.draw(self.screen)

                self.blood_effect_hud.update(local_player)  # checks for hp loss
                self.blood_effect_hud.draw(self.screen)  # draws overlay if active

                self.ice_effect_hud.update(local_player)
                self.ice_effect_hud.draw(self.screen)

                self.human_last_stand_hud.update(local_player)
                self.human_last_stand_hud.draw(self.screen)

            pos = (0, pygame.display.get_surface().get_height() - 60)
            self.screen.blit(self.item_slot_image, pos)

            # Draw the item held by the local_player if one is held
            if local_player.held_item_image:
                pos = (10, pygame.display.get_surface().get_height() - 50)
                self.screen.blit(local_player.held_item_image, pos)

                # Draw the item name text
                self.item_name_text.set_text(local_player.held_item_name.value)
                self.item_name_text.draw(self.screen)
            time = self.game_timer.get_elapsed_time()
            sec = int(time % 60)
            min = int(time // 60)
            self.timer_text.set_text(f"{min}:{sec}/{GAME_LENGTH // 60}:{GAME_LENGTH % 60}")
            self.timer_text.draw(self.screen)

            # Draw the reveal of the ghost for the Vampire or last stand is activated
            if isinstance(local_player, Vampire) or local_player.last_stand_reveal_active.value:
                self.ghost_alert_hud.draw(self.screen, local_player, self.camera)

            if isinstance(local_player, Vampire):
                self.vampire_last_stand_hud.update(local_player)
                self.vampire_last_stand_hud.draw(self.screen)

            self.dash_hud.draw(self.screen, local_player, self.camera)
            self.ghost_vision_hud.draw(self.screen, self.camera, local_player)


        elif len(ReverbManager.get_all_ro_by_type(Player)) != 0:
            print_game("DIDN'T FIND LOCAL PLAYER!")

        if GAME_STATE.paused:
            self.pause_menu.draw(self.screen)

        self._draw_bottom_notices()

        pygame.display.update()

        self.clock.tick(FPS)

    def _draw_bottom_notices(self):
        now = pygame.time.get_ticks()
        GameRenderer.bottom_notices = [
            notice for notice in GameRenderer.bottom_notices
            if notice["expires_at"] > now
        ]

        if not GameRenderer.bottom_notices:
            return

        rect = self.screen.get_rect()
        box_width = min(520, rect.width - 48)
        box_height = 48
        gap = 8
        bottom_offset = 28

        for index, notice in enumerate(reversed(GameRenderer.bottom_notices)):
            box_rect = pygame.Rect(0, 0, box_width, box_height)
            box_rect.midbottom = (
                rect.centerx,
                rect.bottom - bottom_offset - index * (box_height + gap)
            )
            pygame.draw.rect(self.screen, (10, 18, 34, 230), box_rect, border_radius=10)
            pygame.draw.rect(self.screen, (150, 165, 188), box_rect, width=2, border_radius=10)

            notice_text = UIText(
                notice["message"],
                NOTICE_FONT_PATH,
                22,
                box_rect.center,
                color=(220, 230, 245),
                max_width=box_rect.width - 32,
                align="center",
                anchor="center"
            )
            notice_text.draw(self.screen)

    def main(self):
        """
        Game loop - Calling all functions to run the game
        """
        ReverbManager.REVERB_CONNECTION.send("game_ready")  # Send game-ready event to the server
        self.game_timer.reset_time()
        while GameRenderer.running:
            self.events()
            self.update()
            self.draw()
            # print(f"Blit/sec: {self.camera.get_mean_blit_count()}") # Debug blit/sec
        self.running = False

    def game_over(self, who_win: str):
        """
        This will make a player leave the game after losing
            and will show a game over the screen
        """

        self.screen.fill("black")
        text = UIText(
            "The winner is: ",
            NOTICE_FONT_PATH,
            40,
            self.screen.get_rect().center - Vector2(0, 100),
            color=(220, 230, 245),
            align="center",
            anchor="center"
        )

        text_winner = UIText(
            who_win,
            NOTICE_FONT_PATH,
            50,
            self.screen.get_rect().center + Vector2(0, 100),
            color=(220, 230, 245),
            align="center",
            anchor="center"
        )
        text.draw(self.screen)
        pygame.display.flip()
        time.sleep(SUSPENSE_TIME)  # sleep to add suspense

        vampire_victory_quotes = [
            "The night belongs to him.",
            "No soul escaped.",
            "Darkness always wins.",
            "He drank their hope.",
            "The hunt never ends.",
            "Fear fed the beast.",
            "None survived the night.",
            "Blood was the answer.",
            "Shadows claimed them all.",
            "He always finds you.",
            "The monster still breathes.",
            "Silence after the screams.",
            "The night consumed them.",
            "Their fate was sealed.",
            "No light remained.",
            "Marwan kill everyone.",
            "Marwan is the scariest person on this planet."
            "Marwan code very fast"
        ]

        human_victory_quotes = [
            "Together they survived.",
            "Dawn broke the curse.",
            "Hope kept them alive.",
            "They escaped the darkness.",
            "United against fear.",
            "The nightmare is over.",
            "Light defeated the night.",
            "They endured the horror.",
            "Courage saved them.",
            "No one was left behind.",
            "They outlasted the beast.",
            "The dawn set them free.",
            "Fear could not divide them.",
            "They survived the hunt.",
            "Humanity still stands.",
            "Nameless Squad win over Marwan!"
        ]

        victory_sound_name = None
        match who_win:
            case "vampire":
                random_vampire_quote = random.choice(vampire_victory_quotes)
                text_winner.set_text_and_color(f"Vampire\n{random_vampire_quote}", "red")
                victory_sound_name = VAMPIRE_VICTORY_SOUND_NAME
            case "human":
                random_human_quote = random.choice(human_victory_quotes)
                text_winner.set_text_and_color(f"Human\n{random_human_quote}", "cyan")
                victory_sound_name = HUMANS_VICTORY_SOUND_NAME

            case _:
                text_winner.set_text_and_color(f"Noooo... Nobody win...\n"
                                               f"The server is shy, he dont want to communicate the winner...",
                                               "purple")

        text_winner.draw(self.screen)
        pygame.display.flip()
        if victory_sound_name:
            SoundManager.play_sound_effect(victory_sound_name)
        time.sleep(SHOW_WINNER_DURING)

    def intro_screen(self):
        """
        This will display the intro screen and the loading screen just after the launcher,
            the first function to be executed when creating a new game.
        """
        print_game("\n\n"
                   "##### Nameless Squad present #####\n\n")


@client_event_registry.on_event("game_over_result")
def on_game_over_result(clt: socket.socket, result: str):
    global game_over_result
    game_over_result = result
    print_game(f"Received game_over_result: {result}\n")


@client_event_registry.on_event("server_close_the_game")
def on_server_close_the_game(clt: socket.socket):
    print_game("Server close the game!")
    GameRenderer.session_closed = True
    GameRenderer.return_to_main_menu = True
    GameRenderer.main_menu_error = ""
    GameRenderer.running = False


@client_event_registry.on_event("disconnection")
def on_disconnection(clt: socket.socket):
    print_game("You are disconnected from the server! Closing the game...")
    if GameRenderer.session_closed:
        GameRenderer.return_to_main_menu = True
        GameRenderer.main_menu_error = ""
    elif not ReverbManager.IS_HOST and not GameRenderer.return_to_main_menu:
        GameRenderer.return_to_main_menu = True
        # Return to the launcher silently when the connection drops before a server close packet arrives.
        GameRenderer.main_menu_error = ""
    GameRenderer.running = False


@client_event_registry.on_event("play_sound_effect")
def on_play_sound_effect(clt: socket.socket, sound_name: str):
    # Server-authorized gameplay events trigger local sound effects by filename.
    SoundManager.play_sound_effect(sound_name)


@client_event_registry.on_event("play_sound_loop")
def on_play_sound_loop(clt: socket.socket, sound_name: str, loop_key: str = None, volume_multiplier: float = 1.0):
    # Server-authorized looped sounds can be started and stopped by a stable key.
    SoundManager.play_loop(sound_name, loop_key, volume_multiplier)


@client_event_registry.on_event("stop_sound_loop")
def on_stop_sound_loop(clt: socket.socket, loop_key: str):
    SoundManager.stop_loop(loop_key)


def start_game() -> tuple[str, str]:
    # Check if the game is in a good state to start
    # Check if the client exists
    from src.items.items import ROItem
    from src.entities.player import Player
    from src.entities.human import Human
    from src.entities.vampire import Vampire
    from src.entities.ghost import Ghost
    from src.items.saltcellar_item import SaltROItem
    from src.items.stairs import StairsROItem

    ReverbManager.add_type_if_dont_exit(ROItem)
    ReverbManager.add_type_if_dont_exit(Player)
    ReverbManager.add_type_if_dont_exit(Human)
    ReverbManager.add_type_if_dont_exit(Vampire)
    ReverbManager.add_type_if_dont_exit(Ghost)
    ReverbManager.add_type_if_dont_exit(SaltROItem)
    ReverbManager.add_type_if_dont_exit(StairsROItem)

    # Apply server_sync packets in arrival order. PyReverb otherwise applies each packet in its own thread,
    # in random order, which could lose the creation of the players and leave this client on a black screen.
    # See src/utils/sync_lock.py. Installed before "game_ready" is sent, so it covers every game object.
    install_ordered_client_sync()

    if ReverbManager.REVERB_CONNECTION is None:
        print_game("No connection to the server!")
        return "main_menu", "No connection to the server!"

    # Check if the client is connected
    if not ReverbManager.REVERB_CONNECTION.is_connected:
        print_game("Connection to the server is lost!\n"
                   "Please try again! Game closed")
        return "main_menu", "Connection to the server is lost!"

    # Check if pygame is initialized
    if not pygame.get_init():
        print_game("Pygame is not initialized! This means that you didnt start the game from the launcher!\n"
                   "Maybe it is juste a bug, IDK my code dont work each time lol\n"
                   "Anyway, you can't play the game without pygame!\n"
                   "Close your eyes and think very hard that the game is running lol\n\n"
                   "Please try again! Game closed")
        return "main_menu", "Pygame is not initialized!"

    # Start the game
    print_game(f"Starting the game...")
    print_game(f"You are a {'Host' if ReverbManager.IS_HOST else 'Client'}")

    # Start from a clean client registry so previous local sessions cannot leak old Reverb objects.
    clear_local_reverb_objects()

    game = GameRenderer()
    game.intro_screen()
    GameRenderer.running = True
    GameRenderer.return_to_main_menu = False
    GameRenderer.main_menu_error = ""
    GameRenderer.session_closed = False
    GameRenderer.bottom_notices.clear()
    GAME_STATE.paused = False
    print_game("Game started! Send game-ready event to the server...")
    AmbienceManager.reset()

    game.main()
    global game_over_result
    game.game_over(game_over_result)
    AmbienceManager.stop()

    if ReverbManager.REVERB_CONNECTION:
        ReverbManager.REVERB_CONNECTION.disconnect()
        ReverbManager.REVERB_CONNECTION = None

    clear_local_reverb_objects()

    ReverbManager.IS_HOST = False
    ReverbManager.REVERB_SIDE = None

    print_game("Game close. See you soon :)")
    if GameRenderer.return_to_main_menu:
        if GameRenderer.main_menu_error:
            return "main_menu", GameRenderer.main_menu_error
    return "main_menu", "The game is closed!"
