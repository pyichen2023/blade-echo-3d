extends Node
## 全局信号总线

signal hit_landed(pos: Vector2, amount: float, heavy: bool, dir: Vector2, crit: bool)
signal enemy_died(pos: Vector2, reward: int, enemy: Node)
signal combo_changed(count: int)
signal player_hp_changed(hp: float, max_hp: float)
signal player_damaged(amount: float)
signal player_stamina_changed(value: float, max_value: float)
signal player_charge_slash(power: float)
signal parry_success
signal perfect_dodge
signal execute_landed(pos: Vector2)
signal enemy_broken(enemy: Node)
signal room_cleared(room: int)
signal wave_changed(wave: int, total: int)
signal player_shoot
signal upgrade_chosen(id: String)
signal boss_phase(phase: int)
signal victory
signal player_died
signal currency_changed(amount: int, total: int)
signal player_level_up(level: int)
signal enemy_spawned(enemy: Node)
signal boss_dialogue(line: String, dur: float)
signal pot_broken(pos: Vector3, reward: int, heal: float)
