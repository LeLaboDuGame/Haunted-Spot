import pygame
from pyreverb.reverb import *

from src.config import *
from src.entities.human import Human
from src.entities.player import Player
from src.settings import SETTINGS


@ReverbManager.reverb_object_attribute
class Vampire(Player):
    """
    This is the vampire roaaaaaahhhh!
    """

    def __init__(self, pos, current_room_key, player_character_indices, belonging_membership: int = None):

        super().__init__(pos, current_room_key, player_character_indices, additional_sync_vars={},
                         belonging_membership=belonging_membership)
        # ---------------------
        #  SETTINGS
        # ---------------------
        self.attacking = False
        self.attack_timer = 0

        self.attack_cooldown = 0
        self.attack_delay = VAMPIRE_ATTACK_DELAY
        self.attack_rect = None
        self.humans_list: list[Human] = []

    def on_init_from_server(self):
        time.sleep(0.2)  # Wait for the player to be created
        self.humans_list = ReverbManager.get_all_ro_by_type(Human)

    def on_init_from_client(self):
        self.on_check_key.append(self.check_if_attack_key_pressed)
        super().on_init_from_client()

    def check_if_attack_key_pressed(self, keys: dict[int, bool] = None):
        if keys[pygame.key.key_code(SETTINGS.key_binds["attack"])]:
            #self.attack()
            print("Attack !")

    def attack(self):
        """
        Client-side attack trigger.
        Starts the attack animation and requests the server
        to perform the authoritative damage check.
        """
        if self.attack_cooldown > 0:
            return

        self.attacking = True
        self.attack_timer = 15  # number of frames the attack stays active
        self.attack_cooldown = self.attack_delay

        self.attack_rect = self.get_attack_rect()

        self.compute_server(self.server_attack)

    def server_attack(self):
        """
        Server-side attack validation.
        Checks if the attack hitbox overlaps with any player
        and applies damage if a collision occurs.
        """

        attack_rect = self.get_attack_rect()

        for player in ReverbManager.get_all_ro_by_type(Player):

            """
            FOR DEBUG
            print("attack:", attack_rect)
            print("player:", player.rect)

            print("overlap_x:",
                  min(attack_rect.right, player.rect.right)
                  - max(attack_rect.left, player.rect.left))

            print("overlap_y:",
                  min(attack_rect.bottom, player.rect.bottom)
                  - max(attack_rect.top, player.rect.top))

            """

            if attack_rect.colliderect(player.rect):
                player.take_damage(1)

    def get_attack_rect(self):
        """
        SERVER
        Compute and returns the attack in the direction facing : 8 different angles
        ATTACK_WIDTH and ATTACK_HEIGHT in config.py
        """

        dx, dy = self.facing.value

        cx, cy = self.rect.centerx, self.rect.centery

        # Horizontal position
        if dx == 1:  # right
            x = self.rect.right
        elif dx == -1:  # left
            x = self.rect.left - ATTACK_WIDTH
        else:  # center (vertical attack)
            x = cx - ATTACK_WIDTH // 2

        # Vertical position
        if dy == 1:  # down
            y = self.rect.bottom
        elif dy == -1:  # up
            y = self.rect.top - ATTACK_HEIGHT
        else:  # center (horizontal attack)
            y = cy - ATTACK_HEIGHT // 2

        return pygame.Rect(x, y, ATTACK_WIDTH, ATTACK_HEIGHT)

    def debug_draw(self, screen, camera):
        """
        CLIENT
        DEBUG FUNCTION
        draw the attack hitbox and the vampire hitbox
        """

        # Vampire body hitbox ( you will not be able to see the vampire if u do this )
        # camera.draw_rect(screen, (255, 0, 255), self.rect)

        # Attack hitbox if attacking
        if hasattr(self, "attack_rect"):
            camera.draw_rect(screen, (255, 0, 0), self.attack_rect)

    def tuple_to_anim(self, facing):
        """
        HELPER FUNCTION for update_client
        CLIENT

        Convert a movement vector into one of the four
        animation directions (front, back, left, right)

        """

        dx, dy = facing

        if abs(dx) >= abs(dy):
            return "right" if dx > 0 else "left"
        else:
            return "front" if dy > 0 else "back"
