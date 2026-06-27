"""
PatientSimulation.gd - Main controller for chest pain patient simulator
Handles: patient state, vital signs, breathing animation, interaction
"""
extends Node3D

# Patient states
enum PatientState {
	STABLE,
	MILD_DISTRESS,
	MODERATE_DISTRESS,
	SEVERE_DISTRESS,
	CARDIAC_ARREST
}

# Vital signs data structure
var vitals = {
	"heart_rate": 72,
	"blood_pressure_systolic": 120,
	"blood_pressure_diastolic": 80,
	"spo2": 98,
	"respiratory_rate": 16,
	"temperature": 37.0,
	"pain_score": 0
}

# Target vitals (for animation transitions)
var target_vitals = {
	"heart_rate": 72,
	"blood_pressure_systolic": 120,
	"blood_pressure_diastolic": 80,
	"spo2": 98,
	"respiratory_rate": 16,
	"temperature": 37.0,
	"pain_score": 0
}

var current_state: PatientState = PatientState.STABLE
var elapsed_time: float = 0.0
var breathing_phase: float = 0.0

# Scene references
@onready var patient_model = $PatientModel
@onready var camera = $Camera3D
@onready var vitals_hud = $VitalsHUD
@onready var state_label = $VitalsHUD/StateLabel
@onready var vitals_container = $VitalsHUD/VitalsContainer

# Animation
var breathing_speed: float = 0.8  # breaths per second (will be scaled)
var breathing_depth: float = 0.02

func _ready():
	print("Chest Pain Simulator initialized")
	update_vitals_display()

func _process(delta):
	elapsed_time += delta
	
	# Animate vitals toward target
	_animate_vitals(delta)
	
	# Breathing animation
	_animate_breathing(delta)
	
	# Update HUD
	if int(elapsed_time * 2) != int((elapsed_time - delta) * 2):
		update_vitals_display()

func _animate_vitals(delta):
	var lerp_speed = 0.5 * delta
	for key in vitals:
		vitals[key] = lerp(float(vitals[key]), float(target_vitals[key]), lerp_speed)

func _animate_breathing(delta):
	breathing_phase += delta * breathing_speed
	var breath = sin(breathing_phase * PI) * breathing_depth
	
	if patient_model:
		# Subtle chest rise/fall
		var chest_bone = patient_model.find_child("spine01", true)
		if chest_bone:
			chest_bone.position.z = breath

func set_patient_state(state: PatientState):
	current_state = state
	match state:
		PatientState.STABLE:
			target_vitals.heart_rate = 72
			target_vitals.blood_pressure_systolic = 120
			target_vitals.blood_pressure_diastolic = 80
			target_vitals.spo2 = 98
			target_vitals.respiratory_rate = 16
			target_vitals.pain_score = 0
			breathing_speed = 0.8
			breathing_depth = 0.02
		PatientState.MILD_DISTRESS:
			target_vitals.heart_rate = 88
			target_vitals.blood_pressure_systolic = 130
			target_vitals.blood_pressure_diastolic = 85
			target_vitals.spo2 = 96
			target_vitals.respiratory_rate = 20
			target_vitals.pain_score = 3
			breathing_speed = 1.2
			breathing_depth = 0.03
		PatientState.MODERATE_DISTRESS:
			target_vitals.heart_rate = 102
			target_vitals.blood_pressure_systolic = 140
			target_vitals.blood_pressure_diastolic = 90
			target_vitals.spo2 = 93
			target_vitals.respiratory_rate = 24
			target_vitals.pain_score = 6
			breathing_speed = 1.6
			breathing_depth = 0.04
		PatientState.SEVERE_DISTRESS:
			target_vitals.heart_rate = 118
			target_vitals.blood_pressure_systolic = 95
			target_vitals.blood_pressure_diastolic = 60
			target_vitals.spo2 = 88
			target_vitals.respiratory_rate = 28
			target_vitals.pain_score = 9
			breathing_speed = 2.2
			breathing_depth = 0.05
		PatientState.CARDIAC_ARREST:
			target_vitals.heart_rate = 0
			target_vitals.blood_pressure_systolic = 0
			target_vitals.blood_pressure_diastolic = 0
			target_vitals.spo2 = 70
			target_vitals.respiratory_rate = 0
			target_vitals.pain_score = 10
			breathing_speed = 0.0
			breathing_depth = 0.0

func update_vitals_display():
	if not vitals_container:
		return
	
	# Update state label
	var state_text = ""
	match current_state:
		PatientState.STABLE: state_text = "STABLE"
		PatientState.MILD_DISTRESS: state_text = "MILD DISTRESS"
		PatientState.MODERATE_DISTRESS: state_text = "MODERATE DISTRESS"
		PatientState.SEVERE_DISTRESS: state_text = "SEVERE DISTRESS"
		PatientState.CARDIAC_ARREST: state_text = "CARDIAC ARREST"
	
	if state_label:
		state_label.text = state_text
	
	# Update vital signs (plain text - colors set via theme_override)
	var hr_label = vitals_container.get_node_or_null("HRLabel")
	if hr_label:
		var hr = int(vitals.heart_rate)
		hr_label.text = "HR: %d bpm" % hr
		hr_label.theme_override_colors/font_color = Color.from_string(_get_vital_color_hex(hr, 60, 100, 150), Color.WHITE)
	
	var bp_label = vitals_container.get_node_or_null("BPLabel")
	if bp_label:
		bp_label.text = "BP: %d/%d mmHg" % [int(vitals.blood_pressure_systolic), int(vitals.blood_pressure_diastolic)]
	
	var spo2_label = vitals_container.get_node_or_null("SpO2Label")
	if spo2_label:
		var spo2 = int(vitals.spo2)
		spo2_label.text = "SpO2: %d%%" % spo2
		if spo2 < 90:
			spo2_label.theme_override_colors/font_color = Color(0.9, 0.3, 0.2)
		elif spo2 < 95:
			spo2_label.theme_override_colors/font_color = Color(0.95, 0.6, 0.1)
		else:
			spo2_label.theme_override_colors/font_color = Color(0.18, 0.8, 0.44)
	
	var rr_label = vitals_container.get_node_or_null("RRLabel")
	if rr_label:
		rr_label.text = "RR: %d/min" % int(vitals.respiratory_rate)
	
	var pain_label = vitals_container.get_node_or_null("PainLabel")
	if pain_label:
		var pain = int(vitals.pain_score)
		pain_label.text = "Pain: %d/10" % pain
		if pain >= 7:
			pain_label.theme_override_colors/font_color = Color(0.9, 0.3, 0.2)
		elif pain >= 4:
			pain_label.theme_override_colors/font_color = Color(0.95, 0.6, 0.1)
		else:
			pain_label.theme_override_colors/font_color = Color(0.18, 0.8, 0.44)

func _get_vital_color_hex(value, low, normal, high) -> String:
	if value < low or value > high:
		return "#e74c3c"
	elif value < low + 10 or value > normal + 10:
		return "#f39c12"
	return "#2ecc71"

# Input handling
func _input(event):
	if event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_1: set_patient_state(PatientState.STABLE)
			KEY_2: set_patient_state(PatientState.MILD_DISTRESS)
			KEY_3: set_patient_state(PatientState.MODERATE_DISTRESS)
			KEY_4: set_patient_state(PatientState.SEVERE_DISTRESS)
			KEY_5: set_patient_state(PatientState.CARDIAC_ARREST)
			KEY_R:
				# Reset camera
				if camera:
					camera.position = Vector3(2.0, 0.8, -2.5)
					camera.rotation_degrees = Vector3(-82, 0, -40)