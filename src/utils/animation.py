import threading
import time

import pygame
from pygame import Vector2


class Animation:
    def __init__(self, *image_paths: pygame.Surface, frame_rate: int = 10, starting_frame: int = 0,
                 anchor: str | Vector2 = "topleft"):
        """
        A class to manage animation
        :param image_paths: The image paths of the animation
        :param frame_rate: The frame rate of the animation (frame per second)
        :param starting_frame: The starting frame of the animation
        :param anchor: The anchor of the animation
        """
        self.frame_anchor = anchor
        if len(image_paths) <= starting_frame < 0:
            raise Exception("Starting frame is out of range !")
        self.frames: list[pygame.Surface] = [pygame.image.load(image) for image in image_paths]

        self.frame_index: int = starting_frame
        self.frame_rate: int = frame_rate
        self.is_animating: bool = False
        self.is_stopped: bool = True

    def get_actual_tile(self) -> pygame.Surface:
        """
        Get the actual frame of the animation
        :return: The actual frame
        """
        return self.frames[self.frame_index]

    def draw_actual_tile(self, dest: pygame.Surface):
        """
        Draw the actual frame of the animation on the destination surface
        :param dest: The destination surface
        """
        dest.fill((0, 0, 0, 0))
        dest.blit(self.frames[self.frame_index], self.frames[self.frame_index].get_rect(**{self.frame_anchor: (0, 0)}))

    def get_frame_by_index(self, index: int = 0) -> pygame.Surface:
        """
        Get an image by its index
        :param index: The index of the image
        :return: The image
        """
        if len(self.frames) <= index < 0:
            raise Exception("Index is out of range !")
        return self.frames[index]

    def next(self, step: int = 1):
        """
        Go to the next frame
        :param step: The step to go (reversed = negative)
        """
        self.frame_index = (self.frame_index + step) % len(self.frames)

    def play(self, dest: pygame.Surface, step: int = 1):
        """
        Play the animation
        :param dest: The destination surface
        :param step: The step to go (reversed = negative)
        """
        if self.is_animating:
            return
        self.is_animating = True
        threading.Thread(target=self._run, args=(dest, step), daemon=True).start()

    def stop(self):
        """
        Stop the animation
        """
        self.is_animating = False

    def wait_until_stopped(self):
        """
        Wait until the animation is stopped
        """
        while not self.is_stopped:
            time.sleep(0.01)

    def _run(self, dest: pygame.Surface, step: int = 1):
        """
        Thread function to run the animation
        :param dest: The destination surface
        :param step: The step to go (reversed = negative)
        """
        self.is_stopped = False
        while self.is_animating:
            self.draw_actual_tile(dest)
            self.next(step)
            time.sleep(1 / self.frame_rate)
        self.is_stopped = True


class Animator:
    def __init__(self, **animations: Animation):
        self.animations: dict[str, Animation] = animations
        self.current_animation: Animation = None
        self.is_playing: bool = False
        self.currently_wait_to_stop:bool = False
        print("Animation manager initialized !")

    def play(self, name: str, dest: pygame.Surface, step: int = 1):
        """
        Play an animation and stop the current one if it is not the same animation
        :param name: The name of the animation
        :param dest: The destination surface
        :param step: The step to go (reversed = negative)
        """
        threading.Thread(target=self._run, args=(name, dest, step), daemon=True).start()

    def _run(self, name: str, dest: pygame.Surface, step: int = 1):
        """
        Thread function to run the animation
        :param name: The name of the animation
        :param dest: The destination surface
        :param step: The step to go (reversed = negative)
        """
        if not self.current_animation or self.animations[name] != self.current_animation:
            if self.current_animation:
                self.current_animation.stop()

            self.current_animation = self.animations[name]
            self.current_animation.play(dest, step)
            self.current_animation.wait_until_stopped()
            self.current_animation = None

    def get_animation(self, name: str) -> Animation:
        """
        Get an animation
        :param name: The name of the animation
        :return: The animation
        """
        if name not in self.animations:
            raise Exception(f"Animation {name} not found !")
        return self.animations[name]

    def stop(self):
        """
        Stop the current animation
        """
        if not self.current_animation:
            return
        self.current_animation.stop()

