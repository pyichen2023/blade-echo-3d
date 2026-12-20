extends Node
## 程序化音效：不依赖任何素材文件，运行时合成 PCM
## 命名集合：hit / hit_heavy / parry / execute / dash / shoot / bullet_hit / break / hurt / chime / clear

const RATE := 22050

var _pool: Array = []
var _next := 0
var _streams := {}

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

func play(name: String, pitch_jitter: float = 0.12, vol_db: float = 0.0) -> void:
	if not _streams.has(name):
		return
	var p: AudioStreamPlayer = _pool[_next]
	_next = (_next + 1) % _pool.size()
	p.stream = _streams[name]
	p.pitch_scale = 1.0 + randf_range(-pitch_jitter, pitch_jitter)
	p.volume_db = vol_db
	p.play()
