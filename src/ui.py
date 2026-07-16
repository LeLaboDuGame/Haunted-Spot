import threading
import time

import pygame
from pygame import Vector2, SRCALPHA

from src.music_and_sound import SoundManager, UI_BUTTON_SOUND_NAME


def play_ui_button_sound():
    # UI sounds are local feedback, so they play directly on the client that clicked.
    SoundManager.play_sound_effect(UI_BUTTON_SOUND_NAME)


def get_text_from_clipboard() -> str:
    # Read from Pygame first because the game already owns the active window.
    try:
        import pygame.scrap

        if not pygame.scrap.get_init():
            pygame.scrap.init()
        clipboard_data = pygame.scrap.get(pygame.SCRAP_TEXT)
        if clipboard_data:
            return clipboard_data.decode("utf-8", errors="ignore").replace("\x00", "")
    except (pygame.error, OSError):
        pass

    try:
        import tkinter

        root = tkinter.Tk()
        root.withdraw()
        try:
            return root.clipboard_get()
        finally:
            root.destroy()
    except Exception:
        return ""


def scale_surface_9_slice(surface: pygame.Surface, size: tuple[int, int] | Vector2,
                          corner_size: int | None = None) -> pygame.Surface:
    target_width, target_height = map(int, Vector2(size))
    source_width, source_height = surface.get_size()

    if target_width <= 0 or target_height <= 0:
        return pygame.Surface((0, 0), SRCALPHA)

    if corner_size is None:
        corner_size = max(1, min(target_width, target_height) // 4)

    dest_corner = min(corner_size, target_width // 2, target_height // 2)
    src_corner = min(max(1, min(source_width, source_height) // 4), source_width // 2, source_height // 2)

    if dest_corner <= 0 or src_corner <= 0:
        return pygame.transform.smoothscale(surface, (target_width, target_height)).convert_alpha()

    result = pygame.Surface((target_width, target_height), SRCALPHA)

    center_src_width = max(1, source_width - 2 * src_corner)
    center_src_height = max(1, source_height - 2 * src_corner)
    center_dest_width = max(1, target_width - 2 * dest_corner)
    center_dest_height = max(1, target_height - 2 * dest_corner)

    src_rects = {
        "top_left": pygame.Rect(0, 0, src_corner, src_corner),
        "top": pygame.Rect(src_corner, 0, center_src_width, src_corner),
        "top_right": pygame.Rect(source_width - src_corner, 0, src_corner, src_corner),
        "left": pygame.Rect(0, src_corner, src_corner, center_src_height),
        "center": pygame.Rect(src_corner, src_corner, center_src_width, center_src_height),
        "right": pygame.Rect(source_width - src_corner, src_corner, src_corner, center_src_height),
        "bottom_left": pygame.Rect(0, source_height - src_corner, src_corner, src_corner),
        "bottom": pygame.Rect(src_corner, source_height - src_corner, center_src_width, src_corner),
        "bottom_right": pygame.Rect(source_width - src_corner, source_height - src_corner, src_corner, src_corner),
    }

    dest_rects = {
        "top_left": pygame.Rect(0, 0, dest_corner, dest_corner),
        "top": pygame.Rect(dest_corner, 0, center_dest_width, dest_corner),
        "top_right": pygame.Rect(target_width - dest_corner, 0, dest_corner, dest_corner),
        "left": pygame.Rect(0, dest_corner, dest_corner, center_dest_height),
        "center": pygame.Rect(dest_corner, dest_corner, center_dest_width, center_dest_height),
        "right": pygame.Rect(target_width - dest_corner, dest_corner, dest_corner, center_dest_height),
        "bottom_left": pygame.Rect(0, target_height - dest_corner, dest_corner, dest_corner),
        "bottom": pygame.Rect(dest_corner, target_height - dest_corner, center_dest_width, dest_corner),
        "bottom_right": pygame.Rect(target_width - dest_corner, target_height - dest_corner, dest_corner, dest_corner),
    }

    for key, src_rect in src_rects.items():
        piece = surface.subsurface(src_rect)
        dest_rect = dest_rects[key]
        if piece.get_size() != dest_rect.size:
            piece = pygame.transform.smoothscale(piece, dest_rect.size)
        result.blit(piece, dest_rect.topleft)

    return result.convert_alpha()


class UIAnchor:
    def __init__(self, base_pos: Vector2):
        """
        A class that represent an anchor point. It's used to move the UI element around the screen.
        :param base_pos: The base position of the anchor
        """
        self.base_pos = Vector2(base_pos)
        self.y_offset = self.base_pos.y
        self.x_offset = self.base_pos.x

        self.actual = self.base_pos

    def next(self, offset: Vector2):
        """
        Next position of the anchor
        :param offset: The offset to apply to the anchor
        :return: The new position
        """
        self.x_offset += offset.x
        self.y_offset += offset.y

        self.actual = Vector2(self.x_offset, self.y_offset)
        return self.actual

    def next_xy(self, x, y):
        """
        Same as next but with x and y offset
        :param x: The x offset
        :param y: The y offset
        :return: The new position
        """
        self.x_offset += x
        self.y_offset += y

        self.actual = Vector2(self.x_offset, self.y_offset)
        return self.actual

    def next_high_pos(self, offset: float) -> Vector2:
        """
        Next position of the anchor with a high offset
        :param offset: The offset to apply to the anchor
        :return: The new position
        """
        self.y_offset -= offset
        self.actual = Vector2(self.x_offset, self.y_offset)

        return self.actual

    def next_low_pos(self, offset: float) -> Vector2:
        """
        Next position of the anchor with a low offset
        :param offset: The offset to apply to the anchor
        :return: The new position
        """
        self.y_offset += offset

        self.actual = Vector2(self.x_offset, self.y_offset)

        return self.actual

    def next_right_pos(self, offset: float) -> Vector2:
        """
        Next position of the anchor with a right offset
        :param offset: The offset to apply to the anchor
        :return: The new position
        """
        self.x_offset += offset

        self.actual = Vector2(self.x_offset, self.y_offset)
        return self.actual

    def next_left_pos(self, offset: float) -> Vector2:
        """
        Next position of the anchor with a left offset
        :param offset: The offset to apply to the anchor
        :return: The new position
        """
        self.x_offset -= offset

        self.actual = Vector2(self.x_offset, self.y_offset)

        return self.actual

    def go_bottom_reset(self, y_offset: float) -> Vector2:
        """
        Reset the anchor on his base x-axis and add y offset
        :param y_offset: The offset to apply to the anchor
        :return: The new position
        """
        self.x_offset = self.base_pos.x
        self.y_offset += y_offset

        self.actual = Vector2(self.x_offset, self.y_offset)

        return self.actual

    def go_top_reset(self, y_offset: float) -> Vector2:
        """
        Reset the anchor on his base x-axis and subtract y offset
        :param y_offset: The offset to apply to the anchor
        :return: The new position
        """
        self.x_offset = self.base_pos.x
        self.y_offset -= y_offset
        self.actual = Vector2(self.x_offset, self.y_offset)

        return self.actual


class UIText(pygame.sprite.Sprite):
    def __init__(self, text: str, font_path: str, font_size: str | int, pos: Vector2, color=(255, 255, 255),
                 max_width: int = None, align: str = "left", line_spacing: float = 1.2, anchor: str = "topleft"):

        """
        Simple component that create and manage a text
        :param text: The text
        :param font_path: The path of the font
        :param font_size: Size of the font. If set to "auto" the font size will be the biggest size that fits the rect
        :param pos: Position
        :param color: The color of the text
        :param max_width: Max width, over that the text will be lined
        :param align: The text alignement: left, right, center
        :param line_spacing: The spacing factor
        :param anchor: The anchor of the position
        """
        super().__init__()
        self.anchor = anchor
        if text == "":
            text = " "
        self.text = text

        self.max_width = max_width
        self.pos = pos
        self.color = color
        self.align = align
        self.line_spacing = line_spacing

        # Set the new font
        self.font_path = font_path
        self.font = None

        self.set_font_size(font_size, False)

        self.lines = self._wrap_text()

        self.image, self.rect = self._render_block()

        self.reset_time = -1
        self.reset_thread = None


    def _wrap_text(self):
        """
        Wrap the text in multiple lines.
        """
        if not self.max_width:
            return self.text.splitlines()

        words = self.text.split(' ')
        lines = []
        current_line = ""

        for word in words:
            if "\n" in word:  # If we are on the end of the line
                parts = word.split("\n")
                for i, part in enumerate(parts):
                    test_line = f"{current_line} {part}".strip()  # Removing space (at the end)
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

    def set_font_size(self, new_size: str | int = 12, render_after_resize: bool = True):
        """
        Set the font size.
        :param new_size: The new size. If set to "auto" the font size will be the biggest size that fits the rect
        :param render_after_resize: If True the text will be rendered after the font size change
        :return: The font and the new size
        """
        if new_size == "auto":
            max_size = 100  # Start with a reasonably large size
            min_size = 1
            optimal_size = min_size

            # Binary search for optimal font size
            while min_size <= max_size:
                mid_size = (min_size + max_size) // 2
                test_font = pygame.font.Font(self.font_path, mid_size)

                # Calculate wrapped text dimensions
                words = self.text.split(' ')
                lines = []
                current_line = ""
                max_width = 0

                for word in words:
                    test_line = f"{current_line} {word}".strip()
                    if test_font.size(test_line)[0] > (self.max_width if self.max_width else float('inf')):
                        lines.append(current_line)
                        current_line = word
                        max_width = max(max_width, test_font.size(current_line)[0])
                    else:
                        current_line = test_line
                        max_width = max(max_width, test_font.size(current_line)[0])

                lines.append(current_line)
                total_height = len(lines) * test_font.get_height()

                # Check if text fits in both width and height
                if max_width <= (self.max_width if self.max_width else float('inf')):
                    optimal_size = mid_size
                    min_size = mid_size + 1
                else:
                    max_size = mid_size - 1

            new_size = optimal_size - (optimal_size // 10) # -3 to avoid the font size being too big

        self.font = pygame.font.Font(self.font_path, new_size)
        if render_after_resize:
            self.lines = self._wrap_text()
            self.image, self.rect = self._render_block()
        return self.font, new_size


    def _render_block(self):
        """
        Render the text in a block.
        """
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
        """
        Set the new text.
        :param new_text: The new text
        """
        if new_text == "":
            new_text = " "
        self.text = new_text
        self.lines = self._wrap_text()
        self.image, self.rect = self._render_block()

    def set_text_and_color(self, new_text, new_color):
        """
        Set the new text and color.
        :param new_text: The new text
        :param new_color: The new color
        """
        self.color = new_color
        if new_text == "":
            new_text = " "
        self.text = new_text
        self.lines = self._wrap_text()
        self.image, self.rect = self._render_block()

    def set_color(self, new_color):
        """
        Set the new color.
        :param new_color: The new color
        """
        self.color = new_color
        self.image, self.rect = self._render_block()

    def draw(self, surface):
        """
        Draw the text on the surface.
        """
        surface.blit(self.image, self.rect)

    def _wait_before_reset(self):
        """
        Thread that wait before resting the text
        """
        while self.reset_time > 0 and self.reset_time != -1 and self.reset_thread:
            self.reset_time -= 0.1
            time.sleep(0.1)
        if self.reset_time != -1:
            self.set_text("")

        self.reset_thread = None

    def set_reset_time(self, t: float):
        """
        Set the text to: "" after t seconds
        Set the reset time to -1 cancel the reset!
        """
        self.reset_time = t
        if not self.reset_thread:
            self.reset_thread = threading.Thread(target=self._wait_before_reset, daemon=True)
            self.reset_thread.start()


class UIButton(pygame.sprite.Sprite):
    def __init__(self, pos: tuple | Vector2, size: tuple | Vector2, content: str | pygame.Surface,
                 font_path: str = None,
                 font_size: str | int = None,
                 text_color: str | tuple[int, int, int] = "black",
                 bg_color: str | tuple[int, int, int] = "white",
                 text_hover_color: str | tuple[int, int, int] = "black",
                 bg_hover_color: str | tuple[int, int, int] = "gray80",
                 text_click_color: str | tuple[int, int, int] = "black",
                 bg_click_color: str | tuple[int, int, int] = "gray70", callback_pressed=None, anchor="center",
                 global_pos=None,
                 callback_args=None,
                 callback_kwargs=None,
                 text_align: str = "left"):
        """
        Simple sprite class that create a button
        :param pos: The center position
        :param size: The size box
        :param content: The content of the button. Can be a Surface or text
        :param font_path: The font path
        :param font_size: The font size
        :param text_color: The color text
        :param bg_color: The bg color
        :param text_hover_color: The text color when the mouse hovers the btn
        :param bg_hover_color: The bg color when the mouse hovers the btn
        :param text_click_color: The text color when the mouse clicks the btn
        :param bg_click_color: The bg color when the mouse clicks the btn
        :param callback_pressed: Callback function that is call when the button is pressed
        :param global_pos: Default None so that mean that this feature doesn't work, if not None then a Vector2 that represent the global pos base on the screen
        :param callback_args: Args of the callback
        :param text_align: The text alignement: left, right, center
        """
        # Params
        if callback_kwargs is None:
            callback_kwargs = {}
        if callback_args is None:
            callback_args = []
        self.callback_pressed = callback_pressed
        self.bg_click_color = bg_click_color
        self.text_click_color = text_click_color
        self.bg_hover_color = bg_hover_color
        self.text_hover_color = text_hover_color
        self.bg_color = bg_color
        self.pos = pos
        self.content = content
        self.text_color = text_color
        self.size = Vector2(size)
        self.callback_args = callback_args




        self.text_align = text_align
        self._bg_default_surface = self._normalize_background(self.bg_color)
        self._bg_hover_surface = self._normalize_background(self.bg_hover_color)
        self._bg_click_surface = self._normalize_background(self.bg_click_color)

        self.image = pygame.Surface(size, SRCALPHA)
        self.rect = self.image.get_rect(**{anchor: pos})

        # Color as default
        self.text: UIText = None
        # Adding the text
        if isinstance(self.content, str):
            text_anchor = "center" if self.text_align == "center" else "midleft"
            text_pos = (self.size[0] / 2, self.size[1] / 2) if self.text_align == "center" else (12, self.size[1] / 2)
            text_max_width = int(self.size[0] - 24)
            self.text = UIText(self.content, font_path, font_size, text_pos, max_width=text_max_width,
                               anchor=text_anchor, align=self.text_align)

        self.collider_rect = self.rect.copy()
        if global_pos:
            self.collider_rect.__setattr__(anchor, global_pos)
        self.was_pressed = False
        self._render_state(self._bg_default_surface, self.text_color)
        pygame.sprite.Sprite.__init__(self)

    def _normalize_background(self, background):
        if isinstance(background, pygame.Surface):
            return scale_surface_9_slice(background, (int(self.size.x), int(self.size.y)))
        return background

    def _render_state(self, background, text_color):
        self.image.fill((0, 0, 0, 0))
        if isinstance(background, pygame.Surface):
            self.image.blit(background, (0, 0))
        else:
            self.image.fill(background)

        if isinstance(self.content, str):
            self.text.set_color(text_color)
            self.text.draw(self.image)
        else:
            self.image.blit(self.content, (0, 0))

    def update(self, event, *args, **kwargs):
        """
        Update the button based on the provided pygame event.
        :param event: The pygame event.
        """
        if self.is_hovered():
            if self.is_mouse_clicked(event):
                self.was_pressed = True
                self._render_state(self._bg_click_surface, self.text_click_color)
                play_ui_button_sound()
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.was_pressed:
                self.was_pressed = False
                self._render_state(self._bg_hover_surface, self.text_hover_color)
                if self.callback_pressed is not None:
                    self.callback_pressed(*self.callback_args)
            else:
                self._render_state(self._bg_hover_surface if self.was_pressed else self._bg_hover_surface,
                                   self.text_hover_color)
        else:
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.was_pressed = False
            self._render_state(self._bg_default_surface, self.text_color)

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
        Check if the mouse hovers the btn
        :return: True if it's the case else False
        """
        mouse_pos = pygame.mouse.get_pos()
        return self.collider_rect.collidepoint(mouse_pos)


class UISlider(pygame.sprite.Sprite):
    def __init__(self, pos: tuple | Vector2, size: tuple | Vector2, label: str, value: float,
                 font_path: str, font_size: int, callback_changed=None, callback_args=None,
                 anchor="center"):
        """
        Simple horizontal slider that stores values from 0.0 to 1.0.
        The slider is drawn above the text so the percentage stays readable.
        """
        super().__init__()
        if callback_args is None:
            callback_args = []

        self.label = label
        self.value = max(0.0, min(1.0, value))
        self.font = pygame.font.Font(font_path, font_size)
        self.callback_changed = callback_changed
        self.callback_args = callback_args
        self.dragging = False
        self.image = pygame.Surface(size, SRCALPHA)
        self.rect = self.image.get_rect(**{anchor: pos})

        self.track_rect = pygame.Rect(0, 0, int(self.rect.width * 0.78), 10)
        self.track_rect.center = (self.rect.width // 2, 22)
        self.knob_radius = 16
        self._render()

    def _render(self):
        # Rebuild the surface whenever the value changes so Sprite groups can draw it directly.
        self.image.fill((0, 0, 0, 0))

        track_rect = self.track_rect
        pygame.draw.rect(self.image, (35, 45, 66), track_rect, border_radius=5)

        filled_rect = track_rect.copy()
        filled_rect.width = int(track_rect.width * self.value)
        pygame.draw.rect(self.image, (215, 222, 235), filled_rect, border_radius=5)

        knob_x = track_rect.left + int(track_rect.width * self.value)
        pygame.draw.circle(self.image, (245, 248, 255), (knob_x, track_rect.centery), self.knob_radius)
        pygame.draw.circle(self.image, (18, 26, 42), (knob_x, track_rect.centery), self.knob_radius, 2)

        percent = int(round(self.value * 100))
        text_surface = self.font.render(f"{self.label}: {percent}%", True, "white")
        text_rect = text_surface.get_rect(center=(self.rect.width // 2, 58))
        self.image.blit(text_surface, text_rect)

    def _set_value_from_mouse(self):
        # Convert the mouse x-position into a clamped 0.0 to 1.0 slider value.
        mouse_x = pygame.mouse.get_pos()[0] - self.rect.left
        relative_x = max(0, min(self.track_rect.width, mouse_x - self.track_rect.left))
        new_value = relative_x / self.track_rect.width
        self.set_value(new_value)

    def set_value(self, value: float):
        # Notify the owning menu only when the slider value actually changes.
        new_value = max(0.0, min(1.0, value))
        if abs(new_value - self.value) < 0.001:
            return

        self.value = new_value
        self._render()
        if self.callback_changed:
            self.callback_changed(self.value, *self.callback_args)

    def update(self, event, *args, **kwargs):
        # Mouse down starts dragging when it lands anywhere on the slider component.
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.dragging = True
            self._set_value_from_mouse()
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_value_from_mouse()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False


class UIInputField(pygame.sprite.Sprite):
    def __init__(self, font_path: str, font_size: str |int, pos: Vector2, size: tuple[int, int] | Vector2, default_text="", is_multiline=False,
                 text_color="black",
                 bg_text="Enter something...", bg_color="white",
                 bg_text_color="grey", cursor_color="white", border_color="red", anchor="center",
                 confirmation_callback=None, max_length: int | None = None, cursor_at_end: bool = False,
                 cursor_width: int = 1):
        """
        Initializes an instance of a text input field with customizable appearance and behavior.

        Parameters:
            font_path: The font file path.
            font_size: The font size.
            pos (Vector2): The position of the input field on the screen.
            size (Vector2): The dimensions of the input field.
            default_text (str): The default text to be displayed in the input field. Defaults to an empty string.
            is_multiline (bool): Indicates whether the input field allows multiple lines of text. Defaults to False.
            text_color (str): The color of the text inside the input field. Defaults to "black".
            bg_text (str): The placeholder text is displayed when the input field is empty. Defaults to "Enter something...".
            bg_color (str): The background color of the input field. Defaults to "white".
            bg_text_color (str): The color of the placeholder text. Defaults to "grey".
            cursor_color (str): The color of the text cursor. Defaults to "white".
            border_color (str): The color of the input field's border. Defaults to "red".
            anchor (str): The position of the input field's rect anchor. Defaults to "center".
            confirmation_callback: The callback function to execute on text confirmation. Defaults to None.
            max_length (int | None): Maximum number of characters allowed. Defaults to None.
            cursor_at_end (bool): Keep the cursor at the end of the text. Defaults to False.
            cursor_width (int): Width of the cursor line. Defaults to 1.
        """

        pygame.sprite.Sprite.__init__(self)

        self.is_multiline = is_multiline
        self.border_color = border_color
        self.confirmation_callback = confirmation_callback
        self.cursor_color = cursor_color
        self.cursor_width = max(1, int(cursor_width))
        self.bg_text_color = bg_text_color
        self.bg_color = bg_color
        self.bg_text = bg_text
        self.text_color = text_color
        self.max_length = max_length if max_length and max_length > 0 else None
        self.text = default_text if self.max_length is None else default_text[:self.max_length]
        self.cursor_at_end = cursor_at_end

        self.image = pygame.Surface(size, SRCALPHA)
        self.rect: pygame.Rect = self.image.get_rect(**{anchor: pos})

        self.ui_bg_text = UIText(self.bg_text, font_path, font_size, (16, self.rect.height // 2), anchor="midleft")
        self.ui_bg_text.set_color(text_color)
        self.is_editing = False
        self.cursor = len(self.text)

    def is_hovered(self):
        """
        Check if the mouse hovers the btn
        :return: True if it's the case else False
        """
        mouse_pos = pygame.mouse.get_pos()
        return self.rect.collidepoint(mouse_pos)

    def _insert_text_at_cursor(self, text: str):
        # Insert pasted/typed text without bypassing max_length or cursor placement.
        if text == "":
            return
        if not self.is_multiline:
            text = text.replace("\r", "").replace("\n", "")

        if self.max_length is not None:
            available_chars = self.max_length - len(self.text)
            if available_chars <= 0:
                return
            text = text[:available_chars]

        self.text = self.text[:self.cursor] + text + self.text[self.cursor:]
        self.cursor += len(text)

    def update(self, event: pygame.event.Event):
        """
        Update the text input field based on the provided pygame event.
        :param event: The pygame event.
        """
        # Click inside -> start editing; click outside -> stop editing.
        if self.is_hovered() and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.is_editing = True
            self.cursor = len(self.text)

        if not self.is_hovered() and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.is_editing = False

        # Render either live text or placeholder.
        if self.text != "":
            self.ui_bg_text.set_text(self.text)
            self.ui_bg_text.set_color(self.text_color)
        else:
            self.ui_bg_text.set_text(self.bg_text)
            self.ui_bg_text.set_color(self.bg_text_color)

        if self.is_editing:
            # SHOW THE CURSOR

            if event.type == pygame.KEYDOWN:
                is_control_pressed = bool(event.mod & (pygame.KMOD_CTRL | pygame.KMOD_META))
                # Decrement the cursor of one
                if event.key == pygame.K_LEFT:
                    if not self.cursor_at_end and self.cursor != 0:
                        self.cursor -= 1
                # Increment the cursor of one
                elif event.key == pygame.K_RIGHT:
                    if not self.cursor_at_end and self.cursor != len(self.text):
                        self.cursor += 1
                elif event.key == pygame.K_RETURN:  # if enter key pressed
                    # Used by Join/Host pseudo fields to trigger same action as "Set".
                    if self.confirmation_callback is not None:
                        self.confirmation_callback()
                elif event.key == pygame.K_BACKSPACE:  # Remove
                    if self.cursor > 0:
                        self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                        self.cursor -= 1
                elif is_control_pressed and event.key == pygame.K_v:
                    # Ctrl+V pastes clipboard text into focused fields such as Join IP.
                    self._insert_text_at_cursor(get_text_from_clipboard())
                else:  # else add the character!
                    if event.unicode and not is_control_pressed:
                        self._insert_text_at_cursor(event.unicode)

        # Clamp content length for fields such as Join/Host pseudo (10 chars).
        if self.max_length is not None and len(self.text) > self.max_length:
            self.text = self.text[:self.max_length]
        # Optionally force trailing cursor (e.g. "Player 1|").
        if self.cursor_at_end:
            self.cursor = len(self.text)
        else:
            self.cursor = min(self.cursor, len(self.text))

    def draw(self, surface: pygame.Surface):
        """
        Draw the text input field on the provided surface.
        :param surface: The surface on which to draw the text input field.
        """
        self.image.fill(self.bg_color)
        pygame.draw.rect(self.image, self.border_color, self.image.get_rect(), width=2)
        self.ui_bg_text.draw(self.image)
        if self.is_editing:
            char_size = self.ui_bg_text.font.size("".join(self.text[:self.cursor]))
            pygame.draw.line(
                self.image, self.cursor_color,
                (char_size[0] + 16, 6),
                (char_size[0] + 16, self.rect.height - 6),
                self.cursor_width
            )
        surface.blit(self.image, self.rect)


class UIScrollableZone:
    def __init__(self, rects: list[pygame.Rect], zone: pygame.Rect, scroll_limit: tuple[int, int] = (-500, 500),
                 scroll_factor=30, bg_color="white"):
        """
        Simple class to make a zone scrollable!
        :param rects: Rects that will be scrolled
        :param zone: Zone of scrolling
        :param scroll_limit: The limit of scrolling
        :param scroll_factor: Number of pixels by one scroll
        :param bg_color: The background color
        """
        self.scroll_limit = scroll_limit
        self.scroll_factor = scroll_factor
        self.bg_color = bg_color
        self.zone = zone
        self.rects = rects
        self.actual_scroll = self.scroll_limit[0]
        self.surface = pygame.Surface(self.zone.size, pygame.SRCALPHA)
        self.surface.get_rect().topleft = self.zone.topleft
        for rect in self.rects:
            rect.y = self.actual_scroll

    def is_mouse_hover(self):
        """
        Check if the mouse is hovering the zone
        """
        mouse_pos = pygame.mouse.get_pos()
        return self.zone.collidepoint(mouse_pos)

    def on_event(self, event: pygame.event.Event):
        """
        To catch the event of the zone
        :param event: The pygame event
        """
        if self.is_mouse_hover():
            if event.type == pygame.MOUSEWHEEL:
                self.actual_scroll += event.y * self.scroll_factor
                self.actual_scroll = sorted((-self.scroll_limit[1], self.actual_scroll, self.scroll_limit[0]))[
                    1]  # Clamping

                for rect in self.rects:
                    rect.y = self.actual_scroll

    def draw(self, elements: list, surface: pygame.Surface):
        """
        Draw the elements on the surface
        :param elements: The elements to draw
        :param surface: The surface to draw on
        """
        self.surface.fill(self.bg_color)

        for e in elements:
            e.draw(self.surface)

        surface.blit(self.surface, self.zone.topleft)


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
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.quit_menu()

    def on_quitting(self):
        """
        Override this function that is called when the menu is quitting
        """

    def on_opening(self):
        """
        Override this function that is called when the menu is opening
        """


class MenuManager:
    def __init__(self):
        """
        The MenuManager is a class that allows you to create menus and switch between them.
        """
        self.menus = {}
        self.current_menu: Menu = None
        self.current_name = None
        self.open_menus = []
        self.default_name = None

    def set_default(self, name):
        """
        Set the default menu. This menu will be opened when there is no menu opened.
        :param name: The name of the default menu.
        """
        self.default_name = name

    def add_menu(self, name, menu: Menu):
        """
        Add a menu to the manager.
        :param name: The name of the menu.
        :param menu: The menu to add.
        """
        self.menus[name] = menu

    def set_menu(self, name, append=True):
        """
        Set the current menu.
        :param name: The name of the menu to set.
        :param append: If True, the menu will be appended to the list of opened menus. If False, the list will be cleared before adding the new menu.
        """
        if self.default_name is None:
            raise Exception("You should pass a default menu before setting a menu!")
        else:
            if self.current_menu:
                self.current_menu.on_quitting()
            self.current_menu = self.menus[name]
            self.current_menu.on_opening()
            self.current_name = name
            if append:
                self.open_menus.append(name)

    def quit_menu(self):
        """
        Quit the current menu and go back to the previous menu.
        """
        if self.current_name != self.default_name:
            if self.current_menu:
                self.current_menu.on_quitting()
            self.open_menus.pop()
            if self.open_menus:
                self.set_menu(self.open_menus[-1], append=False)
            else:
                self.set_menu(self.default_name, append=True)

    def handle_event(self, event):
        """
        Handle an event. This function will be called by the Game class every frame.
        :param event: The pygame event.
        """
        if self.current_menu:
            self.current_menu.handle_event(event)

    def update(self):
        """
        Update the current menu. This function will be called by the Game class every frame.
        """
        if self.current_menu:
            self.current_menu.update()

    def draw(self, surface: pygame.Surface):
        """
        Draw the current menu. This function will be called by the Game class every frame.
        :param surface: The surface to draw on.
        """
        if self.current_menu:
            self.current_menu.draw(surface)
