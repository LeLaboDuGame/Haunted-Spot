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
from src.entities.player import Player
from src.entities.vampire import Vampire
from src.game_state import GAME_STATE
from src.items.items import ITEM_MANAGER
from src.items.saltcellar_item import SaltROItem
from src.room import ROOM_MANAGER, Room, load_room_manager
from src.settings import SETTINGS
from src.ui import UIButton, scale_surface_9_slice, UIText
from src.utils.timer import Timer

FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"
NOTICE_FONT_PATH = "assets/fonts/KiwiSoda.ttf"
PLAY_MENU_IMAGE_BTN_STYLE = ("white", (0, 0, 0, 0), "white", (0, 0, 0, 0), "white", (0, 0, 0, 0))
PLAY_MENU_BACK_BUTTON_SIZE = (250, 100)
PLAY_MENU_BACK_BUTTON_OFFSET = Vector2(650, 400)
PENDING_REVERB_MEMBERSHIPS: dict[str, int] = {}
PENDING_REVERB_CONNECTED_STATES: dict[str, bool] = {}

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
    PENDING_REVERB_MEMBERSHIPS.clear()
    PENDING_REVERB_CONNECTED_STATES.clear()
    GameRenderer.bottom_notices.clear()


def apply_pending_reverb_memberships():
    for uid, belonging_membership in list(PENDING_REVERB_MEMBERSHIPS.items()):
        try:
            ro = ReverbManager.get_reverb_object(uid)
        except Exception:
            continue
        ro.belonging_membership = belonging_membership
        PENDING_REVERB_MEMBERSHIPS.pop(uid, None)


def apply_pending_reverb_connected_states():
    for uid, is_connected in list(PENDING_REVERB_CONNECTED_STATES.items()):
        try:
            ro = ReverbManager.get_reverb_object(uid)
        except Exception:
            continue
        ro.is_connected = is_connected
        PENDING_REVERB_CONNECTED_STATES.pop(uid, None)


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


