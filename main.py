""" Toy programming exercise for recurse center

Key components:
1. Before gameplay, define the Config object
2. The Config object is used to initialize the State
3. Gameplay runs two async loops:
    a. first loop monitors and captures key presses from the user
    b. second loop steps time forward, draws screen, updates state,
       and monitors for game over conditions

Notes:
- run on python 3.13 and requires pynput~=1.8
- everything was self-written, but claude code assisted on keypress
  capture (got stuck; claude code led to design decision to capture
  key presses via updates to an asyncio Queue object)
"""
import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
import itertools

import pynput


SHIP_CHAR = '^'


@dataclass
class Config:
    """Parameters governing setup and gameplay for the 'game'"""

    """Number of pixels across"""
    width: int

    """Number of pixels tall"""
    height: int

    """Number of rows of enemies"""
    n_rows: int

    """Number of enemies per row"""
    n_per_row: int
    
    """Number of pixels between enemies (enemies occupy one pixel)"""
    n_space_between_enemies: int

    """How often the screen should redraw / state should update"""
    n_frames_per_second: int

    """How often the enemies move"""
    n_frames_per_enemy_move: int

    @property
    def width_enemy_block(self):
        """Helper to calculate number of pixels across the enemy block is"""
        return self.n_per_row * (1 + self.n_space_between_enemies) - self.n_space_between_enemies


@dataclass
class Enemies:
    """Track enemy state and type; stored as array with (0, 0) in upper left"""

    """Number of rows of enemies (likely redundant with Config)"""
    n_rows: int

    """Number of enemies per row (likely redundant with Config)"""
    n_per_row: int

    """Type of enemy (in this case, what char represents them (not used)"""
    type_map: dict[tuple[int, int], str]

    """Whether enemy is still alive or not (not used)"""
    alive_map: dict[tuple[int, int], bool]

    def get_enemy(self, i: int, j: int) -> str:
        """Draw enemy at each array index"""
        if self.alive_map[(i, j)]:
            return self.type_map[(i, j)]
        else:
            return ' '

    @classmethod
    def initialize(cls, n_rows: int, n_per_row: int) -> 'Enemies':
        """Initialize given a configuration"""
        array_ixes = [(i, j) for i in range(n_rows) for j in range(n_per_row)]

        type_map = {}
        alive_map = {}
        for i, j in array_ixes:
            type_map[(i, j)] = 'A'
            alive_map[(i, j)] = True

        return cls(n_rows=n_rows, n_per_row=n_per_row, type_map=type_map, alive_map=alive_map)



@dataclass
class State:
    """Track the state of the game - positions, iterations, etc"""

    """Track time steps since game initialized"""
    step: int

    """Track enemy data"""
    enemies: Enemies

    """Where the enemy block's upper left hand corner is"""
    enemy_block_offset: tuple[int, int]

    """Direction of enemy travel"""
    enemies_going_right: bool

    """Track time steps til next enemy move"""
    enemy_move_countdown: int

    """Last key pressed by user"""
    last_key: str | None

    """Where the user's ship is (a column offset)"""
    ship_offset: int


def initialize_state(config: Config) -> 'State':
    """Set up the game based on the config"""
    # Initialize enemies and ship in center of screen
    starting_enemy_column = int((config.width - config.width_enemy_block) / 2)
    starting_ship_column = int(config.width / 2)

    return State(
        step=0,
        enemy_block_offset=(0, starting_enemy_column),
        enemy_move_countdown=config.n_frames_per_enemy_move,
        enemies=Enemies.initialize(
            config.n_rows,
            config.n_per_row,
        ),
        enemies_going_right=True,
        last_key=None,
        ship_offset=starting_ship_column
    )


