import pygame
from colorama import Fore, Back, Style
from pygame import Vector2

COLOR_STYLE_BTN = ("white", (13, 19, 33), "white", (62, 92, 118), "white", (29, 45, 68))
TITLE_COLOR  = 102, 21, 21
TITLE_FONT_PATH = "./ressources/fonts/unutterable-regular.ttf"
NORMAL_FONT_PATH = "./ressources/fonts/black-pixel.ttf"


def get_center_text_pos(text_surface: pygame.Surface):
    rect = text_surface.get_rect()
    return Vector2(rect.bottomright) / 2


def blit_on_multiple_lines(surface: pygame.Surface, start_pos: Vector2, font: pygame.font.Font, text: str,
                           color: str | tuple[int, int, int] = "white", space=5):
    y_offset = 0
    for l in text.split("\n"):
        surface_text = font.render(l, True, color)
        surface.blit(surface_text, start_pos - Vector2(0, y_offset))
        y_offset -= space


class UIText(pygame.sprite.Sprite):
    def __init__(self, text, font, pos, color=(255, 255, 255),
                 max_width=None, align="left", line_spacing=1.2, anchor="topleft"):
        """
        :param: text : str → texte brut (avec ou sans '\n')
        font : pygame.font.Font
        pos : tuple (x, y) → position du bloc de texte
        color : tuple RGB
        max_width : largeur max du paragraphe (si None, pas de wrap)
        align : "left" | "center" | "right"
        line_spacing : multiplicateur d’espacement entre lignes
        """
        super().__init__()
        self.anchor = anchor
        self.text = text
        self.font = font
        self.pos = pos
        self.color = color
        self.max_width = max_width
        self.align = align
        self.line_spacing = line_spacing

        self.lines = self._wrap_text()
        self.image, self.rect = self._render_block()

    def _wrap_text(self):
        if not self.max_width:
            return self.text.splitlines()

        words = self.text.split(' ')
        lines = []
        current_line = ""

        for word in words:
            if "\n" in word:  # If we are on the end of the line
                parts = word.split("\n")
                for i, part in enumerate(parts):
                    test_line = f"{current_line} {part}".strip() # Removing space (at the end)
                    if self.font.size(test_line)[0] > self.max_width:
                        lines.append(current_line)
                        current_line = part
                    else:
                        current_line = test_line
                    if i < len(parts) - 1:
                        lines.append(current_line)
                        current_line = ""
            else:
                test_line = f"{current_line} {word}".strip()
                if self.font.size(test_line)[0] > self.max_width:
                    lines.append(current_line)
                    current_line = word
                else:
                    current_line = test_line
        lines.append(current_line)
        return lines

    def _render_block(self):
        line_surfs = [self.font.render(line, True, self.color) for line in self.lines]
        max_width = max(surf.get_width() for surf in line_surfs)
        total_height = int(sum(surf.get_height() * self.line_spacing for surf in line_surfs))

        surface = pygame.Surface((max_width, total_height), pygame.SRCALPHA)

        y = 0
        for surf in line_surfs:
            rect = surf.get_rect()
            if self.align == "center":
                rect.centerx = max_width // 2
            elif self.align == "right":
                rect.right = max_width
            else:
                rect.x = 0
            rect.y = int(y)
            surface.blit(surf, rect)
            y += surf.get_height() * self.line_spacing

        rect = surface.get_rect(**{self.anchor: self.pos})
        return surface, rect

    def set_text(self, new_text):
        self.text = new_text
        self.lines = self._wrap_text()
        self.image, self.rect = self._render_block()

    def set_color(self, new_color):
        self.color = new_color
        self.image, self.rect = self._render_block()

    def draw(self, surface):
        surface.blit(self.image, self.rect)


