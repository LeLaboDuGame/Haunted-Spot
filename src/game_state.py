class GameState:
    def __init__(self):
        self.paused = False

    def toggle_pause(self):
        self.paused = not self.paused


GAME_STATE = GameState()
