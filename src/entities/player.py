import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.tilesmanager import TilesManager


@ReverbManager.reverb_object_attribute
class Player(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, belonging_membership: int = None):
        """
        :param x: The initial x coordinate of the player's position
        :param y: The initial y coordinate of the player's position
        """
        print(f"{pos=}")

        self.pos = SyncVar(pos)
        self.size = Vector2(PLAYER_SIZE, PLAYER_SIZE)

        # Check ./game.py:17 to remove the comment on this part
        # image_to_load = self.game.character_spritesheet.get_sprite(positionX, positionY, self.width, self.height)

        image_to_load = pygame.surface.Surface(
            [self.size.x, self.size.y])  # Temporary to replace the non-existent image
        image_to_load.fill("gray")  # Temporary
        self.image = pygame.Surface([self.size.x, self.size.y])  # Temporary
        self.image.blit(image_to_load, (0, 0))  # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

        self.facing = "down"

        super().__init__(self.pos, belonging_membership=belonging_membership)

    def on_init_from_client(self):
        self.update()

    def update(self):
        """
        This will update the player (position, sprite, etc...)
        """
        while self.is_alive:
            self.movements()  # Take movements in consideration
            self.update_rect()
            time.sleep(1 / FPS)

    def update_rect(self):
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

    def block_collisions(self, actual_pos: Vector2, movement: Vector2):
        """
        This will check if the player collides with any block, if so
            the player will be correctly replaced outside the
            block's collider

        - Call only on the 'Server' side

        :param new_pos: The expected position of the player, to check if it's colliding with a block.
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

    def allow_movement(self, changed_pos: tuple[int, int]):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        """
        self.update_rect()
        self.block_collisions(Vector2(self.pos.get()), Vector2(changed_pos))
        self.update_rect()

    def movements(self):
        """
        This will check for pressed keys and take into consideration the movements implied
        """
        if self.is_owner():
            changed_pos = Vector2(0, 0)
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LEFT]:
                changed_pos.x -= PLAYER_SPEED
                self.facing = "left"
            if keys[pygame.K_RIGHT]:
                changed_pos.x += PLAYER_SPEED
                self.facing = "right"
            if keys[pygame.K_UP]:
                changed_pos.y -= PLAYER_SPEED
                self.facing = "up"
            if keys[pygame.K_DOWN]:
                changed_pos.y += PLAYER_SPEED
                self.facing = "down"

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.allow_movement, tuple(changed_pos))
