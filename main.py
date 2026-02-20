import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
import itertools

import pynput


SHIP_CHAR = '^'


@dataclass
class Config:
    width: int
    height: int
    n_rows: int
    n_per_row: int
    n_space_between_enemies: int
    n_frames_per_second: int
    n_frames_per_enemy_move: int

    @property
    def width_enemy_block(self):
        return self.n_per_row * (1 + self.n_space_between_enemies) - self.n_space_between_enemies


@dataclass
class Enemies:
    """track by ix"""
    n_rows: int
    n_per_row: int
    type_map: dict[tuple[int, int], str]
    alive_map: dict[tuple[int, int], bool]

    @property
    def draw_enemy_row(self) -> int:
        """Get width of enemy block; we draw with a space between"""
        return self.n_per_row * 2 - 1

    def get_enemy(self, i: int, j: int) -> str:
        if self.alive_map[(i, j)]:
            return self.type_map[(i, j)]
        else:
            return ' '

    @classmethod
    def initialize(cls, n_rows: int, n_per_row: int) -> 'Enemies':
        array_ixes = [(i, j) for i in range(n_rows) for j in range(n_per_row)]

        type_map = {}
        alive_map = {}
        for i, j in array_ixes:
            type_map[(i, j)] = 'A'
            alive_map[(i, j)] = True

        return cls(n_rows=n_rows, n_per_row=n_per_row, type_map=type_map, alive_map=alive_map)



@dataclass
class State:
    step: int
    enemies: Enemies
    enemy_block_offset: tuple[int, int]
    enemies_going_right: bool
    enemy_move_countdown: int
    last_key: str | None
    ship_offset: int


def initialize_state(config: Config) -> 'State':
    """Assume XXX BLARP"""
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
    cur_row, cur_column = state.enemy_block_offset
    next_countdown: int 
    if state.enemy_move_countdown - 1 == 0:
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
        next_row = cur_row
        next_column = cur_column
        new_direction = state.enemies_going_right
        next_countdown = state.enemy_move_countdown - 1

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
    row = ''
    for j in range(config.n_per_row - 1):
        row += state.enemies.get_enemy(row_ix, j)
        row += ' ' * config.n_space_between_enemies

    row += state.enemies.get_enemy(row_ix, config.n_per_row - 1)

    return row


def draw_screen(config: Config, state: State) -> None:
    output_rows = []

    cur_row, cur_column = state.enemy_block_offset

    blank_row = ' ' * config.width
    border_row = '-' * config.width

    output_rows.append(border_row)

    for _ in range(0, cur_row):
        output_rows.append(blank_row)

    for i in range(config.n_rows):
        enemy_row = draw_enemy_row(config, state, i)
        output_rows.append(' ' * cur_column + enemy_row + ' ' * (config.width - cur_column - len(enemy_row)))

    for _ in range(cur_row + config.n_rows, config.height - 1):
        output_rows.append(blank_row)

    ship_row = ' ' * state.ship_offset + SHIP_CHAR + ' ' * (config.width - state.ship_offset - 1)
    output_rows.append(ship_row)

    output_rows.append(border_row)

    print('\033c')
    print('\n'.join(f'\r|{row}|'for row in output_rows))


@contextmanager
def push_key_presses_to_queue(queue: asyncio.Queue):
    def on_press(k):
        queue.put_nowait(k)

    with pynput.keyboard.Listener(on_press=on_press):
        yield
 

async def main():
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
        nonlocal state
        while True:
            state.last_key = await key_queue.get()

    async def animation_loop(config: Config):
        nonlocal state
        while True:
            draw_screen(conf, state)
            state = step_forward(conf, state)
            await asyncio.sleep(1 / conf.n_frames_per_second)

            if state.enemy_block_offset[0] + config.n_rows > config.height:
                break

        print('\n\n GAME OVER')


    with push_key_presses_to_queue(key_queue):
        await asyncio.gather(animation_loop(conf), handle_input())

if __name__ == '__main__':
    asyncio.run(main())