class InGamePauseMenu:
    VIEW_PAUSE = "pause"
    VIEW_OPTIONS = "options"
    VIEW_HOST_DISCONNECT_CONFIRMATION = "host_disconnect_confirmation"

    def __init__(self, renderer):
        self.renderer = renderer
        self.options_ui_font_size = 44
        self.blank_button_image = pygame.image.load("assets/textures/play_menu_buttons/blank.bt.png").convert_alpha()
        self.back_button_source_image = pygame.image.load(
            "assets/textures/play_menu_buttons/back_bt.png").convert_alpha()
        self.view = self.VIEW_PAUSE
        self.lesson_for_key = False
        self.key_type_to_set = ""
        self.screen_sizes = [[3840, 2160], [1920, 1080], [1280, 720], [1024, 768], [800, 600], [640, 480]]
        self.screen_size_index = self._get_screen_size_index()
        self._button_style_cache: dict[tuple[int, int], tuple] = {}
        self.main_btn_groups = pygame.sprite.Group()
        self.options_btn_groups = pygame.sprite.Group()
        self.confirm_btn_groups = pygame.sprite.Group()
        self.pause_title_text: UIText = None
        self.confirm_text_lines: list[UIText] = []
        self.key_bind_buttons: dict[str, UIButton] = {}
        self._build_buttons()

    def _get_screen_size_index(self):
        try:
            return self.screen_sizes.index(list(SETTINGS.screen_size))
        except ValueError:
            return 0

    def _build_option_button_style(self, width: int, height: int):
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

    def _make_text_button(self, pos, size, label: str, callback, callback_args=None):
        # Reuses cached 9-slice styles so every button with the same size shares prepared surfaces.
        return UIButton(
            pos, size, label, FONT_PATH, self.options_ui_font_size,
            *self._build_option_button_style(*size),
            callback_pressed=callback,
            callback_args=callback_args,
            text_align="center"
        )

    def _build_back_button(self, rect: pygame.Rect, callback_pressed):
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

    def _build_buttons(self):
        rect = self.renderer.screen.get_rect()
        center_x = rect.centerx
        start_y = rect.centery - 40

        self.main_btn_groups.empty()
        self.options_btn_groups.empty()

        # The pause menu is split into separate views so only the active button group receives input.
        self.pause_title_text = UIText("Pause", FONT_PATH, 50, (center_x, rect.centery - 210),
                                       anchor="center", align="center")

        # Hosts get a confirmation step because leaving the session closes the game for everyone.
        confirm_lines = [
            "Exiting the game will end the session for all players.",
            "Are you sure you want to continue ?"
        ]
        self.confirm_text_lines = []
        confirm_font_sizes = [38, 38]
        for i, line in enumerate(confirm_lines):
            self.confirm_text_lines.append(
                UIText(line, FONT_PATH, confirm_font_sizes[i], (center_x, rect.centery - 155 + i * 58),
                       anchor="center", align="center")
            )

        pause_button_size = (350, 60)
        self.main_btn_groups.add(
            self._make_text_button((center_x, start_y - 70), pause_button_size, "Back to Game", self.back_to_game),
            self._make_text_button((center_x, start_y + 15), pause_button_size, "Options", self.open_options),
            # Host disconnection closes the whole session; clients can leave immediately.
            self._make_text_button(
                (center_x, start_y + 100),
                pause_button_size,
                "Disconnect",
                self.open_host_disconnect_confirmation if ReverbManager.IS_HOST else self.disconnect
            )
        )

        confirm_button_size = (160, 60)
        self.confirm_btn_groups.empty()
        self.confirm_btn_groups.add(
            self._make_text_button((center_x - 95, start_y + 130), confirm_button_size, "Yes", self.disconnect),
            self._make_text_button((center_x + 95, start_y + 130), confirm_button_size, "No", self.cancel_disconnect)
        )

        options_start_y = rect.centery - 45
        col_offset = 180
        self.screen_size_btn = self._make_text_button(
            (center_x, options_start_y - 150), (300, 60),
            "x".join(list(map(str, SETTINGS.screen_size))), self.on_screen_size_btn
        )
        self.fullscreen_btn = self._make_text_button(
            (center_x, options_start_y - 70), (350, 60),
            f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}", self.on_fullscreen_btn
        )
        self.key_bind_buttons = {
            "up": self._make_text_button((center_x - col_offset, options_start_y), (250, 60),
                                         f"Up: {SETTINGS.key_binds['up'].upper()}",
                                         self.on_key_set_btn, ["up"]),
            "down": self._make_text_button((center_x + col_offset, options_start_y), (250, 60),
                                           f"Down: {SETTINGS.key_binds['down'].upper()}",
                                           self.on_key_set_btn, ["down"]),
            "left": self._make_text_button((center_x - col_offset, options_start_y + 85), (250, 60),
                                           f"Left: {SETTINGS.key_binds['left'].upper()}",
                                           self.on_key_set_btn, ["left"]),
            "right": self._make_text_button((center_x + col_offset, options_start_y + 85), (250, 60),
                                            f"Right: {SETTINGS.key_binds['right'].upper()}",
                                            self.on_key_set_btn, ["right"]),
            "interact": self._make_text_button((center_x - col_offset, options_start_y + 170), (280, 60),
                                               f"Interact: {SETTINGS.key_binds['interact'].upper()}",
                                               self.on_key_set_btn, ["interact"]),
            "attack": self._make_text_button((center_x + col_offset, options_start_y + 170), (280, 60),
                                             f"Attack: {SETTINGS.key_binds['attack'].upper()}",
                                             self.on_key_set_btn, ["attack"]),
            "revive": self._make_text_button((center_x - col_offset, options_start_y + 255), (280, 60),
                                             f"Revive: {SETTINGS.key_binds['revive'].upper()}",
                                             self.on_key_set_btn, ["revive"]),
            "dash": self._make_text_button((center_x + col_offset, options_start_y + 255), (280, 60),
                                           f"Dash: {SETTINGS.key_binds['dash'].upper()}",
                                           self.on_key_set_btn, ["dash"]),
        }
        self.up_key_btn = self.key_bind_buttons["up"]
        self.down_key_btn = self.key_bind_buttons["down"]
        self.left_key_btn = self.key_bind_buttons["left"]
        self.right_key_btn = self.key_bind_buttons["right"]
        self.interact_key_btn = self.key_bind_buttons["interact"]
        self.attack_key_btn = self.key_bind_buttons["attack"]
        self.revive_key_btn = self.key_bind_buttons["revive"]
        self.dash_key_btn = self.key_bind_buttons["dash"]
        self.options_back_btn = self._build_back_button(self.renderer.screen.get_rect(), self.open_pause)

        self.options_btn_groups.add(
            self.screen_size_btn, self.fullscreen_btn, self.up_key_btn, self.down_key_btn,
            self.left_key_btn, self.right_key_btn, self.interact_key_btn, self.attack_key_btn,
            self.revive_key_btn, self.dash_key_btn, self.options_back_btn
        )

    def _save_options_if_needed(self):
        if self.view == self.VIEW_OPTIONS:
            SETTINGS.save_settings()

    def enter_pause(self):
        self.view = self.VIEW_PAUSE
        self.lesson_for_key = False

    def back_to_game(self):
        # Persist option changes before returning from the options view to gameplay.
        self.close_pause()

    def close_pause(self):
        self._save_options_if_needed()
        self.view = self.VIEW_PAUSE
        self.lesson_for_key = False
        GAME_STATE.paused = False

    def disconnect(self):
        # Leaving the pause menu always unpauses locally before the renderer shuts down.
        GAME_STATE.paused = False
        if ReverbManager.IS_HOST and ReverbManager.REVERB_CONNECTION:
            # The server decides how to notify other players when the host ends the session.
            ReverbManager.REVERB_CONNECTION.send("host_close_the_game")
            GameRenderer.host_closed_session = True
            GameRenderer.return_to_main_menu = False
        else:
            # Non-host players can return to the launcher; their server-side character stays reconnectable.
            GameRenderer.return_to_main_menu = True
        GameRenderer.running = False

    def open_host_disconnect_confirmation(self):
        # Switch to the host-only confirmation view instead of disconnecting immediately.
        self.view = self.VIEW_HOST_DISCONNECT_CONFIRMATION

    def cancel_disconnect(self):
        self.view = self.VIEW_PAUSE

    def open_pause(self):
        self._save_options_if_needed()
        self.view = self.VIEW_PAUSE
        self.lesson_for_key = False

    def open_options(self):
        self.view = self.VIEW_OPTIONS
        self.lesson_for_key = False

    def on_screen_size_btn(self):
        self.screen_size_index = (self.screen_size_index + 1) % len(self.screen_sizes)
        SETTINGS.screen_size = self.screen_sizes[self.screen_size_index]
        self.screen_size_btn.text.set_text("x".join(map(str, SETTINGS.screen_size)))

    def on_key_set_btn(self, key_type):
        self.key_type_to_set = key_type
        self.lesson_for_key = True

    def on_fullscreen_btn(self):
        SETTINGS.fullscreen = not SETTINGS.fullscreen
        self.fullscreen_btn.text.set_text(f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}")

    def handle_event(self, event):
        # Route input according to the current pause subview.
        if self.view == self.VIEW_OPTIONS:
            if self.lesson_for_key and event.type == pygame.KEYDOWN:
                # The next key press replaces the selected binding, then normal menu input resumes.
                key_name = pygame.key.name(event.key)
                SETTINGS.key_binds[self.key_type_to_set] = key_name
                self._refresh_key_button(self.key_type_to_set, key_name)
                self.lesson_for_key = False
                return

        self._active_button_group().update(event)

    def _active_button_group(self):
        if self.view == self.VIEW_OPTIONS:
            return self.options_btn_groups
        if self.view == self.VIEW_HOST_DISCONNECT_CONFIRMATION:
            return self.confirm_btn_groups
        return self.main_btn_groups

    def _refresh_key_button(self, key_type, key_name):
        if key_type in self.key_bind_buttons:
            self.key_bind_buttons[key_type].text.set_text(f"{key_type.capitalize()}: {key_name.upper()}")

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

        # Draw only the active pause subview to keep click targets and visuals aligned.
        if self.view == self.VIEW_OPTIONS:
            self.options_btn_groups.draw(surface)
        elif self.view == self.VIEW_HOST_DISCONNECT_CONFIRMATION:
            self._draw_host_disconnect_confirmation(surface)
            self.confirm_btn_groups.draw(surface)
        else:
            self._draw_pause_title(surface)
            self.main_btn_groups.draw(surface)

    def _draw_pause_title(self, surface: pygame.Surface):
        if self.pause_title_text:
            self.pause_title_text.draw(surface)

    def _draw_host_disconnect_confirmation(self, surface: pygame.Surface):
        for line_text in self.confirm_text_lines:
            line_text.draw(surface)


