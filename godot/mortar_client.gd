class_name MortarClient
## Godot 4 bridge for MORTAR — ask the phrase-wall fleet over LAN HTTP
## without ever blocking the main thread.
##
## HTTP IDIOM: an HTTPRequest node created in code (not the bare HTTPClient
## class). HTTPRequest runs the transfer on its own thread and finishes by
## emitting `request_completed`, so the whole ask is one `await` on that
## signal — the main thread never spins a poll loop, which is what driving
## HTTPClient.poll() by hand would require. HTTPRequest also gives a
## per-request `timeout` property for free, and its result enum tells us
## connect-fail vs timeout cleanly.
##
## Because this is a static helper, the HTTPRequest node is attached to the
## scene tree root via Engine.get_main_loop() (HTTPRequest refuses to run
## while outside the tree) and freed as soon as the reply lands.
##
## USAGE — call with `await` from inside any func that itself can suspend
## (a func containing await is a coroutine in GDScript 4):
##     var out: Dictionary = await MortarClient.ask("encode bytes to base64")
##     var domains: PackedStringArray = await MortarClient.agents()
##
## NORMALIZED REPLY: {ok: bool, domain: String, reply: String, stitched: String}
##   ok == true  -> domain/reply/stitched are the fleet's answer.
##                  domain == "" is HONEST SILENCE (reply starts "[no wall"):
##                  the lane answered "I don't know" — valid, not an error.
##   ok == false -> reply holds the error message; the lane is down/broken.
##
## No lambdas anywhere: the completion path is a plain signal await, and
## every value that crosses it is a local captured by value.

## Server replies that start with this prefix mean no wall answered.
const NO_WALL_PREFIX := "[no wall"


static func ask(text: String, stitch: bool = false, host: String = "192.168.0.52", port: int = 8765, timeout_sec: float = 10.0) -> Dictionary:
	if text.strip_edges().is_empty():
		return _fail("text must be a non-empty string")

	var http := HTTPRequest.new()
	http.timeout = timeout_sec
	var main_loop := Engine.get_main_loop()
	if main_loop == null or not (main_loop is SceneTree):
		http.free()
		return _fail("no SceneTree available — MortarClient must run inside a Godot app")
	(main_loop as SceneTree).root.add_child(http)

	var url := "http://%s:%d/ask" % [host, port]
	var body := JSON.stringify({"text": text, "stitch": stitch})
	var err := http.request(
		url,
		PackedStringArray(["Content-Type: application/json"]),
		HTTPClient.METHOD_POST,
		body,
	)
	if err != OK:
		http.queue_free()
		return _fail("request refused by Godot (%s): %s" % [error_string(err), url])

	# Await the completion signal: [result, response_code, headers, body].
	var outcome: Array = await http.request_completed
	http.queue_free()
	if outcome.size() < 4:
		return _fail("Mortar request at %s ended without a completion payload" % url)
	var result: int = outcome[0]
	var response_code: int = outcome[1]
	var payload: PackedByteArray = outcome[3]

	if result != HTTPRequest.RESULT_SUCCESS:
		return _fail(
			"cannot reach Mortar at %s:%d (HTTPRequest result %d) — start it on that host with `python serve.py`"
			% [host, port, result]
		)

	var raw := payload.get_string_from_utf8()
	var parsed: Variant = JSON.parse_string(raw)
	if parsed == null or not (parsed is Dictionary):
		return _fail(
			"Mortar answered HTTP %d with non-JSON: %s" % [response_code, raw.substr(0, 200)]
		)

	if response_code != 200:
		var detail := _s(parsed.get("error"))
		if detail.is_empty():
			detail = "no detail"
		return _fail("Mortar error (HTTP %d): %s" % [response_code, detail])

	var reply := _s(parsed.get("reply"))
	var domain := _s(parsed.get("domain"))
	if reply.begins_with(NO_WALL_PREFIX):
		domain = ""  # honest silence: unanswered, never an error
	var stitched := _s(parsed.get("stitched"))  # null (off / stitcher down) -> ""
	return {"ok": true, "domain": domain, "reply": reply, "stitched": stitched}


static func agents(host: String = "192.168.0.52", port: int = 8765) -> PackedStringArray:
	var http := HTTPRequest.new()
	http.timeout = 10.0
	var main_loop := Engine.get_main_loop()
	if main_loop == null or not (main_loop is SceneTree):
		http.free()
		push_warning("MortarClient.agents: no SceneTree — must run inside a Godot app")
		return PackedStringArray()
	(main_loop as SceneTree).root.add_child(http)

	var err := http.request("http://%s:%d/agents" % [host, port])
	if err != OK:
		http.queue_free()
		push_warning("MortarClient.agents: request refused (%s)" % error_string(err))
		return PackedStringArray()

	var outcome: Array = await http.request_completed
	http.queue_free()
	if outcome.size() < 4:
		push_warning("MortarClient.agents: no completion payload")
		return PackedStringArray()
	var result: int = outcome[0]
	var payload: PackedByteArray = outcome[3]
	if result != HTTPRequest.RESULT_SUCCESS:
		push_warning(
			"MortarClient.agents: cannot reach %s:%d (HTTPRequest result %d)" % [host, port, result]
		)
		return PackedStringArray()

	var parsed: Variant = JSON.parse_string(payload.get_string_from_utf8())
	if parsed == null or not (parsed is Array):
		push_warning("MortarClient.agents: non-JSON or unexpected shape from /agents")
		return PackedStringArray()

	# /agents shape: [{"domain": str, "patches": int}, ...] -> domain names.
	var out := PackedStringArray()
	for item in parsed:
		if item is Dictionary:
			var domain := _s(item.get("domain"))
			if not domain.is_empty():
				out.append(domain)
	return out


## Coerce a JSON value to String; JSON null / non-string becomes "".
static func _s(v: Variant) -> String:
	if v is String:
		return v
	return ""


## Normalized failure shape: ok=false, the error message rides in `reply`.
static func _fail(message: String) -> Dictionary:
	return {"ok": false, "domain": "", "reply": message, "stitched": ""}
