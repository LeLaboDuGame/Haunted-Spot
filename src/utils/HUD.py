import math
import time
import pygame
import random
from pygame import Vector2
from src.config import *

from pyreverb.reverb import ReverbManager
from src.entities.human import Human
from src.entities.ghost import Ghost
from src.entities.player import Player
from src.entities.vampire import Vampire


class GhostAlertHUD:
    """
    Draws a blue transparent arc around the vampire
    pointing toward ghost-touched humans.
    """

    DURATION   = 2.0
    RADIUS     = 90
    THICKNESS  = 2
    ARC_ANGLE  = math.radians(28)   # size of visible arc
    MAX_ALPHA  = 100
    LAYERS     = 1
    def __init__(self):
        self._size = self.RADIUS * 2 + 40
        self._surf = pygame.Surface((self._size, self._size), pygame.SRCALPHA)

    def draw(self, screen: pygame.Surface, local_player, camera):

        vamp_screen = camera.world_to_screen(*local_player.rect.center)
        now = time.time()

        # Last Stand reveal: show everyone
        reveal_all = local_player.last_stand_reveal_active.value

        if reveal_all:
            # If we are revealing all, we want to show all other players to the local player

            for player in ReverbManager.get_all_ro_by_type(Player):
                if player == local_player:
                    continue

                # Don't show phantoms/dead players
                if hasattr(player, "is_dead") and player.is_dead:
                    continue

                human_screen = camera.world_to_screen(*player.rect.center)
                dx = human_screen[0] - vamp_screen[0]
                dy = human_screen[1] - vamp_screen[1]

                if dx == 0 and dy == 0:
                    continue

                angle = math.atan2(-dy, dx)

                # Different colors for Human and Vampire
                if isinstance(player, Vampire):
                    color = (255, 0, 0) # Red for Vampire
                else:
                    color = (0, 140, 255) # Blue for Humans

                self._draw_arc(screen, vamp_screen, angle, self.MAX_ALPHA, color)
            return

        for human in ReverbManager.get_all_ro_by_type(Human):

            if not human.ghost_touched.value:
                continue

            elapsed = now - human.ghost_touch_time.value
            t       = max(0.0, 1.0 - elapsed / self.DURATION)
            alpha   = int(self.MAX_ALPHA * t)

            if alpha <= 0:
                continue

            human_screen = camera.world_to_screen(*human.rect.center)

            dx = human_screen[0] - vamp_screen[0]
            dy = human_screen[1] - vamp_screen[1]

            if dx == 0 and dy == 0:
                continue

            angle = math.atan2(-dy,dx)

            self._draw_arc(
                screen,
                vamp_screen,
                angle,
                alpha
            )

    def _draw_arc(self, screen, center, angle, alpha, color=(0, 140, 255)):
        self._surf.fill((0, 0, 0, 0))  # clear
        size = self._size

        cx = size // 2
        cy = size // 2

        # angle in pygame.draw.arc is in radians.
        # It draws from start_angle to stop_angle counter-clockwise.
        # Our 'angle' from atan2(-dy, dx) is standard math angle (0 is right, positive is up).

        for i in range(self.LAYERS):
            t = i / self.LAYERS
            radius_offset = int(t * 12)
            glow_alpha = int(alpha * (1.0 - t) * 0.5)
            # Use provided color with alpha
            draw_color = (color[0], color[1], color[2], glow_alpha)

            r = self.RADIUS + radius_offset
            glow_rect = pygame.Rect(cx - r, cy - r, r * 2, r * 2)

            pygame.draw.arc(
                self._surf,
                draw_color,
                glow_rect,
                angle - self.ARC_ANGLE / 2,
                angle + self.ARC_ANGLE / 2,
                self.THICKNESS
            )

        screen.blit(
            self._surf,
            (center[0] - cx, center[1] - cy),
            special_flags=pygame.BLEND_RGBA_ADD
        )

