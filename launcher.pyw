import os
import platform
import random
import socket
import subprocess
import webbrowser
# ----- ADD PATH -----
import sys
import time
from warnings import warn

import pygame.image
from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager, start_distant, stop_subprocess, client_event_registry, ReverbSide
from pyreverb.reverb_kernel import Client

from src.game import start_game
from src.music_and_sound import MusicManager
from src.settings import SETTINGS
from src.ui import *
from src.utils.animation import Video

"""
if getattr(sys, 'frozen', False):
    # si exécuté en .exe (PyInstaller)
    base_dir = os.path.dirname(sys.executable)
else:
    # si exécuté en .py
    base_dir = os.path.dirname(os.path.abspath(__file__))

os.chdir(base_dir)
"""
# ---- END ADD PATH -----

COLOR_STYLE_BTN = ("white", (0, 0, 0, 0), "grey", (0, 0, 0, 0), (50, 50, 50, 255), (0, 0, 0, 0))
COLOR_STYLE_BTN_WITH_BG = ("white", "#000a28", "lightgrey", (62, 92, 118, 255), (100, 100, 100),
                           (29, 45, 68, 255))
""" - text_color: The color text
- bg_color: The bg color
- text_hover_color: The text color when the mouse hover the btn
- bg_hover_color: The bg color when the mouse hover the btn
- text_click_color: The text color when the mouse click the btn
- bg_click_color: The bg color when the mouse click the btn"""

FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"
MAX_GAMERTAG_LENGTH = 10
PLAYER_SLOT_SPACING = 210
ARROW_BUTTON_SIZE = (54, 40)
ARROW_CENTER_OFFSET_X = 104
ARROW_CENTER_OFFSET_Y = -12
CHARACTER_OPTIONS = (
    ("annie", "Annie", "assets/textures/ui/annie-char.png"),
    ("danzo", "Danzo", "assets/textures/ui/danzo-char.png"),
    ("felix", "Felix", "assets/textures/ui/felix-char.png"),
    ("fiora", "Fiora", "assets/textures/ui/fiora-char.png"),
    ("vampire", "Vampire", "assets/textures/ui/vampire-char.png"),
)
VAMPIRE_CHARACTER_INDEX = 4
PLAY_MENU_IMAGE_BTN_STYLE = ("white", (0, 0, 0, 0), "white", (0, 0, 0, 0), "white", (0, 0, 0, 0))
PLAY_MENU_BACK_BUTTON_SIZE = (250, 100)
PLAY_MENU_BACK_BUTTON_OFFSET = Vector2(650, 400)

pygame.init()  # init pygame
pygame.display.set_caption("Haunted Spot: Launcher")  # set the title
pygame.display.set_icon(pygame.image.load("assets/textures/icons/launcher_logo.ico"))

PORT = 25565
WEBSITE_URL = "http://marin613.github.io/Haunted-Spot-Website/"


def build_triangle_arrow_surface(size: tuple[int, int], direction: str, color=(235, 242, 250)) -> pygame.Surface:
    surface = pygame.Surface(size, SRCALPHA)
    width, height = size
    margin_x = int(width * 0.30)
    margin_y = int(height * 0.24)
    if direction == "left":
        points = [
            (width - margin_x, margin_y),
            (margin_x, height // 2),
            (width - margin_x, height - margin_y),
        ]
    else:
        points = [
            (margin_x, margin_y),
            (width - margin_x, height // 2),
            (margin_x, height - margin_y),
        ]
    pygame.draw.polygon(surface, color, points)
    return surface


def load_play_menu_back_button_image() -> pygame.Surface:
    back_img = pygame.image.load("assets/textures/play_menu_buttons/back_bt.png").convert_alpha()
    return pygame.transform.smoothscale(back_img, PLAY_MENU_BACK_BUTTON_SIZE).convert_alpha()


def build_play_menu_back_button(rect: pygame.Rect, callback_pressed) -> UIButton:
    return UIButton(
        Vector2(rect.center) + PLAY_MENU_BACK_BUTTON_OFFSET,
        PLAY_MENU_BACK_BUTTON_SIZE,
        load_play_menu_back_button_image(),
        callback_pressed=callback_pressed,
        *PLAY_MENU_IMAGE_BTN_STYLE
    )


def try_to_connect(clt: Client, try_before_timeout: int = 5):
    """
    This function tries to connect to the server. If the connection is successful, it returns True.
    :param clt: The client to connect
    :param try_before_timeout: The amount of time we try to connect before timeout
    """
    if platform.system() == "Windows":
        for i in range(int(try_before_timeout)):
            if clt.connect():
                print("CONNECTED TO SERVER")
                return
        pygame.event.post(pygame.event.Event(pygame.USEREVENT, attr={"type": "CLIENT_CONNECTION_TIMEOUT"}))
    else:
        for i in range(int(try_before_timeout)):
            time.sleep(1)
            if clt.connect():
                print("CONNECTED TO SERVER")
                return
        pygame.event.post(pygame.event.Event(pygame.USEREVENT, attr={"type": "CLIENT_CONNECTION_TIMEOUT"}))


def get_multiplayer_host_ip() -> str:
    # Use the network route chosen by the OS so joined players get the LAN address, not 127.0.0.1.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "localhost"


def copy_text_to_clipboard(text: str) -> bool:
    # Pygame already owns the window, so try its clipboard first and keep tkinter as a Windows fallback.
    try:
        import pygame.scrap

        if not pygame.scrap.get_init():
            pygame.scrap.init()
        pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
        return True
    except (pygame.error, OSError):
        pass

    try:
        import tkinter

        root = tkinter.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        root.destroy()
        return True
    except Exception:
        return False


@client_event_registry.on_event("server_start_the_game")
def on_server_start_the_game(clt: socket.socket):
    Launcher.is_launched = False
    Launcher.launch_the_game = True


class MainMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect, session_error: str = ""):
        super().__init__(manager)

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        anchor = UIAnchor(Vector2(self.rect.center) - Vector2(700, 120))

        # Load the video
        self.main_menu_video = Video("assets/videos/main-menu-background-video.mp4")
        self.main_menu_video_rect = self.main_menu_video.image.get_rect()

        BTN_SIZE = (300, 75)
        website_btn_pos = (
            self.rect.right - BTN_SIZE[0] // 2 - 28,
            self.rect.bottom - BTN_SIZE[1] // 2 - 24
        )

        logo_path = "assets/textures/ui/haunted_spot_logo.png"  # It the thing above the buttons
        self.logo_image = pygame.image.load(logo_path)
        self.logo_image = pygame.transform.smoothscale_by(self.logo_image, 1 / 2.75).convert_alpha()
        self.logo_rect = self.logo_image.get_rect(center=anchor.next_right_pos(90))
        self.session_error_rect = pygame.Rect(0, 0, 560, 54)
        self.session_error_rect.midbottom = (self.rect.centerx, self.rect.bottom - 44)
        self.session_error_text = UIText(
            session_error,
            "assets/fonts/KiwiSoda.ttf",
            24,
            self.session_error_rect.center,
            color=(240, 95, 95),
            max_width=self.session_error_rect.width - 28,
            align="center",
            anchor="center"
        )
        if session_error:
            self.session_error_text.set_reset_time(6)
        anchor.next_right_pos(100)
        self.btn_groups.add(
            UIButton(anchor.go_bottom_reset(120), BTN_SIZE, "Play", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_join_btn, text_align="center")
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Options", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_options_btn, text_align="center", )
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Credit", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_credit_btn, text_align="center")
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Quit", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_quit_btn, text_align="center")
        )
        self.btn_groups.add(
            UIButton(website_btn_pos, BTN_SIZE, "Website", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_website_btn, text_align="center")
        )

    def on_join_btn(self):
        self.manager.set_menu("play")

    def on_options_btn(self):
        self.manager.set_menu("options")

    def on_host_btn(self):
        self.manager.set_menu("host")

    def on_credit_btn(self):
        self.manager.set_menu("credit")

    def on_quit_btn(self):
        self.manager.set_menu("quit")

    def on_website_btn(self):
        webbrowser.open(WEBSITE_URL, new=2)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.set_menu("quit")
        self.btn_groups.update(event)

    def on_opening(self):
        self.main_menu_video.play()

    def on_quitting(self):
        self.main_menu_video.stop()

    def draw(self, surface: pygame.Surface):
        surface.blit(self.main_menu_video.image, self.main_menu_video_rect)
        surface.blit(self.logo_image, self.logo_rect)
        self.btn_groups.draw(surface)
        if self.session_error_text.text.strip():
            pygame.draw.rect(surface, (10, 18, 34, 230), self.session_error_rect, border_radius=10)
            pygame.draw.rect(surface, (150, 165, 188), self.session_error_rect, width=2, border_radius=10)
            self.session_error_text.rect.center = self.session_error_rect.center
            self.session_error_text.draw(surface)


class CreditMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect
        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        bg_image_path = "assets/textures/ui/credit_menu_background.jpg"
        self.bg_image = pygame.image.load(bg_image_path).convert_alpha()
        self.bg_rect = self.bg_image.get_rect()

        self.btn_groups = pygame.sprite.Group()

        self.credit_text = ("- CREDIT -\n\n"
                            "# Direction:\n\n"
                            "- Marwan Yousef (Team Leader)\n"
                            "- Adrien Dumontet (Technical Director)\n"
                            "- Naomi Ivanissevich Machado Zhao (Art Director)\n"
                            "- Julien Allane-Allion (Audio Director)"
                            "- Marin Parent (Communication Director)\n"
                            "\n"
                            "# Game Design:\n\n"
                            "- Naomi Ivanissevich Machado Zhao (Lead Game Designer/UX Designer)\n"
                            "- Julien Allane-Allion (Narrative Designer)\n"
                            "\n"
                            "# Programmation:\n\n"
                            "- Adrien Dumontet (Lead Programmer)\n"
                            "- Marwan Yousef (Gameplay Programmer)\n"
                            "- Marin Parent (Web Programmer)\n"
                            "- Julien Allane-Allion (AI Programmer)\n"
                            "\n"
                            "# Art:\n\n"
                            "- Naomi Ivanissevich Machado Zhao (Lead Graphist/Animators/UI/Character Artist)\n"
                            "- Marin Parent (Web Designer)\n"
                            "- Adrien Dumontet (Technical Artist)\n"
                            "\n"
                            "# Audio:\n\n"
                            "- Julien Allane-Allion (Lead Musician/FX)\n"
                            "\n"
                            "# Narration:\n\n"
                            "- Julien Allane-Allion (Lead Narrator)\n"
                            "- Naomi Ivanissevich Machado Zhao (Helper)\n"
                            "\n"
                            "# Special Thanks:\n\n"
                            "The Nameless Squad want to thank all the people who helped us in the development of this game.\n"
                            "                                *                                \n"
                            "- Marwan Yousef for his charisma and to have inspire the Vampire character.\n"
                            "Always there for the support and thank you the help during the development of the game.\n"
                            "(Adrien: \"Thank you for the time that you spent with me debugging the code\")\n"
                            "(Julien: The best vampire IRL or in game)\n"
                            "- Naomi Ivanissevich Machado Zhao for the amazing job on the art.\n"
                            "(Adrien: \"OMG THAT IS SO GOOD !!!!!!!!! Thank you for your life advice ;)\")\n"
                            "- Marin Parent for his help on the web design and the web programming.\n"
                            "And most of all for his precious help during the entire project.\n"
                            "(Adrien: \"You are my \"Caliste\" of the Web!\")\n"
                            "(Julien : boosted platinum on thefinals!)\n"
                            "- Julien Allane-Allion for his wonderful work on the music, the FX and the narration.\n"
                            "(And the ghost but if we cite everything it will be too long...)\n"
                            "(Adrien: \"Nice musics! (and good midlaner (not when you engage with 10hp))\")\n"
                            "- Adrien Dumontet for PyReverb and for successfully completing the game programming\n"
                            "(Julien : Nice work ! but if you whiff again like your nami i'll come bury you alive)\n"
                            "- Gabriel Thia for the attack of the vampire and some objects\n"
                            
                            "\n"
                            "# Networks and Links:\n\n"
                            "Adrien Dumontet (Labo):\n"
                            "- Twitch: https://www.twitch.tv/LeLaboTTV\n"
                            "- Github: https://github.com/LeLaboDuGame\n"
                            "- LinkedIn: https://www.linkedin.com/in/adrien-dumontet-0a50a1228/\n"
                            "\n\nWe are glad to see you in our game!" + "\n" * 50 +
                            "Wow you scroll down until here !\n"
                            "You are a big big fan. Thank you!\n"
                            "This was the easter eggs (1)")

        scroll_rect = self.rect.copy()
        scroll_rect.width = 800
        scroll_rect.height = 400
        scroll_rect.center = anchor.next_low_pos(300)

        self.credit_text = UIText(self.credit_text, FONT_PATH, 40, pos=Vector2(scroll_rect.width // 2, 200),
                                  color="white",
                                  max_width=600,
                                  align="center", anchor="center")

        self.scrollable = UIScrollableZone([self.credit_text.rect],
                                           scroll_rect, bg_color=(0, 0, 0, 0), scroll_limit=(0, 6000))

        # Back button for the credits menu
        self.btn_groups.add(build_play_menu_back_button(self.rect, self.manager.quit_menu))  # Quit btn

    def handle_event(self, event):
        super().handle_event(event)
        self.scrollable.on_event(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.blit(self.bg_image, self.bg_rect)
        self.scrollable.draw([self.credit_text], surface)
        self.btn_groups.draw(surface)

    def on_opening(self):
        self.scrollable.actual_scroll = 0


class QuitMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect

        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        self.title_text = UIText("Haunted Spot", FONT_PATH, 50, anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))
        self.text = UIText("Are you sure that you want to quit? I'm sad...", FONT_PATH, 50, anchor.next_low_pos(300),
                           align="center", color="yellow", anchor="center")

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(300), (100, 50), "Quit", FONT_PATH, 50, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_quit_btn))  # Quit btn

    def on_quit_btn(self):
        Launcher.is_launched = False

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.fill("black")
        self.btn_groups.draw(surface)
        self.text.draw(surface)
        self.title_text.draw(surface)


class JoinMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect):
        super().__init__(manager)
        # Core visual/theme configuration for the Join subpage.
        self.rect = rect
        self.join_panel_shadow = (0, 0, 0)
        self.join_panel_border = (255, 255, 255)
        self.join_text_color = "white"
        self.join_ui_font_size = 44
        self.blank_button_image = pygame.image.load("assets/textures/play_menu_buttons/blank.bt.png").convert_alpha()
        self.players_pseudos = []
        self.player_character_buttons = pygame.sprite.Group()
        self.player_select_buttons = pygame.sprite.Group()
        self.player_character_indices = {}
        self.local_character_preview_indices = {}
        self.character_label_texts = []
        self.local_pseudo = ""
        self._lobby_character_ui_dirty = True

        self.join_menu_bg = pygame.image.load("assets/textures/ui/host_and_join_menus_background.png").convert_alpha()
        self.join_menu_bg = pygame.transform.smoothscale(self.join_menu_bg, self.rect.size)
        self.join_menu_bg_rect = self.join_menu_bg.get_rect()

        upper_anchor = UIAnchor(Vector2(self.rect.center) - (0, 275))

        self.title_text = UIText("0/5 players", FONT_PATH, 60, upper_anchor.actual, align="center",
                                 anchor="center", color=self.join_text_color)

        # Labels and anchor positions used by editable fields/buttons.
        upper_anchor.next_low_pos(55)
        connection_input_pos = Vector2(upper_anchor.actual)
        self.label_ip_text = UIText("Enter IP:", FONT_PATH, self.join_ui_font_size,
                                    connection_input_pos - Vector2(330, 0),
                                    align="center", color=self.join_text_color, anchor="midleft")

        # Input field: IP field (connection target).
        self.ip_input_bg_image = scale_surface_9_slice(self.blank_button_image, (320, 56))

        self.ip_input_field = UIInputField(FONT_PATH, self.join_ui_font_size, connection_input_pos,
                                           (320, 56),
                                           default_text="localhost", bg_text="Enter the IP...",
                                           text_color=self.join_text_color, bg_color=(0, 0, 0, 0),
                                           bg_text_color=(163, 181, 205), border_color=(0, 0, 0, 0),
                                           cursor_color="white", cursor_width=3)
        lobby_row_top = connection_input_pos + Vector2(0, 48)
        self.player_slots_rect = pygame.Rect(0, 0, 1100, 250)
        self.player_slots_rect.midtop = (self.rect.centerx, int(lobby_row_top.y))
        self.player_name_y = self.player_slots_rect.top - 4

        self.character_images = {
            character_id: pygame.transform.scale(pygame.image.load(image_path).convert_alpha(), (120, 120))
            for character_id, _, image_path in CHARACTER_OPTIONS
        }
        self.character_frame_image = scale_surface_9_slice(self.blank_button_image, (180, 180))
        self.slot_panel_size = Vector2(180, 160)

        # Alert box used for temporary Join messages (errors, connecting, connected).
        self.join_alert_box_rect = pygame.Rect(0, 0, 420, 64)
        self.join_alert_box_rect.midbottom = (self.rect.centerx, self.rect.bottom - 36)
        self.connecting_status_text = UIText(
            "",
            "assets/fonts/KiwiSoda.ttf",
            22,
            self.join_alert_box_rect.center,
            align="center",
            color=(225, 235, 248),
            max_width=self.join_alert_box_rect.width - 24,
            anchor="center"
        )

        bottom_anchor = UIAnchor(Vector2(self.rect.center) + (0, 270))

        # Main page actions: Go Back / Connect.
        self.btn_groups = pygame.sprite.Group()

        # Back button for the join menu
        self.go_back_btn = build_play_menu_back_button(self.rect, self.on_quit_btn)
        self.btn_groups.add(self.go_back_btn)

        self.connection_btn = UIButton(bottom_anchor.next_high_pos(70), (220, 56), "Connect", FONT_PATH,
                                       self.join_ui_font_size, *self._build_join_button_style(220, 56),
                                       callback_pressed=self.on_connect_btn, text_align="center")

        self.client: Client = Client(port=PORT)
        self.is_lobby_joined = False
        self.awaiting_join_response = False

    def on_time_out(self, clt):
        # Network timeout: unlock connect flow and show temporary error.
        self.awaiting_join_response = False
        self.connecting_status_text.set_text_and_color("Connection TimeOut: Timeout ! Please try later...", "red")
        self.connecting_status_text.set_reset_time(5)

    def on_connection_unreachable(self, clt):
        # Host unreachable: keep the user on Join page with a visible error.
        self.awaiting_join_response = False
        self.connecting_status_text.set_text_and_color("Server Unreachable: The server wasn't found!", "red")
        self.connecting_status_text.set_reset_time(5)

    def on_ip_not_found(self, clt):
        # Invalid host/IP resolution feedback.
        self.awaiting_join_response = False
        self.connecting_status_text.set_text_and_color("IP Not Found: It seems that you type the wrong IP (hihihi)",
                                                       "red")
        self.connecting_status_text.set_reset_time(5)

    def on_room_error(self, clt: socket.socket, error: str):
        # Generic server-side room error (shown in red alert box).
        self.connecting_status_text.set_text_and_color(error, (240, 95, 95))
        self.connecting_status_text.set_reset_time(5)
        self.awaiting_join_response = False

    def on_players_pseudo_update(self, clt: socket.socket, pseudos: list[str]):
        # First successful lobby update = player is accepted into the lobby.
        self.players_pseudos = [p.strip() for p in pseudos]
        if not self.is_lobby_joined and self.local_pseudo.strip() in self.players_pseudos:
            self.is_lobby_joined = True
            self.awaiting_join_response = False
            self.connecting_status_text.set_text_and_color("CONNECTED!", self.join_text_color)
            self.connecting_status_text.set_reset_time(5)

        self._update_title_text()
        self._sync_local_preview_state()
        self._rebuild_player_character_buttons()
        self._rebuild_player_select_buttons()
        self._lobby_character_ui_dirty = True

    def on_player_character_update(self, clt: socket.socket, player_character_indices: dict[str, int]):
        # Keep local character-state mirror in sync with server broadcasts.
        self.player_character_indices = {
            pseudo.strip(): int(index) % len(CHARACTER_OPTIONS)
            for pseudo, index in player_character_indices.items()
        }
        self._sync_local_preview_state()
        self._rebuild_character_label_texts()
        self._rebuild_player_character_buttons()
        self._rebuild_player_select_buttons()
        self._lobby_character_ui_dirty = True

    def on_player_default_pseudo(self, clt: socket.socket, pseudo: str):
        # Server assigns a default pseudo; this also confirms lobby admission.
        Launcher.print_launcher(f"Default pseudo: {pseudo}")
        self.local_pseudo = pseudo.strip()[:MAX_GAMERTAG_LENGTH]
        if not self.is_lobby_joined and self.local_pseudo.strip() in self.players_pseudos:
            self.is_lobby_joined = True
            self.awaiting_join_response = False
            self.connecting_status_text.set_text_and_color("CONNECTED!", self.join_text_color)
            self.connecting_status_text.set_reset_time(5)

        # Force a rebuild of everything now that we have our identity
        self._update_title_text()
        self._sync_local_preview_state()
        self._rebuild_character_label_texts()
        self._rebuild_player_character_buttons()
        self._rebuild_player_select_buttons()
        self._lobby_character_ui_dirty = True

    def on_quit_btn(self):
        # Leave this subpage and reset connection state.
        self.on_disconnect_btn()
        self.connecting_status_text.set_text("")
        self.manager.quit_menu()

    def on_server_stop(self, clt: socket.socket):
        # If server stops, force local disconnect cleanup.
        self.on_disconnect_btn()
        self.connecting_status_text.set_text_and_color("Host disconnected.", (240, 95, 95))
        self.connecting_status_text.set_reset_time(5)

    def on_connection_lost(self, clt: socket.socket):
        # Fallback for abrupt host/server shutdowns where server_stop is not received.
        was_waiting_or_joined = self.awaiting_join_response or self.is_lobby_joined
        self.on_disconnect_btn()
        if was_waiting_or_joined:
            self.connecting_status_text.set_text_and_color("Host disconnected.", (240, 95, 95))
            self.connecting_status_text.set_reset_time(5)

    def on_connected(self, clt):
        # TCP connection established: request lobby admission explicitly.
        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client
        self.client.send("joining_lobby")

    def on_connect_btn(self):
        # Prevent duplicate connect attempts while waiting for server answer.
        if self.awaiting_join_response or self.is_lobby_joined:
            return
        self.connecting_status_text.set_text_and_color("Connecting...", self.join_text_color)
        self.connecting_status_text.set_reset_time(-1)
        self.awaiting_join_response = True
        self.client.ip = self.ip_input_field.text
        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client
        self.client.connect()

    def on_disconnect_btn(self):
        # Full local reset of Join state + network references.
        self.awaiting_join_response = False
        self.is_lobby_joined = False
        if self.client.is_connected:
            self.client.disconnect()
        self.connection_btn.text.set_text("Connect")
        self.connection_btn.callback_pressed = self.on_connect_btn
        self.local_pseudo = ""
        self.players_pseudos = []
        self.player_character_indices = {}
        self.local_character_preview_indices = {}
        self.character_label_texts = []
        self.player_character_buttons.empty()
        self.player_select_buttons.empty()
        self._lobby_character_ui_dirty = True

        ReverbManager.REVERB_SIDE = None
        ReverbManager.REVERB_CONNECTION = None

    def update(self):
        if self._lobby_character_ui_dirty:
            self._lobby_character_ui_dirty = False
            self._update_title_text()
            self._sync_local_preview_state()
            self._rebuild_character_label_texts()
            self._rebuild_player_character_buttons()
            self._rebuild_player_select_buttons()

    def handle_event(self, event):
        # Route events to common buttons and context-dependent input field.
        super().handle_event(event)

        self.btn_groups.update(event)
        self.player_character_buttons.update(event)
        self.player_select_buttons.update(event)
        if not self.is_lobby_joined:
            self.connection_btn.update(event)
            self.ip_input_field.update(event)

    def draw(self, surface: pygame.Surface):
        # Draw either pre-join screen (IP) or lobby screen (players/characters).
        surface.blit(self.join_menu_bg, self.join_menu_bg_rect)
        if self.is_lobby_joined:
            self.title_text.draw(surface)
        self.btn_groups.draw(surface)

        if not self.is_lobby_joined:
            surface.blit(self.ip_input_bg_image, self.ip_input_field.rect)
            self.ip_input_field.draw(surface)
            surface.blit(self.connection_btn.image, self.connection_btn.rect)
        else:
            self._draw_player_slots(surface)
            self.player_character_buttons.draw(surface)
            self.player_select_buttons.draw(surface)

        if self.connecting_status_text.text.strip():
            pygame.draw.rect(surface, (10, 18, 34, 230), self.join_alert_box_rect, border_radius=10)
            pygame.draw.rect(surface, (150, 165, 188), self.join_alert_box_rect, width=2, border_radius=10)
            self.connecting_status_text.rect.center = self.join_alert_box_rect.center
            self.connecting_status_text.draw(surface)

    def on_opening(self):
        # Register Join-specific client events.
        ReverbManager.IS_HOST = False

        # Add the event to the registry
        client_event_registry.add_event(self.on_room_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_player_character_update, "update_player_characters")
        client_event_registry.add_event(self.on_server_stop, "server_stop")
        client_event_registry.add_event(self.on_ip_not_found, "ip_not_found")
        client_event_registry.add_event(self.on_connection_unreachable, "connection_refused")
        client_event_registry.add_event(self.on_connected, "connection")
        client_event_registry.add_event(self.on_disconnect_btn, "disconnect")
        client_event_registry.add_event(self.on_connection_lost, "disconnection")

    def on_quitting(self):
        # Unregister events and reset all local Join caches.
        self.awaiting_join_response = False
        self.is_lobby_joined = False
        self.players_pseudos = []
        self._update_title_text()
        self.player_character_buttons.empty()
        self.player_select_buttons.empty()
        self.player_character_indices = {}
        self.local_character_preview_indices = {}
        self.character_label_texts = []
        self.local_pseudo = ""
        # Add the event to the registry
        client_event_registry.remove_event(self.on_room_error)
        client_event_registry.remove_event(self.on_players_pseudo_update)
        client_event_registry.remove_event(self.on_player_default_pseudo)
        client_event_registry.remove_event(self.on_player_character_update)
        client_event_registry.remove_event(self.on_server_stop)
        client_event_registry.remove_event(self.on_ip_not_found)
        client_event_registry.remove_event(self.on_connection_unreachable)
        client_event_registry.remove_event(self.on_connected)
        client_event_registry.remove_event(self.on_disconnect_btn)
        client_event_registry.remove_event(self.on_connection_lost)

    def _build_join_button_style(self, width: int, height: int):
        # Shared visual style for Join subpage buttons.
        default_surface = scale_surface_9_slice(self.blank_button_image, (width, height))
        hover_surface = default_surface.copy()
        click_surface = default_surface.copy()
        hover_surface.fill((24, 36, 58, 40), special_flags=pygame.BLEND_RGBA_ADD)
        click_surface.fill((0, 0, 0, 55), special_flags=pygame.BLEND_RGBA_SUB)
        return ("white", default_surface, "white", hover_surface, "white", click_surface)

    def _build_select_button_style(self, width: int, height: int):
        return self._build_join_button_style(width, height)

    def _update_title_text(self):
        # Lobby occupancy title.
        self.title_text.set_text(f"{len(self.players_pseudos)}/5 players")

    def _rebuild_character_label_texts(self):
        self.character_label_texts = []
        for _, slot_center in zip(self.players_pseudos, self._get_player_slot_centers()):
            self.character_label_texts.append(
                UIText("", FONT_PATH, self.join_ui_font_size, (slot_center.x, slot_center.y + 72),
                       align="center", color=(220, 230, 245), anchor="midtop")
            )

    def _is_local_player(self, pseudo: str) -> bool:
        return self.client.is_connected and pseudo.strip() == self.local_pseudo.strip()

    def _sync_local_preview_state(self):
        # Ensure local player has a preview index even before final selection.
        local_pseudo = self.local_pseudo.strip()
        if any(p.strip() == local_pseudo for p in
               self.players_pseudos) and local_pseudo not in self.local_character_preview_indices:
            self.local_character_preview_indices[local_pseudo] = self.player_character_indices.get(local_pseudo, 0)

    def _get_display_character_index(self, pseudo: str) -> int | None:
        p_strip = pseudo.strip()
        if self._is_local_player(p_strip):
            res = self.local_character_preview_indices.get(p_strip)
            if res is None:
                res = self.player_character_indices.get(p_strip, 0)
            return res
        return self.player_character_indices.get(p_strip)

    def _has_selected_character(self, pseudo: str) -> bool:
        return pseudo.strip() in self.player_character_indices

    def _is_character_taken_by_other(self, pseudo: str) -> bool:
        character_index = self._get_display_character_index(pseudo)
        if character_index is None:
            return False

        target_idx = int(character_index) % len(CHARACTER_OPTIONS)
        my_pseudo_clean = pseudo.strip()

        for other_pseudo, other_character_index in self.player_character_indices.items():
            if other_pseudo.strip() != my_pseudo_clean:
                other_idx = int(other_character_index) % len(CHARACTER_OPTIONS)
                if other_idx == target_idx:
                    return True
        return False

    def _should_draw_selected_overlay(self, pseudo: str) -> bool:
        return self._is_local_player(pseudo) and not self._has_selected_character(pseudo) \
            and self._is_character_taken_by_other(pseudo)

    def _draw_selected_overlay(self, surface: pygame.Surface, rect: pygame.Rect):
        # Draw cross marker when local preview conflicts with taken character.
        inset = 18
        start_a = (rect.left + inset, rect.top + inset)
        end_a = (rect.right - inset, rect.bottom - inset)
        start_b = (rect.right - inset, rect.top + inset)
        end_b = (rect.left + inset, rect.bottom - inset)
        pygame.draw.line(surface, (245, 245, 245), start_a, end_a, 10)
        pygame.draw.line(surface, (245, 245, 245), start_b, end_b, 10)

    def _rebuild_player_character_buttons(self):
        # Build triangle left/right arrows around the local player's character frame.
        self.player_character_buttons.empty()
        left_arrow_surface = build_triangle_arrow_surface(ARROW_BUTTON_SIZE, "left")
        right_arrow_surface = build_triangle_arrow_surface(ARROW_BUTTON_SIZE, "right")

        for player_name, slot_center in zip(self.players_pseudos, self._get_player_slot_centers()):
            if not self._is_local_player(player_name):
                continue
            if self._has_selected_character(player_name):
                continue
            self.player_character_buttons.add(
                UIButton((slot_center.x - ARROW_CENTER_OFFSET_X, slot_center.y + ARROW_CENTER_OFFSET_Y),
                         ARROW_BUTTON_SIZE, left_arrow_surface,
                         bg_color=(0, 0, 0, 0), bg_hover_color=(30, 60, 100, 45), bg_click_color=(140, 170, 210),
                         callback_pressed=self.on_player_character_arrow_btn,
                         callback_args=[player_name, -1], text_align="center")
            )
            self.player_character_buttons.add(
                UIButton((slot_center.x + ARROW_CENTER_OFFSET_X, slot_center.y + ARROW_CENTER_OFFSET_Y),
                         ARROW_BUTTON_SIZE, right_arrow_surface,
                         bg_color=(0, 0, 0, 0), bg_hover_color=(30, 60, 100, 45), bg_click_color=(140, 170, 210),
                         callback_pressed=self.on_player_character_arrow_btn,
                         callback_args=[player_name, 1], text_align="center")
            )

    def _rebuild_player_select_buttons(self):
        # Build Select/Unselect button for local player only.
        self.player_select_buttons.empty()

        for player_name, slot_center in zip(self.players_pseudos, self._get_player_slot_centers()):
            if not self._is_local_player(player_name):
                continue

            if self._has_selected_character(player_name):
                button_label = "Unselect"
                callback = self.on_unselect_character_btn
            else:
                if self._is_character_taken_by_other(player_name):
                    continue
                button_label = "Select"
                callback = self.on_select_character_btn

            self.player_select_buttons.add(
                UIButton((slot_center.x, slot_center.y + 150), (170, 56), button_label, FONT_PATH,
                         self.join_ui_font_size, *self._build_select_button_style(170, 56),
                         callback_pressed=callback, callback_args=[player_name],
                         text_align="center")
            )

    def _get_player_slot_centers(self) -> list[Vector2]:
        # Fixed spacing layout to prevent slot compression when player count grows.
        player_count = len(self.players_pseudos)
        if player_count == 0:
            return []

        slot_y = self.player_slots_rect.top + 120
        slot_spacing = PLAYER_SLOT_SPACING
        first_center_x = self.rect.centerx - (slot_spacing * (player_count - 1) / 2)
        return [
            Vector2(first_center_x + slot_spacing * index, slot_y)
            for index in range(player_count)
        ]

    def _draw_player_slots(self, surface: pygame.Surface):
        # Draw each player slot: frame, image/question mark and character label.
        if not self.players_pseudos:
            waiting_text = UIText("Waiting for players...", FONT_PATH, 42, self.player_slots_rect.center,
                                  align="center", color=self.join_text_color, anchor="center")
            waiting_text.draw(surface)
            return

        for player_name, slot_center in zip(
                self.players_pseudos,
                self._get_player_slot_centers()
        ):
            panel_rect = pygame.Rect(0, 0, int(self.slot_panel_size.x), int(self.slot_panel_size.y))
            panel_rect.center = (int(slot_center.x), int(slot_center.y))

            character_frame_rect = self.character_frame_image.get_rect(midtop=(panel_rect.centerx, panel_rect.top + 6))
            character_index = self._get_display_character_index(player_name)
            if character_index is None:
                question_mark = UIText("?", FONT_PATH, 64, Vector2(character_frame_rect.center) + Vector2(0, -36),
                                       align="center", color=(235, 240, 248), anchor="center")
                question_mark.draw(surface)
            else:
                character_id = CHARACTER_OPTIONS[character_index][0]
                character_rect = self.character_images[character_id].get_rect(
                    center=(character_frame_rect.centerx, character_frame_rect.centery - 30)
                )
                surface.blit(self.character_images[character_id], character_rect)
                if self._should_draw_selected_overlay(player_name):
                    # Apply offset to the cross marker too
                    cross_rect = character_frame_rect.copy()
                    cross_rect.y -= 30
                    self._draw_selected_overlay(surface, cross_rect)
            # Draw character name above the frame (UNCHANGED)
            character_name = "Not selected" if character_index is None else CHARACTER_OPTIONS[character_index][1]
            character_name_text = UIText(character_name, FONT_PATH, 30,
                                         (slot_center.x, character_frame_rect.top - 5),
                                         align="center", color=(220, 230, 245), anchor="midbottom")
            character_name_text.draw(surface)

            # Draw player pseudo below the frame (MOVED UP)
            player_pseudo_text = UIText(player_name, FONT_PATH, 30,
                                        (slot_center.x, character_frame_rect.bottom - 39),
                                        align="center", color="white", anchor="midtop")
            player_pseudo_text.draw(surface)

    def on_player_character_arrow_btn(self, pseudo: str, direction: int):
        p_strip = pseudo.strip()
        if not self._is_local_player(p_strip):
            return
        next_index = (self.local_character_preview_indices.get(p_strip, self.player_character_indices.get(p_strip, 0))
                      + direction) % len(CHARACTER_OPTIONS)
        self.local_character_preview_indices[p_strip] = next_index
        self._rebuild_character_label_texts()
        self._rebuild_player_select_buttons()

    def on_select_character_btn(self, pseudo: str):
        p_strip = pseudo.strip()
        if not self._is_local_player(p_strip) or not self.client.is_connected:
            return
        selected_index = self.local_character_preview_indices.get(p_strip,
                                                                  self.player_character_indices.get(p_strip, 0))
        self.client.send("set_character_selection", selected_index)

    def on_unselect_character_btn(self, pseudo: str):
        if not self._is_local_player(pseudo) or not self.client.is_connected:
            return
        self.client.send("clear_character_selection")


class HostMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect, timeout=5):
        super().__init__(manager)
        # Core visual/theme configuration for the Host subpage.

        self.timeout = timeout
        self.host_panel_shadow = (0, 0, 0)
        self.host_panel_border = (255, 255, 255)
        self.host_text_color = "white"
        self.host_ui_font_size = 44
        self.blank_button_image = pygame.image.load("assets/textures/play_menu_buttons/blank.bt.png").convert_alpha()

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()
        self.players_pseudos = []
        self.player_select_buttons = pygame.sprite.Group()
        self.player_character_buttons = pygame.sprite.Group()
        self.player_character_indices = {}
        self.local_character_preview_indices = {}
        self.character_label_texts = []
        self.local_pseudo = ""
        self.host_admin_key = ""
        self._lobby_character_ui_dirty = True

        self.host_menu_bg = pygame.image.load("assets/textures/ui/host_and_join_menus_background.png").convert_alpha()
        self.host_menu_bg = pygame.transform.smoothscale(self.host_menu_bg, self.rect.size)
        self.host_menu_bg_rect = self.host_menu_bg.get_rect()

        upper_anchor = UIAnchor(Vector2(self.rect.center) - (0, 275))

        self.title_text = UIText("0/5 players", FONT_PATH, 60, upper_anchor.actual, align="center",
                                 anchor="center", color=self.host_text_color)

        # Layout anchor for the lobby title and slots.
        upper_anchor.next_low_pos(55)

        lobby_row_top = upper_anchor.go_bottom_reset(48)
        self.player_slots_rect = pygame.Rect(0, 0, 1100, 250)
        self.player_slots_rect.midtop = (self.rect.centerx, int(lobby_row_top.y))
        self.player_name_y = self.player_slots_rect.top - 4

        self.character_images = {
            character_id: pygame.transform.scale(pygame.image.load(image_path).convert_alpha(), (120, 120))
            for character_id, _, image_path in CHARACTER_OPTIONS
        }
        self.character_frame_image = scale_surface_9_slice(self.blank_button_image, (180, 180))
        self.slot_panel_size = Vector2(180, 160)

        self.button_panel_rect = pygame.Rect(0, 0, 470, 175)
        self.button_panel_rect.midtop = (self.rect.centerx, self.player_slots_rect.bottom + 70)
        start_button_center_y = self.button_panel_rect.centery - 34
        copy_ip_button_center_y = self.button_panel_rect.centery + 34

        # Main Host actions: start the match, copy the LAN IP, and go back.
        self.btn_groups = pygame.sprite.Group()
        self.start_btn_enabled_style = self._build_host_button_style(220, 56)
        self.start_btn_disabled_style = self._build_disabled_button_style(220, 56)

        self.start_game_btn = UIButton(
            (self.button_panel_rect.centerx, start_button_center_y), (220, 56),
            "Start the game", FONT_PATH, self.host_ui_font_size, *self.start_btn_enabled_style,
            callback_pressed=self.on_start_game_btn, text_align="center"
        )
        self.copy_ip_btn = UIButton(
            (self.button_panel_rect.centerx, copy_ip_button_center_y), (220, 56),
            "Copy IP", FONT_PATH, self.host_ui_font_size, *self._build_host_button_style(220, 56),
            callback_pressed=self.on_copy_ip_btn, text_align="center"
        )
        # Back button for the host menu
        self.go_back_btn = build_play_menu_back_button(self.rect, self.on_quit_btn)

        self.btn_groups.add(self.start_game_btn)
        self.btn_groups.add(self.copy_ip_btn)
        self.btn_groups.add(self.go_back_btn)

        # Alert stack shared by connection/error and start-precondition messages.
        self.alert_box_size = (420, 42)
        self.alert_box_gap = 8
        self.alert_base_rect = pygame.Rect(0, 0, *self.alert_box_size)
        self.alert_base_rect.midtop = (self.button_panel_rect.centerx, self.button_panel_rect.bottom + 6)
        self.start_requirement_text = UIText(
            "All players must select a character",
            "assets/fonts/KiwiSoda.ttf",
            22,
            self.alert_base_rect.center,
            align="center",
            color=(240, 95, 95),
            anchor="center"
        )
        self.start_requirement_until_ms = 0

        self.connecting_status_text = UIText(
            "",
            "assets/fonts/KiwiSoda.ttf",
            22,
            self.alert_base_rect.center,
            align="center",
            color=(225, 235, 248),
            max_width=self.alert_box_size[0] - 32,
            anchor="center"
        )

        self.client = Client(port=PORT)

        self.serv_process = None
        self._refresh_start_button_state()

    def on_room_error(self, clt: socket.socket, error: str):
        # Generic server-side room error (shown in red).
        self.connecting_status_text.set_text_and_color(error, (240, 95, 95))
        self.connecting_status_text.set_reset_time(5)

    def on_players_pseudo_update(self, clt: socket.socket, pseudos: list[str]):
        # Refresh host lobby view whenever player roster changes.
        self.players_pseudos = [p.strip() for p in pseudos]
        self._update_title_text()
        self._sync_local_preview_state()
        self._rebuild_player_select_buttons()
        self._rebuild_player_character_buttons()
        self._refresh_start_button_state()
        self._lobby_character_ui_dirty = True

    def on_player_character_update(self, clt: socket.socket, player_character_indices: dict[str, int]):
        # Refresh host lobby view whenever character selections change.
        self.player_character_indices = {
            pseudo.strip(): int(index) % len(CHARACTER_OPTIONS)
            for pseudo, index in player_character_indices.items()
        }
        self._sync_local_preview_state()
        self._rebuild_character_label_texts()
        self._rebuild_player_character_buttons()
        self._rebuild_player_select_buttons()
        self._refresh_start_button_state()
        self._lobby_character_ui_dirty = True

    def on_player_default_pseudo(self, clt: socket.socket, pseudo: str):
        self.local_pseudo = pseudo.strip()[:MAX_GAMERTAG_LENGTH]
        self._update_title_text()
        self._sync_local_preview_state()
        self._rebuild_character_label_texts()
        self._rebuild_player_character_buttons()
        self._rebuild_player_select_buttons()
        self._lobby_character_ui_dirty = True

    def _rebuild_character_label_texts(self):
        self.character_label_texts = []
        for _, slot_center in zip(self.players_pseudos, self._get_player_slot_centers()):
            self.character_label_texts.append(
                UIText("", FONT_PATH, self.host_ui_font_size, (slot_center.x, slot_center.y + 72),
                       align="center", color=(220, 230, 245), anchor="midtop")
            )

    def _is_local_player(self, pseudo: str) -> bool:
        return self.client.is_connected and pseudo.strip() == self.local_pseudo.strip()

    def _sync_local_preview_state(self):
        local_pseudo = self.local_pseudo.strip()
        if any(p.strip() == local_pseudo for p in
               self.players_pseudos) and local_pseudo not in self.local_character_preview_indices:
            self.local_character_preview_indices[local_pseudo] = self.player_character_indices.get(local_pseudo, 0)

    def _get_display_character_index(self, pseudo: str) -> int | None:
        p_strip = pseudo.strip()
        if self._is_local_player(p_strip):
            res = self.local_character_preview_indices.get(p_strip)
            if res is None:
                res = self.player_character_indices.get(p_strip, 0)
            return res
        return self.player_character_indices.get(p_strip)

    def _has_selected_character(self, pseudo: str) -> bool:
        return pseudo.strip() in self.player_character_indices

    def _is_character_taken_by_other(self, pseudo: str) -> bool:
        character_index = self._get_display_character_index(pseudo)
        if character_index is None:
            return False

        target_idx = int(character_index) % len(CHARACTER_OPTIONS)
        my_pseudo_clean = pseudo.strip()

        for other_pseudo, other_character_index in self.player_character_indices.items():
            if other_pseudo.strip() != my_pseudo_clean:
                other_idx = int(other_character_index) % len(CHARACTER_OPTIONS)
                if other_idx == target_idx:
                    return True
        return False

    def _should_draw_selected_overlay(self, pseudo: str) -> bool:
        return self._is_local_player(pseudo) and not self._has_selected_character(pseudo) \
            and self._is_character_taken_by_other(pseudo)

    def _draw_selected_overlay(self, surface: pygame.Surface, rect: pygame.Rect):
        # Draw cross marker when local preview conflicts with taken character.
        inset = 30
        start_a = (rect.left + inset, rect.top + inset)
        end_a = (rect.right - inset, rect.bottom - inset)
        start_b = (rect.right - inset, rect.top + inset)
        end_b = (rect.left + inset, rect.bottom - inset)
        pygame.draw.line(surface, (245, 245, 245), start_a, end_a, 10)
        pygame.draw.line(surface, (245, 245, 245), start_b, end_b, 10)

    def _rebuild_player_select_buttons(self):
        # Build Select/Unselect button for local player only.
        self.player_select_buttons.empty()

        for player_name, slot_center in zip(self.players_pseudos, self._get_player_slot_centers()):
            if not self._is_local_player(player_name):
                continue

            if self._has_selected_character(player_name):
                button_label = "Unselect"
                callback = self.on_unselect_character_btn
            else:
                if self._is_character_taken_by_other(player_name):
                    continue
                button_label = "Select"
                callback = self.on_select_character_btn

            self.player_select_buttons.add(
                UIButton((slot_center.x, slot_center.y + 150), (170, 56), button_label, FONT_PATH,
                         self.host_ui_font_size, *self._build_select_button_style(170, 56),
                         callback_pressed=callback, callback_args=[player_name],
                         text_align="center")
            )

    def _rebuild_player_character_buttons(self):
        # Build triangle left/right arrows around local player's character frame.
        self.player_character_buttons.empty()
        left_arrow_surface = build_triangle_arrow_surface(ARROW_BUTTON_SIZE, "left")
        right_arrow_surface = build_triangle_arrow_surface(ARROW_BUTTON_SIZE, "right")

        for player_name, slot_center in zip(self.players_pseudos, self._get_player_slot_centers()):
            if not self._is_local_player(player_name):
                continue
            if self._has_selected_character(player_name):
                continue
            self.player_character_buttons.add(
                UIButton((slot_center.x - ARROW_CENTER_OFFSET_X, slot_center.y + ARROW_CENTER_OFFSET_Y),
                         ARROW_BUTTON_SIZE, left_arrow_surface,
                         bg_color=(0, 0, 0, 0), bg_hover_color=(30, 60, 100, 45), bg_click_color=(140, 170, 210),
                         callback_pressed=self.on_player_character_arrow_btn,
                         callback_args=[player_name, -1],
                         text_align="center")
            )
            self.player_character_buttons.add(
                UIButton((slot_center.x + ARROW_CENTER_OFFSET_X, slot_center.y + ARROW_CENTER_OFFSET_Y),
                         ARROW_BUTTON_SIZE, right_arrow_surface,
                         bg_color=(0, 0, 0, 0), bg_hover_color=(30, 60, 100, 45), bg_click_color=(140, 170, 210),
                         callback_pressed=self.on_player_character_arrow_btn,
                         callback_args=[player_name, 1],
                         text_align="center")
            )

    def _build_host_button_style(self, width: int, height: int):
        # Shared visual style for Host subpage buttons.
        default_surface = scale_surface_9_slice(self.blank_button_image, (width, height))
        hover_surface = default_surface.copy()
        click_surface = default_surface.copy()
        hover_surface.fill((24, 36, 58, 40), special_flags=pygame.BLEND_RGBA_ADD)
        click_surface.fill((0, 0, 0, 55), special_flags=pygame.BLEND_RGBA_SUB)
        return ("white", default_surface, "white", hover_surface, "white", click_surface)

    def _build_disabled_button_style(self, width: int, height: int):
        default_surface = scale_surface_9_slice(self.blank_button_image, (width, height))
        default_surface.fill((75, 75, 75, 120), special_flags=pygame.BLEND_RGBA_SUB)
        text_color = (170, 170, 170)
        return (text_color, default_surface, text_color, default_surface, text_color, default_surface)

    def _build_select_button_style(self, width: int, height: int):
        return self._build_host_button_style(width, height)

    def _all_players_selected_character(self) -> bool:
        # Host can only start when every connected player selected one character.
        if not self.players_pseudos:
            return False
        return all(pseudo in self.player_character_indices for pseudo in self.players_pseudos)

    def _has_one_vampire_selected(self) -> bool:
        return sum(
            int(index) % len(CHARACTER_OPTIONS) == VAMPIRE_CHARACTER_INDEX
            for pseudo, index in self.player_character_indices.items()
            if pseudo in self.players_pseudos
        ) == 1

    def _is_start_game_allowed(self) -> bool:
        return (
                self.client.is_connected
                and self._all_players_selected_character()
                and self._has_one_vampire_selected()
        )

    def _show_start_requirement_message(self):
        # Temporary alert timer for start precondition message.
        self.start_requirement_until_ms = pygame.time.get_ticks() + 2500

    def _is_alert_text_visible(self, alert_text: UIText) -> bool:
        return bool(alert_text.text.strip())

    def _draw_alert_box(self, surface: pygame.Surface, rect: pygame.Rect, alert_text: UIText):
        pygame.draw.rect(surface, (10, 18, 34, 230), rect, border_radius=10)
        pygame.draw.rect(surface, (150, 165, 188), rect, width=2, border_radius=10)
        alert_text.rect.center = rect.center
        alert_text.draw(surface)

    def _refresh_start_button_state(self):
        # Dynamically switch Start button visuals between enabled/disabled styles.
        if self._is_start_game_allowed():
            style = self.start_btn_enabled_style
        else:
            style = self.start_btn_disabled_style

        (self.start_game_btn.text_color,
         self.start_game_btn._bg_default_surface,
         self.start_game_btn.text_hover_color,
         self.start_game_btn._bg_hover_surface,
         self.start_game_btn.text_click_color,
         self.start_game_btn._bg_click_surface) = style
        self.start_game_btn._render_state(self.start_game_btn._bg_default_surface, self.start_game_btn.text_color)

    def _update_title_text(self):
        self.title_text.set_text(f"{len(self.players_pseudos)}/5 players")

    def _get_player_slot_centers(self) -> list[Vector2]:
        # Fixed spacing layout to prevent slot compression when player count grows.
        player_count = len(self.players_pseudos)
        if player_count == 0:
            return []

        slot_y = self.player_slots_rect.top + 120
        slot_spacing = PLAYER_SLOT_SPACING
        first_center_x = self.rect.centerx - (slot_spacing * (player_count - 1) / 2)
        return [
            Vector2(first_center_x + slot_spacing * index, slot_y)
            for index in range(player_count)
        ]

    def _draw_player_slots(self, surface: pygame.Surface):
        # Draw each player slot: frame, image/question mark and character label.
        if not self.players_pseudos:
            waiting_text = UIText("Waiting for players...", FONT_PATH, 42, self.player_slots_rect.center,
                                  align="center", color=self.host_text_color, anchor="center")
            waiting_text.draw(surface)
            return

        for player_name, slot_center in zip(
                self.players_pseudos,
                self._get_player_slot_centers()
        ):
            panel_rect = pygame.Rect(0, 0, int(self.slot_panel_size.x), int(self.slot_panel_size.y))
            panel_rect.center = (int(slot_center.x), int(slot_center.y))

            character_frame_rect = self.character_frame_image.get_rect(midtop=(panel_rect.centerx, panel_rect.top + 6))
            character_index = self._get_display_character_index(player_name)
            if character_index is None:
                question_mark = UIText("?", FONT_PATH, 64, Vector2(character_frame_rect.center) + Vector2(0, -36),
                                       align="center", color=(235, 240, 248), anchor="center")
                question_mark.draw(surface)
            else:
                character_id = CHARACTER_OPTIONS[character_index][0]
                character_rect = self.character_images[character_id].get_rect(
                    center=(character_frame_rect.centerx, character_frame_rect.centery - 30)
                )
                surface.blit(self.character_images[character_id], character_rect)
                if self._should_draw_selected_overlay(player_name):
                    # Apply offset to the cross marker too
                    cross_rect = character_frame_rect.copy()
                    cross_rect.y -= 30
                    self._draw_selected_overlay(surface, cross_rect)
            # Draw character name above the frame (UNCHANGED)
            character_name = "Not selected" if character_index is None else CHARACTER_OPTIONS[character_index][1]
            character_name_text = UIText(character_name, FONT_PATH, 30,
                                         (slot_center.x, character_frame_rect.top - 5),
                                         align="center", color=(220, 230, 245), anchor="midbottom")
            character_name_text.draw(surface)

            # Draw player pseudo below the frame (MOVED UP)
            player_pseudo_text = UIText(player_name, FONT_PATH, 30,
                                        (slot_center.x, character_frame_rect.bottom - 39),
                                        align="center", color="white", anchor="midtop")
            player_pseudo_text.draw(surface)

    def on_player_character_arrow_btn(self, pseudo: str, direction: int):
        p_strip = pseudo.strip()
        if not self._is_local_player(p_strip):
            return
        next_index = (self.local_character_preview_indices.get(p_strip, self.player_character_indices.get(p_strip, 0))
                      + direction) % len(CHARACTER_OPTIONS)
        self.local_character_preview_indices[p_strip] = next_index
        self._rebuild_character_label_texts()
        self._rebuild_player_select_buttons()

    def on_select_character_btn(self, pseudo: str):
        p_strip = pseudo.strip()
        if not self._is_local_player(p_strip) or not self.client.is_connected:
            return
        selected_index = self.local_character_preview_indices.get(p_strip,
                                                                  self.player_character_indices.get(p_strip, 0))
        self.client.send("set_character_selection", selected_index)

    def on_unselect_character_btn(self, pseudo: str):
        if not self._is_local_player(pseudo) or not self.client.is_connected:
            return
        self.client.send("clear_character_selection")

    def _draw_button_panel(self, surface: pygame.Surface):
        return

    def on_quit_btn(self):
        self.manager.quit_menu()

    def on_connection_unreachable(self, clt):
        # Host-side connection error (local server unavailable).
        self.connecting_status_text.set_text_and_color("Server Unreachable: Go back and restart the server!",
                                                       (240, 95, 95))
        self.connecting_status_text.set_reset_time(5)

    def on_connected(self, clt):
        # Host client connected: join lobby and expose host controls.
        self.connecting_status_text.set_text_and_color("CONNECTED!", self.host_text_color)
        self.connecting_status_text.set_reset_time(5)
        ReverbManager.IS_HOST = True
        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client
        # The host authenticates with the same random key used to start the local server.
        self.client.send("host_joining_lobby", self.host_admin_key)
        self._refresh_start_button_state()

    def on_opening(self):
        # Register Host events, spawn server process, then connect client.

        # Add the event to the registry
        client_event_registry.add_event(self.on_room_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_player_character_update, "update_player_characters")
        client_event_registry.add_event(self.on_connection_unreachable, "connection_refused")
        client_event_registry.add_event(self.on_connected, "connection")

        # Start the server
        self.host_admin_key = str(random.randint(1000, 9999))

        IS_EXE = getattr(sys, "frozen", False)  # Check if this is the build version
        if not IS_EXE:
            # Use the same python as the launcher to start the server
            self.serv_process = subprocess.Popen([sys.executable, "-m", "src.server", self.host_admin_key],
                                                 creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            base_dir = os.path.dirname(sys.executable)
            # Use the .venv/Scripts/python.exe created by build.ps1
            python_exe = os.path.join(base_dir, ".venv", "Scripts", "python.exe")
            
            if os.path.exists(python_exe):
                self.serv_process = subprocess.Popen([python_exe, "-m", "src.server", self.host_admin_key],
                                                     creationflags=subprocess.CREATE_NEW_CONSOLE, cwd=base_dir)
            else:
                # Last resort fallback
                python_exe_internal = os.path.join(base_dir, "_internal", "python.exe")
                if os.path.exists(python_exe_internal):
                     self.serv_process = subprocess.Popen([python_exe_internal, "-m", "src.server", self.host_admin_key],
                                                     creationflags=subprocess.CREATE_NEW_CONSOLE, cwd=base_dir)
                else:
                    server_path = os.path.join(base_dir, "src", "server.py")
                    self.serv_process = start_distant(server_path, self.host_admin_key)

        # threading.Thread(target=lambda : (time.sleep(0.5), self.client.connect()), daemon=True).start()

        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client
        Launcher.print_launcher(f"Trying connection n {self.timeout} time!")
        threading.Thread(target=try_to_connect, args=(self.client, self.timeout), daemon=True).start()

    def on_quitting(self):
        # Full host cleanup: disconnect client, stop server, clear local state.
        ReverbManager.IS_HOST = False
        self.client.disconnect()
        if self.serv_process:
            try:
                self.serv_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                warn("THE SERVER FAILED TO EXIT ON HIS OWN! KILLING THE SERVER...")
                stop_subprocess(self.serv_process)
            self.serv_process = None
        self.connecting_status_text.set_text("")
        self.local_pseudo = ""
        self.host_admin_key = ""
        self.players_pseudos = []
        self._update_title_text()
        self.player_select_buttons.empty()
        self.player_character_buttons.empty()
        self.player_character_indices = {}
        self.local_character_preview_indices = {}
        self.character_label_texts = []
        self.start_requirement_until_ms = 0
        self._refresh_start_button_state()
        self._lobby_character_ui_dirty = True

        ReverbManager.REVERB_SIDE = None
        ReverbManager.REVERB_CONNECTION = None

        # Remove all the events
        client_event_registry.remove_event(self.on_room_error)
        client_event_registry.remove_event(self.on_players_pseudo_update)
        client_event_registry.remove_event(self.on_player_default_pseudo)
        client_event_registry.remove_event(self.on_player_character_update)
        client_event_registry.remove_event(self.on_connection_unreachable)
        client_event_registry.remove_event(self.on_connected)

    def on_start_game_btn(self):
        # Send start request only when preconditions are met.
        if not self._is_start_game_allowed():
            self._show_start_requirement_message()
            return
        if self.client.is_connected:
            Launcher.print_launcher("Starting the game...")
            self.client.send("start_game")
        else:
            Launcher.print_launcher("Server not started ! Or server crash...")
            self.connecting_status_text.set_text_and_color(
                "The client is not connected. The server is not open yet or it crashed!\n"
                "Press go back and then host again!", (240, 95, 95))
            self.connecting_status_text.set_reset_time(5)

    def on_copy_ip_btn(self):
        # Copy the address joined players must paste in the Join menu IP field.
        ip_address = get_multiplayer_host_ip()
        if copy_text_to_clipboard(ip_address):
            self.connecting_status_text.set_text_and_color(f"Copied IP: {ip_address}", (225, 235, 248))
        else:
            self.connecting_status_text.set_text_and_color(f"Copy failed. IP: {ip_address}", (240, 95, 95))
        self.connecting_status_text.set_reset_time(5)

    def handle_event(self, event):
        # Route inputs to host controls and apply disabled Start-button behavior.
        super().handle_event(event)
        if event.type == pygame.QUIT and self.serv_process:
            self.on_quitting()
        if self._is_start_game_allowed():
            self.start_game_btn.update(event)
        else:
            self._refresh_start_button_state()
            if self.start_game_btn.is_btn_pressed(event):
                self._show_start_requirement_message()
        self.go_back_btn.update(event)
        self.copy_ip_btn.update(event)
        self.player_select_buttons.update(event)
        self.player_character_buttons.update(event)

        if event.type == pygame.USEREVENT and hasattr(event, "attr") and event.attr.get("type") == "CLIENT_CONNECTION_TIMEOUT":
            Launcher.print_launcher("The server reach is maximum tried !")
            self.connecting_status_text.set_text_and_color("TIMEOUT: The client reach is maximum tried !",
                                                           (240, 95, 95))
            self.connecting_status_text.set_reset_time(5)

    def update(self):
        if self._lobby_character_ui_dirty:
            self._lobby_character_ui_dirty = False
            self._update_title_text()
            self._sync_local_preview_state()
            self._rebuild_character_label_texts()
            self._rebuild_player_character_buttons()
            self._rebuild_player_select_buttons()
            self._refresh_start_button_state()

    def draw(self, surface: pygame.Surface):
        # Draw host lobby with stacked alert boxes.
        surface.blit(self.host_menu_bg, self.host_menu_bg_rect)
        self.title_text.draw(surface)
        self._draw_player_slots(surface)
        self._draw_button_panel(surface)
        self.btn_groups.draw(surface)
        status_alert_visible = self._is_alert_text_visible(self.connecting_status_text)
        requirement_alert_visible = (
                pygame.time.get_ticks() < self.start_requirement_until_ms and not self._is_start_game_allowed()
        )

        if status_alert_visible:
            self._draw_alert_box(surface, self.alert_base_rect, self.connecting_status_text)
        if requirement_alert_visible:
            requirement_rect = self.alert_base_rect.copy()
            if status_alert_visible:
                requirement_rect.y += requirement_rect.height + self.alert_box_gap
            self._draw_alert_box(surface, requirement_rect, self.start_requirement_text)
        self.player_character_buttons.draw(surface)
        self.player_select_buttons.draw(surface)


class OptionsMenu(Menu):
    VIEW_OPTIONS = "options"
    VIEW_AUDIO = "audio"

    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect
        self.view = self.VIEW_OPTIONS
        self.options_ui_font_size = 44
        self.blank_button_image = pygame.image.load("assets/textures/play_menu_buttons/blank.bt.png").convert_alpha()

        bg_image_path = "assets/textures/ui/credit_menu_background.jpg"
        self.bg_image = pygame.image.load(bg_image_path).convert_alpha()
        self.bg_rect = self.bg_image.get_rect()

        # Center X for main buttons.
        center_x = self.rect.centerx
        start_y = self.rect.centery - 220

        # 16:9 ratio
        self.screen_sizes = [[3840, 2160], [1920, 1080], [1280, 720], [1024, 768], [800, 600], [640, 480]]
        self.screen_size_index = self.screen_sizes.index(SETTINGS.screen_size)

        # This button opens the audio sliders without leaving the main options menu.
        self.music_and_sound_btn = UIButton((center_x, start_y), (380, 60), "Music and Sounds",
                                            FONT_PATH,
                                            self.options_ui_font_size, *self._build_option_button_style(380, 60),
                                            callback_pressed=self.open_audio_options, text_align="center")

        self.screen_size_btn = UIButton((center_x, start_y + 70), (300, 60),
                                        "x".join(list(map(str, SETTINGS.screen_size))),
                                        FONT_PATH,
                                        self.options_ui_font_size, *self._build_option_button_style(300, 60),
                                        callback_pressed=self.on_screen_size_btn, text_align="center")

        self.fullscreen_btn = UIButton((center_x, start_y + 140), (350, 60),
                                       f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}", FONT_PATH,
                                       self.options_ui_font_size,
                                       *self._build_option_button_style(350, 60),
                                       callback_pressed=self.on_fullscreen_btn, text_align="center")

        # Key Bind Btns - 2 per line, centered as a tighter block.
        binds_y = start_y + 210
        row_gap = 62
        col_offset = 180  # Distance from center for each column

        # Row 1: Up / Down
        self.up_key_btn = UIButton((center_x - col_offset, binds_y), (250, 60),
                                   f"Up: {SETTINGS.key_binds['up'].upper()}",
                                   FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(250, 60),
                                   callback_pressed=self.on_key_set_btn,
                                   callback_args=["up"], text_align="center")

        self.down_key_btn = UIButton((center_x + col_offset, binds_y), (250, 60),
                                     f"Down: {SETTINGS.key_binds['down'].upper()}",
                                     FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(250, 60),
                                     callback_pressed=self.on_key_set_btn, callback_args=["down"],
                                     text_align="center")

        # Row 2: Left / Right
        self.left_key_btn = UIButton((center_x - col_offset, binds_y + row_gap), (250, 60),
                                     f"Left: {SETTINGS.key_binds['left'].upper()}",
                                     FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(250, 60),
                                     callback_pressed=self.on_key_set_btn,
                                     callback_args=["left"], text_align="center")

        self.right_key_btn = UIButton((center_x + col_offset, binds_y + row_gap), (250, 60),
                                      f"Right: {SETTINGS.key_binds['right'].upper()}",
                                      FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(250, 60),
                                      callback_pressed=self.on_key_set_btn,
                                      callback_args=["right"], text_align="center")

        # Row 3: Interact / Attack
        self.interact_key_btn = UIButton((center_x - col_offset, binds_y + row_gap * 2), (280, 60),
                                         f"Interact: {SETTINGS.key_binds['interact'].upper()}",
                                         FONT_PATH, self.options_ui_font_size,
                                         *self._build_option_button_style(280, 60),
                                         callback_pressed=self.on_key_set_btn,
                                         callback_args=["interact"], text_align="center")

        self.attack_key_btn = UIButton((center_x + col_offset, binds_y + row_gap * 2), (280, 60),
                                       f"Attack: {SETTINGS.key_binds['attack'].upper()}",
                                       FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(280, 60),
                                       callback_pressed=self.on_key_set_btn,
                                       callback_args=["attack"], text_align="center")

        # Row 4: Revive / Dash
        self.revive_key_btn = UIButton((center_x - col_offset, binds_y + row_gap * 3), (280, 60),
                                       f"Revive: {SETTINGS.key_binds['revive'].upper()}",
                                       FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(280, 60),
                                       callback_pressed=self.on_key_set_btn,
                                       callback_args=["revive"], text_align="center")

        self.dash_key_btn = UIButton((center_x + col_offset, binds_y + row_gap * 3), (280, 60),
                                     f"Dash: {SETTINGS.key_binds['dash'].upper()}",
                                     FONT_PATH, self.options_ui_font_size, *self._build_option_button_style(280, 60),
                                     callback_pressed=self.on_key_set_btn,
                                     callback_args=["dash"], text_align="center")

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(self.music_and_sound_btn)
        self.btn_groups.add(self.fullscreen_btn)
        self.btn_groups.add(self.up_key_btn)
        self.btn_groups.add(self.down_key_btn)
        self.btn_groups.add(self.left_key_btn)
        self.btn_groups.add(self.right_key_btn)
        self.btn_groups.add(self.interact_key_btn)
        self.btn_groups.add(self.screen_size_btn)
        self.btn_groups.add(self.attack_key_btn)
        self.btn_groups.add(self.revive_key_btn)
        self.btn_groups.add(self.dash_key_btn)

        # Back button for the options menu
        self.btn_groups.add(build_play_menu_back_button(self.rect, self.manager.quit_menu))

        # Audio controls live in their own group so only the visible submenu receives input.
        self.audio_btn_groups = pygame.sprite.Group()
        self.audio_slider_groups = pygame.sprite.Group()
        self.master_volume_slider = UISlider((center_x, self.rect.centery - 120), (560, 90),
                                             "Master Volume", SETTINGS.volume_settings["master"],
                                             FONT_PATH, 36, self.on_volume_slider_changed, ["master"])
        self.sound_effects_slider = UISlider((center_x, self.rect.centery), (560, 90),
                                             "Sound Effects", SETTINGS.volume_settings["sound_effects"],
                                             FONT_PATH, 36, self.on_volume_slider_changed, ["sound_effects"])
        self.music_volume_slider = UISlider((center_x, self.rect.centery + 120), (560, 90),
                                            "Music", SETTINGS.volume_settings["music"],
                                            FONT_PATH, 36, self.on_volume_slider_changed, ["music"])
        self.audio_slider_groups.add(self.master_volume_slider, self.sound_effects_slider, self.music_volume_slider)
        # Use the same image back button and placement as the main options menu.
        self.audio_btn_groups.add(build_play_menu_back_button(self.rect, self.open_main_options))

        self.lesson_for_key: bool = False
        self.key_type_to_set: str = ""

    def _get_display_flags(self):
        flags = pygame.DOUBLEBUF | pygame.HWSURFACE
        if SETTINGS.fullscreen:
            flags |= pygame.FULLSCREEN
        return flags

    def _build_option_button_style(self, width: int, height: int):
        default_surface = scale_surface_9_slice(self.blank_button_image, (width, height))
        hover_surface = default_surface.copy()
        click_surface = default_surface.copy()
        hover_surface.fill((24, 36, 58, 40), special_flags=pygame.BLEND_RGBA_ADD)
        click_surface.fill((0, 0, 0, 55), special_flags=pygame.BLEND_RGBA_SUB)
        return ("white", default_surface, "white", hover_surface, "white", click_surface)

    def on_screen_size_btn(self):
        self.screen_size_index = (self.screen_size_index + 1) % len(self.screen_sizes)
        size = self.screen_sizes[self.screen_size_index]
        SETTINGS.screen_size = size
        self.screen_size_btn.text.set_text("x".join(map(str, size)))

    def on_key_set_btn(self, key_type):
        self.key_type_to_set = key_type
        self.lesson_for_key = True

    def on_fullscreen_btn(self):
        SETTINGS.fullscreen = not SETTINGS.fullscreen
        self.fullscreen_btn.text.set_text(f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}")

    def open_audio_options(self):
        # Switch to the audio submenu without closing the options menu.
        self.view = self.VIEW_AUDIO
        self.lesson_for_key = False

    def open_main_options(self):
        # Return from audio sliders to the normal options buttons.
        self.view = self.VIEW_OPTIONS
        self.lesson_for_key = False

    def on_volume_slider_changed(self, value: float, volume_type: str):
        # Store the slider value immediately and apply music volume while music is playing.
        SETTINGS.set_volume(volume_type, value)
        MusicManager.apply_music_volume()
        SoundManager.apply_sound_effects_volume()

    def on_opening(self):
        # Always reopen on the main options screen rather than the nested audio submenu.
        self.open_main_options()

    def on_quitting(self):
        SETTINGS.save_settings()

    def handle_event(self, event):
        if self.view == self.VIEW_AUDIO:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.open_main_options()
                return
            self.audio_slider_groups.update(event)
            self.audio_btn_groups.update(event)
            return

        super().handle_event(event)

        if self.lesson_for_key and event.type == pygame.KEYDOWN:
            print("lesson for key: ", pygame.key.name(event.key).upper())
            if self.key_type_to_set == "up":
                self.up_key_btn.text.set_text(f"Up: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["up"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "down":
                self.down_key_btn.text.set_text(f"Down: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["down"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "left":
                self.left_key_btn.text.set_text(f"Left: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["left"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "right":
                self.right_key_btn.text.set_text(f"Right: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["right"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "interact":
                self.interact_key_btn.text.set_text(f"Interact: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["interact"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "attack":
                self.attack_key_btn.text.set_text(f"Attack: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["attack"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "revive":
                self.revive_key_btn.text.set_text(f"Revive: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["revive"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "dash":
                self.dash_key_btn.text.set_text(f"Dash: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["dash"] = pygame.key.name(event.key)

            self.lesson_for_key = False

        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.blit(self.bg_image, self.bg_rect)
        if self.view == self.VIEW_AUDIO:
            self.audio_slider_groups.draw(surface)
            self.audio_btn_groups.draw(surface)
        else:
            self.btn_groups.draw(surface)


class PlayMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect
        self.manager = manager

        # Load the video
        self.play_menu_video = Video("assets/videos/play-menu-background-video.mp4")
        self.play_menu_video_rect = self.play_menu_video.image.get_rect()

        anchor = UIAnchor(self.rect.center + Vector2(200, -300))

        join_img = pygame.image.load("assets/textures/play_menu_buttons/join_bt.png")
        host_img = pygame.image.load("assets/textures/play_menu_buttons/host_bt.png")

        join_img = pygame.transform.smoothscale(join_img, (500, 300)).convert_alpha()
        host_img = pygame.transform.smoothscale(host_img, (500, 300)).convert_alpha()

        # BUTTON
        # HOST
        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(anchor.actual, (500, 300), host_img, callback_pressed=self.on_host_btn, *PLAY_MENU_IMAGE_BTN_STYLE)
        )
        # JOIN
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(400), (500, 350), join_img, callback_pressed=self.on_join_btn,
                     *PLAY_MENU_IMAGE_BTN_STYLE)
        )
        # Back button for the play menu
        self.btn_groups.add(build_play_menu_back_button(self.rect, self.manager.quit_menu))

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def on_host_btn(self):
        self.manager.set_menu("host")

    def on_join_btn(self):
        self.manager.set_menu("join")

    def on_quitting(self):
        self.play_menu_video.stop()

    def on_opening(self):
        self.play_menu_video.play()

    def draw(self, surface: pygame.Surface):
        surface.blit(self.play_menu_video.image, self.play_menu_video_rect)

        self.btn_groups.draw(surface)


class Launcher:
    is_launched = False
    launch_the_game = False

    def __init__(self, screen_size=(1920, 1080)):
        self.screen_size = screen_size
        self.clock = pygame.time.Clock()
        self.screen: pygame.Surface = None
        self.rect = None
        self.color_style = None
        self.pending_main_menu_error = ""

        Launcher.print_launcher("Launcher is init!")

    @staticmethod
    def print_launcher(msg):
        """
        - Print a message with the Launcher style
        :param msg: The message
        """
        print(f"{Back.LIGHTMAGENTA_EX + Fore.RED}[{Fore.RESET}LAUNCHER{Fore.RED}]{Style.RESET_ALL} {msg}")

    def start(self):
        """
        Call to start the Launcher
        """
        while True:
            result = self._main()
            if result != "launch_game":
                break

            self.menu_manager = None
            Launcher.print_launcher("Launching the game...")
            # Stop the looping launcher music before gameplay starts.
            MusicManager.stop()

            menu, main_menu_error = start_game()
            if menu != "main_menu":
                Launcher.print_launcher(
                    "The game is closed and you are not trying to get back to the main menu.\n"
                    "Closing the launcher!")
                break
            Launcher.print_launcher(f"Game closed, menu: {menu}, error: {main_menu_error}")
            self.pending_main_menu_error = main_menu_error
            Launcher.launch_the_game = False
            Launcher.is_launched = False

    def loading_screen(self, screen: pygame.surface.Surface, text: str = "Loading..."):
        screen.fill("black")
        text = UIText("Loading...", FONT_PATH, 80, screen.get_rect().center, anchor="center", color="white")
        text.draw(screen)
        pygame.display.flip()

    def _main(self):
        """
        Main loop of the Launcher
        """
        Launcher.is_launched = True
        # , pygame.FULLSCREEN) TODO: Add that to make it fullscreen but for the moment just dont do it for dev
        self.screen = pygame.display.set_mode(self.screen_size)
        pygame.display.set_caption("Haunted Spot: Launcher")
        self.rect = self.screen.get_rect()
        # Start the launcher music once here so changing menus does not restart it.
        MusicManager.start_launcher_music()

        # Open the loading screen
        self.loading_screen(self.screen)

        self.menu_manager = MenuManager()
        Launcher.print_launcher("Loading menus...")
        main_menu_error = self.pending_main_menu_error
        self.pending_main_menu_error = ""
        self.menu_manager.add_menu("main", MainMenu(self.menu_manager, self.screen.get_rect(), main_menu_error))
        self.menu_manager.add_menu("options", OptionsMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("credit", CreditMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("quit", QuitMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("join", JoinMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("host", HostMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("play", PlayMenu(self.menu_manager, self.screen.get_rect()))
        Launcher.print_launcher("Menus loaded!")

        self.menu_manager.set_default("main")
        self.menu_manager.set_menu("main")

        while Launcher.is_launched:
            for event in pygame.event.get():
                self.menu_manager.handle_event(event)
                if event.type == pygame.QUIT:
                    Launcher.is_launched = False

            self.menu_manager.update()
            self.menu_manager.draw(self.screen)

            self.clock.tick(60)
            pygame.display.flip()

        Launcher.print_launcher("Goodbye! See you later!")

        if Launcher.launch_the_game:
            return "launch_game"
        else:
            Launcher.print_launcher("The game is not launched!")
            return "quit"


launcher = Launcher()
launcher.start()