class Button(pygame.sprite.Sprite):
    def __init__(self, pos: tuple | Vector2, size: tuple | Vector2, text: str, font: pygame.font.Font,
                 text_color: str | tuple[int, int, int],
                 bg_color: str | tuple[int, int, int], text_hover_color: str | tuple[int, int, int],
                 bg_hover_color: str | tuple[int, int, int], text_click_color: str | tuple[int, int, int],
                 bg_click_color: str | tuple[int, int, int], callback_pressed=None, *callback_args, **callback_kwargs):
        """
        Simple sprite class that create a button
        :param pos: The center position
        :param size: The size box
        :param text: The text of the button
        :param font: The font
        :param text_color: The color text
        :param bg_color: The bg color
        :param text_hover_color: The text color when the mouse hover the btn
        :param bg_hover_color: The bg color when the mouse hover the btn
        :param text_click_color: The text color when the mouse click the btn
        :param bg_click_color: The bg color when the mouse click the btn
        :param callback_pressed: Callback function that is call when the button is pressed
        :param callback_args: Args of the callback
        :param callback_kwargs: Kwargs of the callback
        """
        # Params
        self.callback_pressed = callback_pressed
        self.bg_click_color = bg_click_color
        self.text_click_color = text_click_color
        self.bg_hover_color = bg_hover_color
        self.text_hover_color = text_hover_color
        self.bg_color = bg_color
        self.pos = pos
        self.text = text
        self.text_color = text_color
        self.size = Vector2(size)
        self.font = font
        self.callback_args = callback_args
        self.callback_kwargs = callback_kwargs

        # Init the button
        pygame.sprite.Sprite.__init__(self)

        self.image = pygame.Surface(size)
        self.rect = self.image.get_rect()
        self.rect.center = self.pos

        # Color as default
        self.image.fill(self.bg_color)  # Fill the bg color
        # Adding the text
        self.text_surface = self.font.render(self.text, True, text_color)
        self.text_rect = self.text_surface.get_rect(center=self.rect.center)
        self.image.blit(self.text_surface, self.rect.size - get_center_text_pos(self.text_surface))

    def update(self, event, *args, **kwargs):
        if self.is_hovered():
            if self.is_mouse_clicked(event):
                self.image.fill(self.bg_click_color)
                self.text_surface = self.font.render(self.text, True, self.text_click_color)

                if self.callback_pressed is not None:
                    self.callback_pressed(*self.callback_args, **self.callback_kwargs)
            else:
                self.image.fill(self.bg_hover_color)
                self.text_surface = self.font.render(self.text, True, self.text_hover_color)
        else:
            self.image.fill(self.bg_color)
            self.text_surface = self.font.render(self.text, True, self.text_color)

        self.image.blit(self.text_surface, Vector2(self.rect.size) / 2 - get_center_text_pos(self.text_surface))

    def is_btn_pressed(self, event):
        """
        Check if the mouse is hovering and clicking the button
        :param event: The pygame event
        :return: True if it's the case else False
        :return: True if it's the case else False
        """
        return self.is_mouse_clicked(event) and self.is_hovered()

    def is_mouse_clicked(self, event):
        """
        Check if the mouse is clicking
        :param event: The pygame event
        :return: True if it's the case else False
        """
        return event.type == pygame.MOUSEBUTTONDOWN and event.button == 1

    def is_hovered(self):
        """
        Check if the mouse hover the btn
        :return: True if it's the case else False
        """
        mouse_pos = pygame.mouse.get_pos()
        return self.rect.collidepoint(mouse_pos)


class Menu:
    def __init__(self, manager):
        """
        Simple class to create Menu
        :param manager: The MenuManager
        """
        self.manager = manager

    def update(self):
        """
        Override to update
        """
        pass

    def draw(self, screen: pygame.Surface):
        """
        Override to draw
        :param screen: The screen Surface
        """
        pass

    def handle_event(self, event):
        """
        Override to handle event
        :param event: The pygame event        """
        pass


class MenuManager:
    def __init__(self):
        self.menus = {}
        self.current_menu: Menu = None
        self.current_name = None

    def add_menu(self, name, menu: Menu):
        self.menus[name] = menu

    def set_menu(self, name):
        self.current_menu = self.menus[name]
        self.current_name = name

    def handle_event(self, event):
        if self.current_menu:
            self.current_menu.handle_event(event)

    def update(self):
        if self.current_menu:
            self.current_menu.update()

    def draw(self, screen: pygame.Surface):
        if self.current_menu:
            self.current_menu.draw(screen)