class GhostVisionHUD:
    """
    Draws a soft blurry white cone in world space showing where each ghost is looking.
    Visible to all players.
    """

    def __init__(self):
        self._overlay = None  # reuse one surface
        self._base_cone_points = self._generate_base_cone()

    def _generate_base_cone(self):
        """Generate normalized cone points centered at (0,0) with radius 1."""
        points = [Vector2(0, 0)]
        steps = 30
        angle_rad = math.radians(GHOST_VISION_ANGLE)
        for i in range(steps + 1):
            t = i / steps
            angle = -angle_rad / 2 + t * angle_rad
            # In pygame, 0 is right, positive is clockwise.
            # rotate() uses degrees and is counter-clockwise.
            # We'll work with Vector2.rotate which is handy.
            v = Vector2(1, 0).rotate(math.degrees(angle))
            points.append(v)
        return points

    def draw(self, screen: pygame.Surface, camera, local_player):
        if self._overlay is None or self._overlay.get_size() != screen.get_size():
            self._overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)

        self._overlay.fill((0, 0, 0, 0))
        active_ghosts = False

        local_room = tuple(local_player.current_room_key.value)

        for ghost in ReverbManager.get_all_ro_by_type(Ghost):
            if not ghost.is_active.value:
                continue

            # ==========================================
            # ROOM FILTER — only draw if ghost is in
            # the same room as the local player
            # ==========================================
            if tuple(ghost.current_room_key.value) != local_room:
                continue

            self._draw_cone(self._overlay, ghost, camera)
            active_ghosts = True

        if active_ghosts:
            screen.blit(self._overlay, (0, 0))

    def _draw_cone(self, surface: pygame.Surface, ghost, camera):
        center = Vector2(ghost.rect.center)
        facing = Vector2(ghost.facing.value)

        if facing.length() == 0:
            facing = Vector2(1, 0)
        else:
            facing.normalize_ip()

        # Rotation angle for the vector (1,0) to match ghost's facing
        base_angle = facing.angle_to(Vector2(1, 0))

        # Project points to world space first, then screen
        # Or just rotate the normalized points and scale by radius
        points = []
        for p in self._base_cone_points:
            # Rotate by negative base_angle because angle_to is (target - self)
            world_pt = center + p.rotate(-base_angle) * GHOST_VISION_RADIUS
            points.append(camera.world_to_screen(world_pt.x, world_pt.y))

        layers = [(6, 18), (3, 25), (0, 35)]

        for shrink, alpha in layers:
            shrunk = self._shrink_polygon(points, shrink) if shrink > 0 else points
            pygame.draw.polygon(surface, (255, 255, 255, alpha), shrunk)

    @staticmethod
    def _shrink_polygon(points, amount):
        """Inset each point slightly toward the centroid for layered softness."""
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        result = []
        for px, py in points:
            dx, dy = px - cx, py - cy
            length = math.hypot(dx, dy)
            if length == 0:
                result.append((px, py))
            else:
                result.append((px - dx / length * amount,
                               py - dy / length * amount))
        return result

class DashHUD:
    """
    Draws dash charges above the local player.
    Cyan filling square = recharging.
    Glowing cyan square = ready.
    Dark square = empty.
    """

    SQUARE_SIZE = 6
    SQUARE_GAP  = 3

    def __init__(self):
        self._ready_surf = pygame.Surface((self.SQUARE_SIZE, self.SQUARE_SIZE), pygame.SRCALPHA)
        self._ready_surf.fill((0, 220, 255, 120))

        self._glow_surf = pygame.Surface((self.SQUARE_SIZE, self.SQUARE_SIZE), pygame.SRCALPHA)
        self._glow_surf.fill((0, 220, 255, 50))

        self._bg_surf = pygame.Surface((self.SQUARE_SIZE, self.SQUARE_SIZE), pygame.SRCALPHA)
        self._bg_surf.fill((40, 60, 80, 80))

        self._fill_surfs = [pygame.Surface((self.SQUARE_SIZE, h), pygame.SRCALPHA) for h in range(self.SQUARE_SIZE + 1)]
        for h, surf in enumerate(self._fill_surfs):
            if h > 0:
                surf.fill((0, 220, 255, 90))

    def draw(self, screen: pygame.Surface, player, camera):
        if player.player_character == "vampire":
            if player.last_stand_active.value:
                return
            max_charges   = VAMPIRE_DASH_CHARGES
            recharge_time = VAMPIRE_DASH_RECHARGE
        else:
            max_charges   = HUMAN_DASH_CHARGES
            recharge_time = HUMAN_DASH_RECHARGE

        # Pulse factor for ready charges
        pulse = 0.5 + 0.5 * math.sin(time.time() * 6)
        ready_alpha = int(120 + 60 * pulse)
        glow_alpha = int(50 * pulse)

        s = self.SQUARE_SIZE
        g = self.SQUARE_GAP

        sx0, sy = camera.world_to_screen(player.rect.x, player.rect.y - 10)

        for i in range(max_charges):
            sx = sx0 + i * (s + g)

            if i < player.dash_charges:
                # Ready — full square with pulsing glow outline
                self._ready_surf.set_alpha(ready_alpha)
                screen.blit(self._ready_surf, (sx, sy))

                self._glow_surf.set_alpha(glow_alpha)
                screen.blit(self._glow_surf, (sx, sy), special_flags=pygame.BLEND_RGBA_ADD)
            else:
                charge_index = i - player.dash_charges
                screen.blit(self._bg_surf, (sx, sy))

                if 0 <= charge_index < len(player._dash_recharge_timers):
                    progress = min(1.0, player._dash_recharge_timers[charge_index].get_elapsed_time() / recharge_time)
                    fill_h = int(s * progress)
                    if fill_h > 0:
                        screen.blit(self._fill_surfs[fill_h], (sx, sy + (s - fill_h)))


