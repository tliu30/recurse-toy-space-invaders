import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
import itertools

import pynput


@dataclass
class Config:
    width: int
    height: int
    n_rows: int
    n_per_row: int
    n_space_between_enemies: int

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
    last_key: str | None


def initialize_state(config: Config) -> 'State':
    """Assume XXX BLARP"""
    starting_column = int((config.width - config.width_enemy_block) / 2)

    return State(
        step=0,
        enemy_block_offset=(0, starting_column),
        enemies=Enemies.initialize(
            config.n_rows,
            config.n_per_row,
        ),
        enemies_going_right=True,
        last_key=None,
    )


def step_forward(config: Config, state: State) -> State:
    cur_row, cur_column = state.enemy_block_offset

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

    return State(
        step=state.step + 1,
        enemies=state.enemies,
        enemy_block_offset=(next_row, next_column),
        enemies_going_right=new_direction,
        last_key=None,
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

    for _ in range(cur_row + config.n_rows, config.height):
        output_rows.append(blank_row)

    output_rows.append(border_row)

    print('\033c')
    print('\n'.join(f'\r|{row}|'for row in output_rows))
    print(f'\n\nLast key: {state.last_key}')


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
            await asyncio.sleep(1)

            if state.enemy_block_offset[0] + config.n_rows > config.height:
                break

        print('\n\n GAME OVER')


    with push_key_presses_to_queue(key_queue):
        await asyncio.gather(animation_loop(conf), handle_input())

if __name__ == '__main__':
    asyncio.run(main())

