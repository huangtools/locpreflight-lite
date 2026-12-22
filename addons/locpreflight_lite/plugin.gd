@tool
extends EditorPlugin
## LocPreflight Lite dock: runs the bundled Python CSV checker on a
## translation CSV and shows the report in the editor.
## Requires Python 3 available as python3 / python / py on PATH.
## Developed with AI assistance (see README.md in this folder).

var _dock: VBoxContainer
var _path_edit: LineEdit
var _output: RichTextLabel


func _enter_tree() -> void:
	_dock = VBoxContainer.new()
	_dock.name = "LocPreflight"

	var title := Label.new()
	title.text = "LocPreflight Lite — CSV localization check"
	_dock.add_child(title)

	_path_edit = LineEdit.new()
	_path_edit.text = "res://translations.csv"
	_path_edit.placeholder_text = "Path to translation CSV (res://...)"
	_dock.add_child(_path_edit)

	var run_button := Button.new()
	run_button.text = "Check CSV"
	run_button.pressed.connect(_on_run_pressed)
	_dock.add_child(run_button)

	_output = RichTextLabel.new()
	_output.bbcode_enabled = false
	_output.selection_enabled = true
	_output.custom_minimum_size = Vector2(0, 240)
	_output.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_output.text = "Point this at your translation CSV and press Check CSV."
	_dock.add_child(_output)

	add_control_to_dock(DOCK_SLOT_LEFT_BR, _dock)


func _exit_tree() -> void:
	if _dock:
		remove_control_from_docks(_dock)
		_dock.queue_free()
		_dock = null


func _on_run_pressed() -> void:
	var csv_path := ProjectSettings.globalize_path(_path_edit.text.strip_edges())
	var script_path := ProjectSettings.globalize_path(
		"res://addons/locpreflight_lite/locpreflight_lite.py")
	var candidates: Array[String] = ["python3", "python"]
	if OS.get_name() == "Windows":
		candidates = ["py", "python", "python3"]

	for python_cmd in candidates:
		# Probe first: a missing executable does not reliably return -1
		# (on Linux it returns the shell's 127 "not found"), which would
		# otherwise be mistaken for checker output and stop the fallback.
		var probe_output: Array = []
		if OS.execute(python_cmd, ["--version"], probe_output, true) != 0:
			continue
		var output: Array = []
		var exit_code := OS.execute(
			python_cmd, [script_path, csv_path], output, true)
		if exit_code == -1:
			continue
		_output.text = "\n".join(PackedStringArray(output))
		return

	_output.text = ("Could not run Python 3. Install Python 3 and make sure "
		+ "python3 (or py on Windows) is on your PATH, then try again. "
		+ "You can also run locpreflight_lite.py from a terminal.")
