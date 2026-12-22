extends Node
## 程序化音效：不依赖任何素材文件，运行时合成 PCM
## 命名集合：hit / hit_heavy / parry / execute / dash / shoot / bullet_hit / break / hurt / chime / clear

const RATE := 22050

var _pool: Array = []
var _next := 0
var _streams := {}
var _music_player: AudioStreamPlayer
var _music_streams := {}
var _music_mode := ""
var _music_target_db := -18.0
var _music_fade := 1.0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in 10:
		var p := AudioStreamPlayer.new()
		p.bus = "Master"
		add_child(p)
		_pool.append(p)
	_streams["hit"] = _gen(0.085, 460.0, 110.0, 0.35, 0.60)
	_streams["hit_heavy"] = _gen(0.16, 210.0, 48.0, 0.42, 0.85)
	_streams["parry"] = _gen(0.22, 880.0, 1500.0, 0.08, 0.55)
	_streams["execute"] = _gen(0.36, 320.0, 38.0, 0.5, 0.9)
	_streams["dash"] = _gen(0.13, 720.0, 190.0, 0.55, 0.34)
	_streams["shoot"] = _gen(0.08, 1150.0, 480.0, 0.28, 0.3)
	_streams["bullet_hit"] = _gen(0.07, 900.0, 380.0, 0.4, 0.28)
	_streams["break"] = _gen(0.26, 820.0, 140.0, 0.32, 0.5)
	_streams["hurt"] = _gen(0.22, 270.0, 76.0, 0.5, 0.6)
	_streams["chime"] = _gen(0.26, 880.0, 1320.0, 0.0, 0.32)
	_streams["clear"] = _gen(0.5, 520.0, 1040.0, 0.05, 0.38)
	_streams["tele"] = _gen(0.16, 300.0, 900.0, 0.12, 0.3)
	_streams["crit"] = _gen(0.18, 1400.0, 420.0, 0.12, 0.62)
	_streams["dodge"] = _gen(0.30, 1300.0, 520.0, 0.05, 0.42)
	_streams["buy"] = _gen(0.20, 660.0, 990.0, 0.02, 0.42)
	_streams["select"] = _gen(0.10, 780.0, 880.0, 0.05, 0.30)
	_streams["victory"] = _gen(0.9, 330.0, 660.0, 0.06, 0.5)
	_streams["warn"] = _gen(0.32, 240.0, 180.0, 0.25, 0.45)
	_music_player = AudioStreamPlayer.new()
	_music_player.bus = "Master"
	_music_player.volume_db = -60.0
	add_child(_music_player)

func _gen(dur: float, f0: float, f1: float, noise: float, vol: float) -> AudioStreamWAV:
	var n := int(dur * float(RATE))
	var data := PackedByteArray()
	data.resize(n * 2)
	var phase := 0.0
	for i in n:
		var t := float(i) / float(n)
		var f := lerpf(f0, f1, t)
		phase += TAU * f / float(RATE)
		var env := pow(1.0 - t, 2.0)
		var s := sin(phase) * (1.0 - noise) + randf_range(-1.0, 1.0) * noise
		data.encode_s16(i * 2, int(clampf(s * env * vol, -1.0, 1.0) * 32767.0))
	var st := AudioStreamWAV.new()
	st.format = AudioStreamWAV.FORMAT_16_BITS
	st.mix_rate = RATE
	st.stereo = false
	st.data = data
	return st

## ---------- 程序化 BGM ----------
## 三套循环：calm（探索，低频铺底 + 远处钟声）/ battle（鼓点 + 低音）/ boss（更快的双踩 + 不协和低音）
func set_music(mode: String) -> void:
	if mode == _music_mode:
		return
	_music_mode = mode
	if mode == "":
		_music_target_db = -60.0
		return
	if not _music_streams.has(mode):
		_music_streams[mode] = _gen_music(mode)
	_music_player.stream = _music_streams[mode]
	_music_target_db = -20.0 if mode == "calm" else -16.0
	_music_fade = 0.0
	_music_player.volume_db = -50.0
	_music_player.play()

func _process(delta: float) -> void:
	_music_fade = minf(1.0, _music_fade + delta * 2.2)
	_music_player.volume_db = lerpf(_music_player.volume_db, _music_target_db * _music_fade, clampf(delta * 3.0, 0.0, 1.0))

func _gen_music(kind: String) -> AudioStreamWAV:
	const MR := 16000          # 音乐采样率再降一档，生成快、省内存
	var dur := 4.0 if kind != "calm" else 6.0
	var n := int(dur * float(MR))
	var data := PackedByteArray()
	data.resize(n * 2)
	var beat := 0.5 if kind == "battle" else 0.4
	var drone_f := 55.0 if kind != "boss" else 41.2
	var drone_f2 := 82.5 if kind != "boss" else 61.7
	for i in n:
		var t := float(i) / float(MR)
		var s := 0.0
		# 低频铺底（轻微拍频，制造不安感）
		s += sin(TAU * drone_f * t) * 0.22
		s += sin(TAU * drone_f2 * t + 0.7) * 0.12
		if kind == "calm":
			# 6 秒一次的远处钟声 + 缓慢呼吸
			s *= 0.75 + 0.25 * sin(TAU * t / dur)
			var bell_phase := fmod(t, dur * 0.5)
			if bell_phase < 1.6:
				var k := bell_phase / 1.6
				s += sin(TAU * 440.0 * bell_phase) * pow(1.0 - k, 3.0) * 0.16
				s += sin(TAU * 660.0 * bell_phase) * pow(1.0 - k, 4.0) * 0.08
		else:
			# 鼓组：底鼓 + 军鼓 + 踩镲
			var bp := fmod(t, beat)
			var bf := 58.0 - 22.0 * (bp / beat)
			var kick_env := pow(1.0 - bp / beat, 4.0)
			s += sin(TAU * bf * bp) * kick_env * 0.42
			var bb := fmod(t, beat * 2.0)
			if bb >= beat:
				var sn := (bb - beat) / 0.12
				if sn < 1.0:
					s += randf_range(-1.0, 1.0) * pow(1.0 - sn, 2.5) * 0.22
			var hp := fmod(t, beat * 0.5)
			if hp < 0.05:
				s += randf_range(-1.0, 1.0) * (1.0 - hp / 0.05) * 0.07
			# 战斗时的脉冲低音
			var pulse := 1.0 if fmod(t, beat) < 0.12 else 0.0
			s += sin(TAU * (110.0 if kind == "battle" else 98.0) * t) * pulse * 0.10
		# 首尾交叠淡入淡出，避免循环点爆音
		var edge := minf(1.0, minf(t / 0.05, (dur - t) / 0.05))
		data.encode_s16(i * 2, int(clampf(s * edge, -1.0, 1.0) * 32767.0))
	var st := AudioStreamWAV.new()
	st.format = AudioStreamWAV.FORMAT_16_BITS
	st.mix_rate = MR
	st.stereo = false
	st.data = data
	st.loop_mode = AudioStreamWAV.LOOP_FORWARD
	st.loop_begin = 0
	st.loop_end = n
	return st

func play(name: String, pitch_jitter: float = 0.12, vol_db: float = 0.0) -> void:
	if not _streams.has(name):
		return
	var p: AudioStreamPlayer = _pool[_next]
	_next = (_next + 1) % _pool.size()
	p.stream = _streams[name]
	p.pitch_scale = 1.0 + randf_range(-pitch_jitter, pitch_jitter)
	p.volume_db = vol_db
	p.play()
