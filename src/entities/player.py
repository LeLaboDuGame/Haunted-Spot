import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.utils.animation import Animator, Animation
from src.utils.tilesmanager import TilesManager


@ReverbManager.reverb_object_attribute
class Player(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, belonging_membership: int = None):
        """
        :param pos: The initial position of the player
        """
        self.pos = SyncVar(pos)
        self.facing = "front"
        self.is_moving = False

        anim_folder_path = "assets/textures/characters/human-1/animation/running"  # Animation folder path

        # Load animations into the animator
        self.animator: Animator = Animator(
            back=Animation(*[f"{anim_folder_path}/1-running-back-frame-{i}.png" for i in range(1, 5)]),
            front=Animation(
                *[f"{anim_folder_path}/1-running-front-frame-{i}.png" for i in range(1, 5)]),
            left=Animation(
                *[f"{anim_folder_path}/1-running-left-frame-{i}.png" for i in range(1, 5)]),
            right=Animation(
                *[f"{anim_folder_path}/1-running-right-frame-{i}.png" for i in range(1, 5)]))

        self.size = Vector2(PLAYER_SIZE, PLAYER_SIZE)

        # Check ./game.py:17 to remove the comment on this part
        # image_to_load = self.game.character_spritesheet.get_sprite(positionX, positionY, self.width, self.height)

        self.image = self.animator.get_current_frame()
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

        self.old_pos = Vector2(self.pos.get())

        super().__init__(self.pos, belonging_membership=belonging_membership)

    def on_init_from_client(self):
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

    def block_collisions(self, actual_pos: Vector2, movement: Vector2):
        """
        This will check if the player collides with any block, if so,
            the player will be correctly replaced outside the
            block's collider

        - Call only on the 'Server' side

        :param actual_pos: The actual position of the player
        :param movement: The movement vector of the player
        """

        # X Axis
        new_pos = actual_pos + movement
        self.rect.x = int(new_pos.x)

        hits = [
            block for block in TilesManager.BLOCKS_GROUP
            if self.rect.colliderect(block.rect)
        ]

        for hit in hits:
            if movement.x > 0:
                self.rect.right = hit.rect.left
            elif movement.x < 0:
                self.rect.left = hit.rect.right

            new_pos.x = self.rect.x

        # Y Axis
        self.rect.y = int(new_pos.y)

        hits = [
            block for block in TilesManager.BLOCKS_GROUP
            if self.rect.colliderect(block.rect)
        ]

        for hit in hits:
            if movement.y > 0:
                self.rect.bottom = hit.rect.top
            elif movement.y < 0:
                self.rect.top = hit.rect.bottom

            new_pos.y = self.rect.y

        self.pos.set(tuple(new_pos))

    def on_movement(self, changed_pos: tuple[int, int]):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        """

        self.block_collisions(Vector2(self.pos.get()), Vector2(changed_pos))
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
            if keys[pygame.K_LEFT]:
                changed_pos.x -= PLAYER_SPEED
            if keys[pygame.K_RIGHT]:
                changed_pos.x += PLAYER_SPEED
            if keys[pygame.K_UP]:
                changed_pos.y -= PLAYER_SPEED
            if keys[pygame.K_DOWN]:
                changed_pos.y += PLAYER_SPEED

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.on_movement, tuple(changed_pos))