class HealthHUD:
    """
    Displays all Human players' health portraits stacked in the top-left corner.
    Visible to every client.

    HP → sprite:
      2 → fullhp
      1 → halfhp
      0 → dead
    """

    PADDING = 8
    BASE_POS = (16, 16)

    def __init__(self):
        # { human.uid: { "images": {int: Surface}, "pos": (x, y) } }
        self._portraits: dict[str, dict | tuple[int, int]] = {}

    def _load_portrait(self, human, index: int) -> dict:
        images = {}
        for hp, state in [(2, "fullhp"), (1, "halfhp"), (0, "dead")]:
            path = f"assets/textures/ui/health_charac/{human.player_character}-{state}.png"
            try:
                images[hp] = pygame.image.load(path).convert_alpha()
            except FileNotFoundError:
                print(f"[HealthHUD] Missing sprite: {path}")
                surf = pygame.Surface((64, 64), pygame.SRCALPHA)
                surf.fill((255, 0, 255, 180))
                images[hp] = surf

        portrait_height = images[2].get_height()
        pos = (self.BASE_POS[0], self.BASE_POS[1] + index * (portrait_height + self.PADDING))

        return {"images": images, "pos": pos}

    def update(self):
        humans = ReverbManager.get_all_ro_by_type(Human)

        current_uids = {h.uid for h in humans}

        for gone_uid in set(self._portraits) - current_uids:
            del self._portraits[gone_uid]

        for i, human in enumerate(humans):
            if human.uid not in self._portraits:
                self._portraits[human.uid] = self._load_portrait(human, i)
            else:
                # Update position in case order changed (optional, but good for consistency)
                portrait_height = self._portraits[human.uid]["images"][2].get_height()
                self._portraits[human.uid]["pos"] = (self.BASE_POS[0],
                                                     self.BASE_POS[1] + i * (portrait_height + self.PADDING))

    def draw(self, screen: pygame.Surface):
        humans = {h.uid: h for h in ReverbManager.get_all_ro_by_type(Human)}

        for uid, portrait in self._portraits.items():
            if uid not in humans:
                continue

            hp = max(0, min(humans[uid].hp.value, 2))
            screen.blit(portrait["images"][hp], portrait["pos"])