def step_forward(config: Config, state: State) -> State:
    """Iterate the state forward one step"""
    cur_row, cur_column = state.enemy_block_offset

    # If enemy moves this turn, advance enemy block one step
    next_countdown: int 
    if state.enemy_move_countdown - 1 == 0:
        # Enemies move one column right / left; if at edge, they move down
        change_direction = False
        if state.enemies_going_right:
            next_column = cur_column + 1
            next_row = cur_row
            if next_column + config.width_enemy_block > config.width:
                next_column = cur_column
                next_row = cur_row + 1
                change_direction = True
        else:
            if cur_column > 0:
                next_column = cur_column - 1
                next_row = cur_row
            else:
                next_column = 0
                next_row = cur_row + 1
                change_direction=True

        new_direction = state.enemies_going_right if not change_direction else not state.enemies_going_right

        next_countdown = config.n_frames_per_enemy_move
    else:
        # If no move, advance countdown but maintain position
        next_row = cur_row
        next_column = cur_column
        new_direction = state.enemies_going_right
        next_countdown = state.enemy_move_countdown - 1

    # Check the last key press; if right or left, move the ship
    new_ship_offset = state.ship_offset
    if state.last_key == pynput.keyboard.Key.right:
        new_ship_offset = min(config.width - 1, state.ship_offset + 1)
    elif state.last_key == pynput.keyboard.Key.left:
        new_ship_offset = max(0, state.ship_offset - 1)
    else:
        pass

    return State(
        step=state.step + 1,
        enemies=state.enemies,
        enemy_block_offset=(next_row, next_column),
        enemy_move_countdown=next_countdown,
        enemies_going_right=new_direction,
        last_key=None,
        ship_offset=new_ship_offset,
    )


def draw_enemy_row(config: Config, state: State, row_ix: int) -> str:
    """Check state.enemies to draw the enemy row correctly"""
    row = ''
    for j in range(config.n_per_row - 1):
        row += state.enemies.get_enemy(row_ix, j)
        row += ' ' * config.n_space_between_enemies

    row += state.enemies.get_enemy(row_ix, config.n_per_row - 1)

    return row


def draw_screen(config: Config, state: State) -> None:
    """Draw the screen given the configuration and state"""
    output_rows = []

    cur_row, cur_column = state.enemy_block_offset

    blank_row = ' ' * config.width
    border_row = '-' * config.width

    output_rows.append(border_row)

    # Blank rows before enemy block starts
    for _ in range(0, cur_row):
        output_rows.append(blank_row)

    # Draw enemy block
    for i in range(config.n_rows):
        enemy_row = draw_enemy_row(config, state, i)
        output_rows.append(' ' * cur_column + enemy_row + ' ' * (config.width - cur_column - len(enemy_row)))

    # Draw rows between enemy block and ship
    for _ in range(cur_row + config.n_rows, config.height - 1):
        output_rows.append(blank_row)

    # Draw ship
    ship_row = ' ' * state.ship_offset + SHIP_CHAR + ' ' * (config.width - state.ship_offset - 1)
    output_rows.append(ship_row)

    output_rows.append(border_row)

    # Clear console
    print('\033c')

    # Print rows, and add borders to screen
    print('\n'.join(f'\r|{row}|'for row in output_rows))


@contextmanager
def push_key_presses_to_queue(queue: asyncio.Queue):
    """Route keypresses captured by pynput to an asyncio Queue"""
    def on_press(k):
        queue.put_nowait(k)

    with pynput.keyboard.Listener(on_press=on_press):
        yield
 

async def main():
    """Main loop"""
    conf = Config(
        width=31,
        height=20,
        n_rows=4,
        n_per_row=10,
        n_space_between_enemies=1,
        n_frames_per_second=30,
        n_frames_per_enemy_move=30,
    )

    state = initialize_state(conf)

    key_queue = asyncio.Queue()
    async def handle_input():
        """Route keypresses from queue to the state object"""
        nonlocal state
        while True:
            state.last_key = await key_queue.get()

    async def animation_loop(config: Config):
        """Step time -> draw screen -> update state; detect game over condition"""
        nonlocal state
        while True:
            draw_screen(conf, state)
            state = step_forward(conf, state)
            await asyncio.sleep(1 / conf.n_frames_per_second)

            # Game over if we've reached bottom row
            if state.enemy_block_offset[0] + config.n_rows > config.height:
                break

        print('\n\n GAME OVER')


    with push_key_presses_to_queue(key_queue):
        await asyncio.gather(animation_loop(conf), handle_input())

if __name__ == '__main__':
    asyncio.run(main())

