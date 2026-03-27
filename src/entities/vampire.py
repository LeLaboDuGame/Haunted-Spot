import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.room import ROOM_MANAGER, DoorCollider
from src.settings import SETTINGS
from src.utils.animation import Animator, Animation
from src.entities.player import Player


@ReverbManager.reverb_object_attribute
class Vampire(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, current_room_key, visible_room_keys, belonging_membership: int = None):
        """
        :param pos: The initial position of the player
        :param current_room: The room where the player actually is
        """
        self.pos = SyncVar(pos)
        self.current_room_key = SyncVar(current_room_key if current_room_key is not None else (0, 0))
        self.visible_room_keys = SyncVar(visible_room_keys if visible_room_keys is not None else [(0, 0)])
        self.hp = SyncVar(2)

        self.facing = SyncVar((0, 1))  # gameplay direction facing front
        self.anim_facing = "front"  # animation direction
        self.is_moving = False

        self.attacking = False
        self.attack_timer = 0

        self.attack_cooldown = 0
        self.attack_delay = VAMPIRE_ATTACK_DELAY

        # Load animations into the animator

        self.image = pygame.Surface((26, 41))
        self.rect = pygame.Rect(
            self.pos.get()[0],
            self.pos.get()[1],
            PLAYER_WIDTH,
            PLAYER_HEIGHT
        )

        self.old_pos = Vector2(self.pos.get())

        super().__init__(self.pos, self.current_room_key, self.visible_room_keys,
                         belonging_membership=belonging_membership)

    def on_init_from_client(self):
        anim_folder_path = "assets/textures/characters/vampire"  # Animation folder path

        self.animator: Animator = Animator(
            back=Animation(*[f"{anim_folder_path}/1-running-back-frame-{i}.png" for i in range(1, 5)]),
            front=Animation(
                *[f"{anim_folder_path}/1-running-front-frame-{i}.png" for i in range(1, 5)]),
            left=Animation(
                *[f"{anim_folder_path}/1-running-left-frame-{i}.png" for i in range(1, 5)]),
            right=Animation(
                *[f"{anim_folder_path}/1-running-right-frame-{i}.png" for i in range(1, 5)]))

        self.image = self.animator.get_current_frame()
        self.rect = self.image.get_rect()
        print(self.rect)
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]
        self.update_client()

    def update_client(self):
        """
        Main client update loop.
        Handles animation, attack timers, and sprite updates.
        Runs continuously while the entity is alive.
        """


        while self.is_alive:

            self.movements()

            self.is_moving = Vector2(self.pos.get()) != self.old_pos

            changed_pos = Vector2(self.pos.get()) - self.old_pos

            # Update animation direction only when the character moves
            # (prevents resetting to a default direction when idle)
            if changed_pos != Vector2(0, 0):
                dx = 0 if changed_pos.x == 0 else (1 if changed_pos.x > 0 else -1)
                dy = 0 if changed_pos.y == 0 else (1 if changed_pos.y > 0 else -1)

                self.anim_facing = self.tuple_to_anim((dx, dy))

            if self.is_moving:
                self.animator.play(self.anim_facing, step=1)
                self.image = self.animator.get_current_frame()
            else:
                self.animator.stop()
                self.image = self.animator.get_animation_by_name(self.anim_facing).get_frame_by_index(0)



            if self.attacking:
                self.attack_timer -= 1

                if self.attack_timer <= 0:
                    self.attacking = False
                    if hasattr(self, "attack_rect"):
                        del self.attack_rect

            if self.attacking:
                self.attack_rect = self.get_attack_rect()

            if self.attack_cooldown > 0:
                self.attack_cooldown -= 1

            # Apply red tint so we know it's the vampire
            self._apply_vampire_tint(self.image)



            self.update_rect()
            self.old_pos = Vector2(self.pos.get())

            time.sleep(1 / FPS)

    def _apply_vampire_tint(self, surface):
        """
        Add a red overlay so the sprite looks like a vampire.
        """
        red_overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        red_overlay.fill((120, 0, 0, 80))
        surface.blit(red_overlay, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def update_rect(self):
        self.rect.topleft = self.pos.get()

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

        Compute and returns the attack in the direction facing : 8 different angles
        ATTACK_WIDTH and ATTACK_HEIGHT in config.py
        """

        dx, dy = self.facing.get()

        cx = self.rect.centerx
        cy = self.rect.centery

        # Right
        if dx == 1 and dy == 0:
            return pygame.Rect(self.rect.right, cy - ATTACK_HEIGHT // 2,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Left
        if dx == -1 and dy == 0:
            return pygame.Rect(self.rect.left - ATTACK_WIDTH, cy - ATTACK_HEIGHT // 2,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Down
        if dx == 0 and dy == 1:
            return pygame.Rect(cx - ATTACK_WIDTH // 2, self.rect.bottom,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Up
        if dx == 0 and dy == -1:
            return pygame.Rect(cx - ATTACK_WIDTH // 2, self.rect.top - ATTACK_HEIGHT,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Down-right
        if dx == 1 and dy == 1:
            return pygame.Rect(self.rect.right, self.rect.bottom,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Down-left
        if dx == -1 and dy == 1:
            return pygame.Rect(self.rect.left - ATTACK_WIDTH, self.rect.bottom,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Up-right
        if dx == 1 and dy == -1:
            return pygame.Rect(self.rect.right, self.rect.top - ATTACK_HEIGHT,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

        # Up-left
        if dx == -1 and dy == -1:
            return pygame.Rect(self.rect.left - ATTACK_WIDTH, self.rect.top - ATTACK_HEIGHT,
                               ATTACK_WIDTH, ATTACK_HEIGHT)

    def debug_draw(self, screen, camera):
        """
        DEBUG FUNCTION
        draw the attack hitbox and the vampire hitbox
        """

        # Vampire body hitbox ( you will not be able to see the vampire if u do this )
        #camera.draw_rect(screen, (255, 0, 255), self.rect)

        # Attack hitbox if attacking
        if hasattr(self, "attack_rect"):
            camera.draw_rect(screen, (255, 0, 0), self.attack_rect)

    def block_collisions(self, actual_pos: Vector2, movement: Vector2):
        """
        This function will check for collisions between this player and the colliders' rect
        :param actual_pos: The actual position of the player
        :param movement: The movement of the player to check
        """
        new_pos = actual_pos + movement
        self.rect.x = int(new_pos.x)
        # Get wall colliders rect
        wall_colliders = ROOM_MANAGER.rooms.get(tuple(self.current_room_key.get())).get_colliders_rect(1)
        for hit in wall_colliders:
            if self.rect.colliderect(hit):
                if movement.x > 0:
                    self.rect.right = hit.left
                elif movement.x < 0:
                    self.rect.left = hit.right
                new_pos.x = self.rect.x

        self.rect.y = int(new_pos.y)

        for hit in wall_colliders:
            if self.rect.colliderect(hit):
                if movement.y > 0:
                    self.rect.bottom = hit.top
                elif movement.y < 0:
                    self.rect.top = hit.bottom
                new_pos.y = self.rect.y

        self.pos.set(tuple(new_pos))





    def check_visible_room(self):
        # Check if the player is in a door collider
        visible_room = []
        # Get all door colliders
        doors_col: list[DoorCollider] = ROOM_MANAGER.rooms.get(tuple(self.current_room_key.get())).get_colliders(2)
        for door in doors_col:
            if self.rect.colliderect(door.get_world_rect()):
                visible_room.append(door.get_neighbor_room_key(tuple(self.current_room_key.get())))
        visible_room.append(tuple(self.current_room_key.get()))
        self.visible_room_keys.set(visible_room)

    def check_current_room(self):
        for key, room in ROOM_MANAGER.rooms.items():
            if room is None: # it bugged if i dont do this
                continue

            # Get room rect at position room.position
            room_rect = room.room_rect
            if self.rect.colliderect(room_rect):
                self.current_room_key.set(key)
                return


    def on_movement(self, changed_pos: tuple[int, int]):
        """
        Prevent collision between players and vampires
        and update the hitbox
        """

        movement = Vector2(changed_pos)

        if movement.length() != 0:
            direction = movement.normalize()
            dx = round(direction.x)
            dy = round(direction.y)

            self.facing.set((dx, dy))

        self.block_collisions(Vector2(self.pos.get()), Vector2(*changed_pos))
        self.update_rect()

        self.check_current_room()
        self.check_visible_room()

    def tuple_to_anim(self, facing):
        """
        HELPER FUNCTION for update_client

        Convert a movement vector into one of the four
        animation directions (front, back, left, right)

        """

        dx, dy = facing

        if abs(dx) >= abs(dy):
            return "right" if dx > 0 else "left"
        else:
            return "front" if dy > 0 else "back"


    def movements(self):
        """
        This will check for pressed keys and take into consideration the movements implied
        Only run if it is the owner of the player
        """
        # Check if the player is the owner and if pygame is initialized
        if self.is_owner() and pygame.get_init():
            changed_pos = Vector2(0, 0)
            keys = pygame.key.get_pressed()
            if keys[pygame.key.key_code(SETTINGS.key_binds["left"])]:
                changed_pos.x -= PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["right"])]:
                changed_pos.x += PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["up"])]:
                changed_pos.y -= PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["down"])]:
                changed_pos.y += PLAYER_SPEED

            if keys[pygame.K_SPACE]:
                self.attack()

            if changed_pos != Vector2(0, 0): # if movement detected
                dx = 0 if changed_pos.x == 0 else (1 if changed_pos.x > 0 else -1)
                dy = 0 if changed_pos.y == 0 else (1 if changed_pos.y > 0 else -1)

                # update facing locally for animation
                self.facing.set((dx, dy))

                self.compute_server(self.on_movement, tuple(changed_pos))