class HealthHUD:
    """
    Displays all Human players' health portraits stacked in the top-left corner.
    Visible to every client.

    HP → sprite:
      2 → fullhp
      1 → halfhp
      0 → dead
    """

    PADDING  = 8
    BASE_POS = (16, 16)

    def __init__(self):
        # { human.uid: { "images": {int: Surface}, "pos": (x, y) } }
        self._portraits: dict[str, dict] = {}
        self._current_humans = []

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
        self._current_humans = ReverbManager.get_all_ro_by_type(Human)
        current_uids = {h.uid for h in self._current_humans}

        # Remove portraits for players who left
        for gone_uid in list(self._portraits.keys()):
            if gone_uid not in current_uids:
                del self._portraits[gone_uid]

        for i, human in enumerate(self._current_humans):
            if human.uid not in self._portraits:
                self._portraits[human.uid] = self._load_portrait(human, i)
            else:
                # Update position only if changed
                portrait_height = self._portraits[human.uid]["images"][2].get_height()
                new_pos = (self.BASE_POS[0], self.BASE_POS[1] + i * (portrait_height + self.PADDING))
                if self._portraits[human.uid]["pos"] != new_pos:
                    self._portraits[human.uid]["pos"] = new_pos

    def draw(self, screen: pygame.Surface):
        for human in self._current_humans:
            if human.uid in self._portraits:
                portrait = self._portraits[human.uid]
                hp = max(0, min(human.hp.value, 2))
                screen.blit(portrait["images"][hp], portrait["pos"])


class PerformanceHUD:
    """
    Displays current FPS and a lag warning if it drops significantly.
    """

    def __init__(self):
        pygame.font.init()
        # Using a default system font if specific font is not available
        self._font = pygame.font.SysFont("Arial", 18, bold=True)
        self._last_time = time.time()
        self._fps_buffer = []
        self._max_buffer = 30  # Smooth FPS over 30 frames
        self._current_fps = 0

    def draw(self, screen: pygame.Surface):
        now = time.time()
        dt = now - self._last_time
        self._last_time = now

        if dt > 0:
            self._fps_buffer.append(1.0 / dt)
            if len(self._fps_buffer) > self._max_buffer:
                self._fps_buffer.pop(0)
            self._current_fps = sum(self._fps_buffer) / len(self._fps_buffer)

        fps_text = f"FPS: {int(self._current_fps)}"

        # Color logic: Green for good, Yellow for ok, Red for lag
        if self._current_fps >= FPS * 0.9:
            color = (0, 255, 0)
            lag_label = ""
        elif self._current_fps >= FPS * 0.7:
            color = (255, 255, 0)
            lag_label = ""
        else:
            color = (255, 50, 50)
            lag_label = " ! LAG !"

        # Render background for readability
        surf = self._font.render(fps_text + lag_label, True, color)
        bg_rect = surf.get_rect(topright=(screen.get_width() - 10, 10))

        # Draw a small shadow/outline for better visibility on any background
        shadow = self._font.render(fps_text + lag_label, True, (0, 0, 0))
        screen.blit(shadow, (bg_rect.x + 1, bg_rect.y + 1))
        screen.blit(surf, bg_rect)