class MainMenu(Menu):
    def __init__(self, manager: MenuManager):
        super().__init__(manager)

        # Groups
        self.btn_groups = pygame.sprite.Group()
        self.font_btn = pygame.font.Font(NORMAL_FONT_PATH, 50)
        self.font_title = pygame.font.Font(TITLE_FONT_PATH, 60)
        self.rect = pygame.display.get_surface().get_rect()
        self.btn_groups.add(Button(self.rect.center, (200, 75), "Play", self.font_btn, *COLOR_STYLE_BTN,
                                   callback_pressed=self.on_play_btn))  # Play btn
        self.btn_groups.add(
            Button(self.rect.center + Vector2(0, 100), (200, 75), "Credit", self.font_btn, *COLOR_STYLE_BTN,
                   callback_pressed=self.on_credit_btn)) # Credit btn
        self.render_text = self.font_title.render("Haunted Spot", True, TITLE_COLOR)

    def on_play_btn(self):
        print("Play btn pressed")

    def on_credit_btn(self):
        self.manager.set_menu("credit")

    def handle_event(self, event):
        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        screen.blit(self.render_text,
                    screen.get_rect().center - get_center_text_pos(self.render_text) - Vector2(0, 300))
        self.btn_groups.draw(screen)


class CreditMenu(Menu):
    def __init__(self, manager: MenuManager):
        super().__init__(manager)

        # Groups
        self.btn_groups = pygame.sprite.Group()
        self.text_font = pygame.font.Font(NORMAL_FONT_PATH, 60)
        self.credit_font = pygame.font.Font(NORMAL_FONT_PATH, 32)
        self.rect = pygame.display.get_surface().get_rect()
        self.btn_groups.add(
            Button(self.rect.center + Vector2(0, 300), (200, 75), "Go Back", self.text_font, *COLOR_STYLE_BTN,
                   callback_pressed=self.on_quit_btn))  # Quit btn
        self.credit_text = "Haunted Spot\n" \
                           "- Credit -\n\n" \
                           "- Adrien Dumontet (Developper/Marketing)\n" \
                           "- Naomi Ivanissevich Machado Zhao (Graphist/UI/Music)\n" \
                           "- Julien Allane-Allion (Music/SE/Lore)\n" \
                           "- Marwan Yousef (Developper/Marketing)\n" \
                           "- Marin Parent (Graphist/Lore)" \
                           "\nWe are glad to see you in our game!"
        self.mlt_credit = UIText(self.credit_text, self.credit_font, pos=self.rect.center, color="white", max_width=600, align="left", anchor="center")

    def on_quit_btn(self):
        self.manager.set_menu("main")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.set_menu("main")

        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        self.mlt_credit.draw(screen)
        self.btn_groups.draw(screen)

class QuitMenu(Menu):
    def __init__(self, manager):
        super().__init__(manager)
        self.font = pygame.font.Font(NORMAL_FONT_PATH, 60)
        self.text = self.font.render("Are you sure that you want to quit? I'm sad...", True, "white")
        self.rect = pygame.display.get_surface().get_rect()

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            Button(self.rect.center + Vector2(0, 300), (100, 50), "Quit", self.font, *COLOR_STYLE_BTN,
                   callback_pressed=self.on_quit_btn))  # Quit btn

    def on_quit_btn(self):
        Launcher.is_launched = False

    def handle_event(self, event):
        self.btn_groups.update(event)

    def draw(self, screen: pygame.Surface):
        self.btn_groups.draw(screen)
        screen.blit(self.text, screen.get_rect().center - get_center_text_pos(self.text))

class Launcher:
    is_launched = False
    def __init__(self, screen_size=(1280, 720)):
        self.screen_size = screen_size
        self.clock = pygame.time.Clock()
        self.screen: pygame.Surface = None
        self.rect = None
        self.color_style = None

        self.menu_manager = MenuManager()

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
        Launcher.is_launched = True

        pygame.init()
        self.screen = pygame.display.set_mode(self.screen_size)
        self.rect = self.screen.get_rect()

        self.menu_manager.add_menu("main", MainMenu(self.menu_manager))
        self.menu_manager.add_menu("credit", CreditMenu(self.menu_manager))
        self.menu_manager.add_menu("quit", QuitMenu(self.menu_manager))
        self.menu_manager.set_menu("main")

        while Launcher.is_launched:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    Launcher.is_launched = False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE and self.menu_manager.current_name == "main":
                        print(self.menu_manager.current_name)
                        self.menu_manager.set_menu("quit")


                self.menu_manager.handle_event(event)

            self.screen.fill("black")

            self.menu_manager.update()
            self.menu_manager.draw(self.screen)

            self.clock.tick(60)
            pygame.display.flip()
        pygame.quit()
        Launcher.print_launcher("Goodbye! See you later!")


launcher = Launcher()
launcher.start()