class GameRenderer:
    """
    This class will handle the core of the game.
    """
    running = True
    return_to_main_menu = False
    main_menu_error = ""
    host_closed_session = False
    bottom_notices = []

    def __init__(self):
        load_room_manager()

        os.environ['SDL_VIDEO_CENTERED'] = '1'  # Center the window
        self.screen = pygame.display.set_mode(SETTINGS.screen_size,
                                              pygame.RESIZABLE | pygame.FULLSCREEN if SETTINGS.fullscreen else 0)
        self.camera = Camera(*SETTINGS.screen_size)
        pygame.display.set_caption(f"Haunted Spot: {'Host' if ReverbManager.IS_HOST else 'Client'}")
        self.clock = pygame.time.Clock()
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
                GameRenderer.running = False
            elif events.type == pygame.KEYDOWN and events.key == pygame.K_ESCAPE:
                if GAME_STATE.paused:
                    self.pause_menu.close_pause()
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
        # TilesManager.ALL_SPRITES_GROUP.update()

    def draw(self):
        self.screen.fill("black")
        apply_pending_reverb_memberships()
        apply_pending_reverb_connected_states()
        local_player: Player = None
        if local_player is None:
            for p in ReverbManager.get_all_ro_by_type(Player):
                if p.is_owner() and getattr(p, "is_connected", True):
                    local_player = p

        if local_player:
            self.camera.follow(local_player.rect.x, local_player.rect.y)

            # Draw visible rooms of the local player
            for visible_room in local_player.visible_room_keys.value:
                if visible_room:  # Check if the room is not None
                    room: Room = ROOM_MANAGER.rooms.get(tuple(visible_room))
                    self.camera.draw(self.screen, room.scaled_surface, *room.position)

                    ITEM_MANAGER.draw_room_items(tuple(visible_room), self.screen, self.camera)

            # DRAW PLAYER
            for p in ReverbManager.get_all_ro_by_type(Player):
                if getattr(p, "is_connected",
                           True) and p.current_room_key.value in local_player.visible_room_keys.value:
                    if p.is_visible.value: # Draw the player only if he is visible
                        self.camera.draw(self.screen, p.image, *p.rect.topleft)

                    # Draw attack image if it's a vampire attacking
                    if isinstance(p, Vampire) and p.attack_image is not None:
                        attack_x = p.rect.centerx - p.attack_image.get_width() // 2
                        attack_y = p.rect.centery - p.attack_image.get_height() // 2
                        self.camera.draw(self.screen, p.attack_image, attack_x, attack_y)

                if hasattr(p, "debug_draw"):
                    p.debug_draw(self.screen, self.camera)

            for g in ReverbManager.get_all_ro_by_type(Ghost):
                if not g.is_active:
                    continue
                g.client_update()

                # Draw ghost sprite
                self.camera.draw(self.screen, g.image, *g.rect.topleft)
                # Draw the vision of the ghost
                if g.cone_surface and False:  # TODO: Fix
                    self.camera.draw(self.screen, g.cone_surface, *g.rect.topleft)

                # Debug overlay (optional)
                g.debug_draw(self.screen, self.camera)

            if isinstance(local_player, Human):
                self.health_hud.update()
                self.health_hud.draw(self.screen)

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
            self.timer_text.set_text(f"{min}:{sec}/{GAME_LENGHT // 60}:{GAME_LENGHT % 60}")
            self.timer_text.draw(self.screen)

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

        match who_win:
            case "vampire":
                random_vampire_quote = random.choice(vampire_victory_quotes)
                text_winner.set_text_and_color(f"Vampire\n{random_vampire_quote}", "red")
            case "human":
                random_human_quote = random.choice(human_victory_quotes)
                text_winner.set_text_and_color(f"Human\n{random_human_quote}", "cyan")

            case _:
                text_winner.set_text_and_color(f"Noooo... Nobody win...\n"
                                               f"The server is shy, he dont want to communicate the winner...",
                                               "purple")

        text_winner.draw(self.screen)
        pygame.display.flip()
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


