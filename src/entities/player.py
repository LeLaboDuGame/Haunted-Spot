import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.settings import SETTINGS
from src.utils.animation import Animator, Animation


@ReverbManager.reverb_object_attribute
class Player(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, current_room=None, belonging_membership: int = None):
        """
        :param pos: The initial position of the player
        :param current_room: The room where the player actually is
        """
        self.animator = None
        self.pos = SyncVar(pos)
        self.current_room = SyncVar(current_room if current_room is not None else [0, 0])

        self.facing = "front"
        self.is_moving = False

        # Load animations into the animator

        self.image = None
        self.rect = None
        self.old_pos = Vector2(self.pos.get())

        super().__init__(self.pos, self.current_room, belonging_membership=belonging_membership)

    def on_init_from_server(self):
        self.image = pygame.Surface((26, 41))
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]


    def on_init_from_client(self):
        anim_folder_path = "assets/textures/characters/human-1/animation/running"  # Animation folder path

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
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]
        self.update_client()

    def update_client(self):
        """
        This will update the player on the client (position, sprite, etc...)
        """
        while self.is_alive:
            self.movements()  # Take movements into consideration

            # Facing
            changed_pos = Vector2(self.pos.get()) - self.old_pos
            if changed_pos.x != 0:
                self.facing = "left" if changed_pos.x < 0 else "right"
            elif changed_pos.y != 0:
                self.facing = "back" if changed_pos.y < 0 else "front"

            # Is moving?
            self.is_moving = Vector2(self.pos.get()) != self.old_pos

            # Play animation if moving
            if self.is_moving:
                self.animator.play(self.facing, step=1)
                self.image = self.animator.get_current_frame()
            else:
                self.animator.stop()
                self.image = self.animator.get_animation_by_name(self.facing).get_frame_by_index(0)

            self.update_rect()  # update the player's rect'
            self.old_pos = Vector2(self.pos.get())  # update the old position
            time.sleep(1 / FPS)

    def update_rect(self):
        """
        Update the player's rect according to the image rect and position
        """
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

    def block_collisions(self, actual_pos: Vector2, movement: Vector2, wall_colliders: list):
        """
        This function will check for collisions between this player and the colliders' rect
        :param actual_pos: The actual position of the player
        :param movement: The movement of the player to check
        :param wall_colliders: The list containing the wall colliders to check collisions for
        """
        new_pos = actual_pos + movement
        self.rect.x = int(new_pos.x)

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

    def on_movement(self, changed_pos: tuple[int, int]):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        """

        wall_colliders = self._room_manager.get_player_colliders(self.uid)
        movement = Vector2(changed_pos)
        self.block_collisions(Vector2(self.pos.get()), movement, wall_colliders)
        self.update_rect()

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

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.on_movement, tuple(changed_pos))
