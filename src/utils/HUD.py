import math
import time
import pygame
from pygame import Vector2
from src.config import *

from pyreverb.reverb import ReverbManager
from src.entities.human import Human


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
    LAYERS     = 2

    def draw(self, screen: pygame.Surface, local_player, camera):

        vamp_screen = camera.world_to_screen(*local_player.rect.center)

        for human in ReverbManager.get_all_ro_by_type(Human):

            if not human.ghost_touched.value:
                continue

            elapsed = time.time() - human.ghost_touch_time.value
            t       = max(0.0, 1.0 - elapsed / self.DURATION)
            alpha   = int(self.MAX_ALPHA * t)

            if alpha <= 0:
                continue

            human_screen = camera.world_to_screen(*human.rect.center)

            dx = human_screen[0] - vamp_screen[0]
            dy = human_screen[1] - vamp_screen[1]

            angle = math.atan2(-dy,dx)

            self._draw_arc(
                screen,
                vamp_screen,
                angle,
                alpha
            )

    def _draw_arc(self, screen, center, angle, alpha):

        size = self.RADIUS * 2 + 40

        surf = pygame.Surface((size, size), pygame.SRCALPHA)

        cx = size // 2
        cy = size // 2

        rect = pygame.Rect(
            cx - self.RADIUS,
            cy - self.RADIUS,
            self.RADIUS * 2,
            self.RADIUS * 2
        )

        for i in range(self.LAYERS):

            t = i / self.LAYERS

            radius_offset = int(t * 12)

            glow_alpha = int(alpha * (1.0 - t) * 0.5)

            color = (0, 140, 255, glow_alpha)

            glow_rect = pygame.Rect(
                rect.x - radius_offset,
                rect.y - radius_offset,
                rect.width + radius_offset * 2,
                rect.height + radius_offset * 2
            )

            pygame.draw.arc(
                surf,
                color,
                glow_rect,
                angle - self.ARC_ANGLE / 2,
                angle + self.ARC_ANGLE / 2,
                self.THICKNESS
            )

        screen.blit(
            surf,
            (center[0] - cx, center[1] - cy),
            special_flags=pygame.BLEND_RGBA_ADD
        )

class GhostVisionHUD:
    """
    Draws a soft blurry white cone in world space showing where each ghost is looking.
    Visible to all players.
    """

    def draw(self, screen: pygame.Surface, camera):
        from src.entities.ghost import Ghost

        for ghost in ReverbManager.get_all_ro_by_type(Ghost):
            if not ghost.is_active.value:
                continue
            self._draw_cone(screen, ghost, camera)

    def _draw_cone(self, screen: pygame.Surface, ghost, camera):

        center = Vector2(ghost.rect.center)
        facing = Vector2(ghost.facing.value)

        if facing.length() == 0:
            facing = Vector2(1, 0)
        else:
            facing.normalize_ip()

        # Build cone points in world space then convert to screen
        screen_center = camera.world_to_screen(center.x, center.y)

        points = [screen_center]
        steps  = 30
        for i in range(steps + 1):
            t     = i / steps
            angle = -GHOST_VISION_ANGLE / 2 + t * GHOST_VISION_ANGLE
            dir   = facing.rotate(angle)
            tip   = center + dir * GHOST_VISION_RADIUS
            points.append(camera.world_to_screen(tip.x, tip.y))

        # Layered blurry effect — multiple passes with decreasing alpha
        layers = [
            (6, 18),
            (3, 25),
            (0, 35),
        ]

        for shrink, alpha in layers:
            surf = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            # Shrink the cone slightly per layer for a soft edge
            if shrink > 0:
                shrunk = self._shrink_polygon(points, shrink)
            else:
                shrunk = points
            pygame.draw.polygon(surf, (255, 255, 255, alpha), shrunk)
            screen.blit(surf, (0, 0))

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

    def draw(self, screen: pygame.Surface, player, camera):

        if player.player_character == "vampire":
            max_charges   = VAMPIRE_DASH_CHARGES
            recharge_time = VAMPIRE_DASH_RECHARGE
        else:
            max_charges   = HUMAN_DASH_CHARGES
            recharge_time = HUMAN_DASH_RECHARGE

        # Pulse factor for ready charges
        pulse = 0.5 + 0.5 * math.sin(time.time() * 6)

        s = self.SQUARE_SIZE
        g = self.SQUARE_GAP

        for i in range(max_charges):
            world_x = player.rect.x + i * (s + g)
            world_y = player.rect.y - 10
            sx, sy  = camera.world_to_screen(world_x, world_y)

            if i < player.dash_charges:
                # Ready — full square with pulsing glow outline
                alpha = int(120 + 60 * pulse)

                # Full fill
                surf = pygame.Surface((s, s), pygame.SRCALPHA)
                surf.fill((0, 220, 255, alpha))
                screen.blit(surf, (sx, sy))

                # Glow outline (same square shape, slightly larger)
                glow_a = int(50 * pulse)
                glow   = pygame.Surface((s, s), pygame.SRCALPHA)
                glow.fill((0, 220, 255, glow_a))
                screen.blit(glow, (sx, sy), special_flags=pygame.BLEND_RGBA_ADD)

            else:
                charge_index = i - player.dash_charges

                # Dark background
                bg = pygame.Surface((s, s), pygame.SRCALPHA)
                bg.fill((40, 60, 80, 80))
                screen.blit(bg, (sx, sy))

                if 0 <= charge_index < len(player._dash_recharge_timers):
                    # Recharging — fill from bottom up
                    progress = min(1.0, player._dash_recharge_timers[charge_index].get_elapsed_time() / recharge_time)
                    fill_h   = int(s * progress)
                    if fill_h > 0:
                        fill = pygame.Surface((s, fill_h), pygame.SRCALPHA)
                        fill.fill((0, 220, 255, 90))
                        screen.blit(fill, (sx, sy + (s - fill_h)))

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

            hp  = max(0, min(humans[uid].hp.value, 2))
            screen.blit(portrait["images"][hp], portrait["pos"])