@client_event_registry.on_event("server_close_the_game")
def on_server_close_the_game(clt: socket.socket):
    print_game("Server close the game!")
    GameRenderer.host_closed_session = True
    GameRenderer.return_to_main_menu = False
    GameRenderer.main_menu_error = ""
    GameRenderer.running = False


@client_event_registry.on_event("disconnection")
def on_disconnection(clt: socket.socket):
    print_game("You are disconnected from the server! Closing the game...")
    if GameRenderer.host_closed_session:
        GameRenderer.return_to_main_menu = False
        GameRenderer.main_menu_error = ""
    elif not ReverbManager.IS_HOST and not GameRenderer.return_to_main_menu:
        GameRenderer.return_to_main_menu = True
        # Return to the launcher silently when the host closes the session.
        GameRenderer.main_menu_error = ""
    GameRenderer.running = False


@client_event_registry.on_event("update_reverb_object_membership")
def on_update_reverb_object_membership(clt: socket.socket, uid: str, belonging_membership: int):
    PENDING_REVERB_MEMBERSHIPS[uid] = belonging_membership
    try:
        ro = ReverbManager.get_reverb_object(uid)
    except Exception:
        return
    ro.belonging_membership = belonging_membership
    PENDING_REVERB_MEMBERSHIPS.pop(uid, None)


@client_event_registry.on_event("update_reverb_object_connected")
def on_update_reverb_object_connected(clt: socket.socket, uid: str, is_connected: bool):
    PENDING_REVERB_CONNECTED_STATES[uid] = bool(is_connected)
    try:
        ro = ReverbManager.get_reverb_object(uid)
    except Exception:
        return
    ro.is_connected = bool(is_connected)
    PENDING_REVERB_CONNECTED_STATES.pop(uid, None)


@client_event_registry.on_event("player_disconnected_notice")
def on_player_disconnected_notice(clt: socket.socket, character_name: str):
    GameRenderer.add_bottom_notice(f"{character_name} has disconnected")


@client_event_registry.on_event("player_reconnected_notice")
def on_player_reconnected_notice(clt: socket.socket, character_name: str):
    GameRenderer.add_bottom_notice(f"{character_name} has reconnected")


def start_game() -> tuple[str, str]:
    # Check if the game is in a good state to start
    # Check if the client exists
    ReverbManager.add_type_if_dont_exit(SaltROItem)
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

    # Reconnect can receive packets while the launcher is still open; start from a clean client registry.
    clear_local_reverb_objects()

    game = GameRenderer()
    game.intro_screen()
    GameRenderer.running = True
    GameRenderer.return_to_main_menu = False
    GameRenderer.main_menu_error = ""
    GameRenderer.host_closed_session = False
    GameRenderer.bottom_notices.clear()
    GAME_STATE.paused = False
    print_game("Game started! Send game-ready event to the server...")

    game.main()
    global game_over_result
    game.game_over(game_over_result)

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