class ScreenEffectHUD:
    """
    Displays a fullscreen overlay effect that can either fade out or remain persistent.
    Reusable for various status effects like damage (blood), slow (ice), or Last Stand.
    """

    DURATION = 2.0  # Default fade duration in seconds

    def __init__(self, image_path: str, persistent: bool = False):
        self._image_path = image_path
        self._image: pygame.Surface = None
        self._trigger_time: float = 0.0
        self._active: bool = False
        self._persistent = persistent

    def _load(self, screen_size: tuple):
        """Lazy-load and scale the effect image to match the screen size."""
        if self._image is not None and self._image.get_size() == screen_size:
            return
        try:
            raw = pygame.image.load(self._image_path).convert_alpha()
            self._image = pygame.transform.scale(raw, screen_size)
        except FileNotFoundError:
            print(f"[ScreenEffectHUD] Missing image asset: {self._image_path}")
            # Fallback to an empty surface to prevent crashes
            self._image = pygame.Surface(screen_size, pygame.SRCALPHA)

    def trigger(self):
        """Activate the effect. If not persistent, it will start fading."""
        self._active = True
        self._trigger_time = time.time()

    def stop(self):
        """Force-stop the effect."""
        self._active = False

    def draw(self, screen: pygame.Surface):
        """Update alpha and draw the effect to the screen if active."""
        if not self._active:
            return

        self._load(screen.get_size())

        if self._persistent:
            alpha = 255
        else:
            elapsed = time.time() - self._trigger_time
            # Calculate linear fade-out based on DURATION
            t = max(0.0, 1.0 - elapsed / self.DURATION)

            if t <= 0:
                self._active = False
                return
            alpha = int(255 * t)

        self._image.set_alpha(alpha)
        screen.blit(self._image, (0, 0))


class BloodEffectHUD(ScreenEffectHUD):
    """Triggers on HP loss."""

    IMAGE_PATH = "assets/textures/ui/screen_effect/blood_effect_screen.png"

    def __init__(self):
        super().__init__(self.IMAGE_PATH)
        self._last_hp: int = None

    def update(self, local_player):
        current_hp = local_player.hp.value
        if self._last_hp is not None and current_hp < self._last_hp:
            self.trigger()
        self._last_hp = current_hp


class IceEffectHUD(ScreenEffectHUD):
    """Triggers on ghost touch."""

    IMAGE_PATH = "assets/textures/ui/screen_effect/ice_effect.png"

    def __init__(self):
        super().__init__(self.IMAGE_PATH)
        self._last_ghost_touched: bool = False

    def update(self, local_player):
        current = local_player.ghost_touched.value
        if current and not self._last_ghost_touched:
            self.trigger()
        self._last_ghost_touched = current


class HumanLastStandEffectHUD(ScreenEffectHUD):
    """Persistent overlay for Human Last Stand."""

    IMAGE_PATH = "assets/textures/ui/screen_effect/human_last_stand.png"

    def __init__(self):
        super().__init__(self.IMAGE_PATH, persistent=True)

    def update(self, local_player):
        if local_player.last_stand_active.value:
            if not self._active:
                self.trigger()
        else:
            self.stop()


class VampireLastStandEffectHUD(ScreenEffectHUD):
    """Persistent overlay for Vampire Last Stand."""

    IMAGE_PATH = "assets/textures/ui/screen_effect/vampire_last_stand.png"

    def __init__(self):
        super().__init__(self.IMAGE_PATH, persistent=True)

    def update(self, local_player):
        if local_player.last_stand_active.value:
            if not self._active:
                self.trigger()
        else:
            self.stop()

class ScreenShakeHUD:
    """
    Applies a screen shake effect by offsetting the blit position.
    Triggered externally via trigger().
    """

    def __init__(self):
        self._active = False
        self._trigger_time = 0.0
        self._duration = 2.0
        self._intensity = 10  # max pixel offset
        self.offset = (0, 0)  # current frame offset to apply

    def trigger(self, duration=2.0, intensity=10):
        self._active = True
        self._trigger_time = time.time()
        self._duration = duration
        self._intensity = intensity

    def update(self):
        """
        Call every frame. Updates self.offset which
        the camera should apply when blitting.
        """
        if not self._active:
            self.offset = (0, 0)
            return

        elapsed = time.time() - self._trigger_time
        t = max(0.0, 1.0 - elapsed / self._duration)

        if t <= 0:
            self._active = False
            self.offset = (0, 0)
            return

        # ==========================================
        # SHAKE — random offset scaled by fade
        # ==========================================
        magnitude = int(self._intensity * t)
        self.offset = (
            random.randint(-magnitude, magnitude),
            random.randint(-magnitude, magnitude)
        )