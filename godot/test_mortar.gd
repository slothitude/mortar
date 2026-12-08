extends SceneTree
## MORTAR bridge runtime verification — headless script-mode harness.
## mortar_client.gd is READ-ONLY: this harness drives its static API as-is.
## Run:
##   godot --headless --path C:/Users/aaron/mortar/godot --script test_mortar.gd
## Exit code: 0 = PASS, 1 = FAIL.
##
## Script-mode notes (Godot 4 headless):
## - A --script must extend MainLoop; SceneTree qualifies, which also satisfies
##   MortarClient's hard requirement that Engine.get_main_loop() is a SceneTree.
## - MortarClient is loaded by path (preload) because class_name registration
##   depends on an editor scan that script mode does not perform.
## - Dual trigger: _initialize() is the primary entry; _process() is a one-shot
##   fallback in case this Godot build never fires _initialize in script mode.

const MortarClient := preload("res://mortar_client.gd")

const HOST := "192.168.0.33"  # Lappy — Mortar serve.py lives there
const PORT := 8765

var _started := false
var _failed := false


func _initialize() -> void:
	_started = true
	# One frame first so SceneTree.root is fully wired before HTTPRequest is
	# added under it (MortarClient adds its HTTPRequest to the tree root).
	await process_frame
	await _run()


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		await _run()
	return false


func _run() -> void:
	print("=== MORTAR VERIFY start (%s:%d, godot %s) ===" % [
		HOST, PORT, Engine.get_version_info().get("string", "?")
	])

	# --- agents() ---
	var domains: PackedStringArray = await MortarClient.agents(HOST, PORT)
	var count := domains.size()
	var has_pets: bool = domains.has("pets")
	print("[AGENTS] count=%d pets_present=%s" % [count, has_pets])
	print("[AGENTS] domains: %s" % ", ".join(domains))
	if count >= 16 and has_pets:
		print("PASS agents: %d domains, 'pets' present" % count)
	else:
		_failed = true
		print("FAIL agents: count=%d pets_present=%s (expected 16+ domains incl. pets)" % [
			count, has_pets
		])

	# --- ask() ---
	var out: Dictionary = await MortarClient.ask("the dog needs a walk", false, HOST, PORT)
	var ok: bool = bool(out.get("ok", false))
	var domain := str(out.get("domain", ""))
	var reply := str(out.get("reply", ""))
	var stitched := str(out.get("stitched", ""))
	print("[ASK] ok=%s domain='%s'" % [ok, domain])
	print("[ASK] reply: %s" % reply.substr(0, 220))
	print("[ASK] stitched: '%s'" % stitched)
	if ok and domain == "pets":
		print("PASS ask: ok=true domain=pets")
	else:
		_failed = true
		print("FAIL ask: ok=%s domain='%s' reply='%s'" % [ok, domain, reply.substr(0, 220)])

	# --- ask() fail shape: unreachable host must give ok=false, error in reply ---
	var bad: Dictionary = await MortarClient.ask("ping", false, "127.0.0.1", 9)
	var bad_ok: bool = bool(bad.get("ok", true))
	print("[ASK-NEG] ok=%s reply='%s'" % [bad_ok, str(bad.get("reply", "")).substr(0, 120)])
	if not bad_ok:
		print("PASS ask-fail: unreachable host -> ok=false, error rides in reply")
	else:
		_failed = true
		print("FAIL ask-fail: unreachable host did not return ok=false")

	print("=== MORTAR VERIFY end ===")
	print("VERDICT: %s" % ("PASS" if not _failed else "FAIL"))
	quit(0 if not _failed else 1)
