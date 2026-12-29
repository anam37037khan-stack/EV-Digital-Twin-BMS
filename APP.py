import streamlit as st
import numpy as np
import plotly.graph_objects as go

st.set_page_config(
    page_title="EV Digital Twin",
    page_icon="🔋",
    layout="wide"
)

st.title("⚡ Virtual EV Digital Twin")
st.caption("Interactive Electric Vehicle and Battery Management Simulation")

# ---------------- VEHICLE PARAMETERS ----------------
MASS = 1600                 # kg
WHEEL_RADIUS = 0.31         # metres
GEAR_RATIO = 9.0
MOTOR_MAX_TORQUE = 220      # Nm
MOTOR_MAX_POWER = 100000    # watts
DRIVE_EFFICIENCY = 0.92
BATTERY_CAPACITY = 60       # kWh
BATTERY_VOLTAGE = 400       # volts
MAX_BRAKE_FORCE = 8000      # newtons

# ---------------- USER CONTROLS ----------------
st.sidebar.header("Vehicle Controls")

throttle = st.sidebar.slider("Accelerator (%)", 0, 100, 50)
brake = st.sidebar.slider("Brake (%)", 0, 100, 0)

mode = st.sidebar.selectbox(
    "Driving Mode",
    ["Eco", "Normal", "Sport"]
)

duration = st.sidebar.slider(
    "Simulation Duration (seconds)", 10, 120, 60
)
road_grade = st.sidebar.slider(
    "Road Gradient (%)",
    min_value=-15,
    max_value=15,
    value=0
)

grade_angle = np.arctan(road_grade / 100)

mode_factor = {
    "Eco": 0.65,
    "Normal": 0.85,
    "Sport": 1.0
}[mode]

# ---------------- SIMULATION ----------------
dt = 0.1
time = np.arange(0, duration + dt, dt)

speed = 0.0
soc = 90.0
temperature = 25.0

speed_data = []
rpm_data = []
torque_data = []
power_data = []
soc_data = []
temperature_data = []
voltage_data = []

for t in time:

    velocity = speed / 3.6  # km/h to m/s

    motor_rpm = (
        velocity / WHEEL_RADIUS
        * GEAR_RATIO * 60 / (2 * np.pi)
    )

    requested_torque = (
        throttle / 100
        * MOTOR_MAX_TORQUE
        * mode_factor
    )

    # Motor power limit
    rpm_rad = motor_rpm * 2 * np.pi / 60

    if rpm_rad > 0:
        power_limited_torque = MOTOR_MAX_POWER / rpm_rad
        motor_torque = min(
            requested_torque,
            power_limited_torque
        )
    else:
        motor_torque = requested_torque

    motor_torque = max(0, motor_torque)

    # Tractive force and road resistance
    tractive_force = (
        motor_torque * GEAR_RATIO
        * DRIVE_EFFICIENCY / WHEEL_RADIUS
    )

    rolling_resistance = (
    0.012 * MASS * 9.81 * np.cos(grade_angle)
)

air_resistance = (
    0.5 * 1.225 * 0.65 * velocity**2
)

grade_resistance = (
    MASS * 9.81 * np.sin(grade_angle)
)
    

    brake_force = brake / 100 * MAX_BRAKE_FORCE

    net_force = (
    tractive_force
    - rolling_resistance
    - air_resistance
    - grade_resistance
    - brake_force
) 

    acceleration = net_force / MASS

    # Update vehicle speed
    velocity = max(0, velocity + acceleration * dt)
    velocity = min(velocity, 160 / 3.6)
    speed = velocity * 3.6

    # Motor power
    mechanical_power = motor_torque * rpm_rad

    # Simplified regenerative braking model
    regen_power = (
        min(brake_force, 2500) * velocity * 0.65
    )

    battery_power = (
        mechanical_power / DRIVE_EFFICIENCY
        - regen_power
    )

    # Update battery charge
    energy_change = battery_power * dt / 3600
    soc -= energy_change / (BATTERY_CAPACITY * 1000) * 100
    soc = np.clip(soc, 0, 100)

    # Simplified battery temperature model
    temperature += (
        (abs(battery_power) / 100000) * 0.015
        - (temperature - 25) * 0.0005
    ) * dt

    # Simplified pack voltage estimate
    voltage = BATTERY_VOLTAGE * (0.90 + 0.10 * soc / 100)

    # Store results
    speed_data.append(speed)
    rpm_data.append(motor_rpm)
    torque_data.append(motor_torque)
    power_data.append(battery_power / 1000)
    soc_data.append(soc)
    temperature_data.append(temperature)
    voltage_data.append(voltage)

# ---------------- DASHBOARD ----------------
st.subheader("Live Simulation Results")

c1, c2, c3 = st.columns(3)

c1.metric("Vehicle Speed", f"{speed_data[-1]:.1f} km/h")
c2.metric("Motor RPM", f"{rpm_data[-1]:.0f} RPM")
c3.metric("Battery SOC", f"{soc_data[-1]:.2f}%")

c4, c5, c6 = st.columns(3)

c4.metric("Motor Torque", f"{torque_data[-1]:.1f} Nm")
c5.metric("Battery Power", f"{power_data[-1]:.2f} kW")
c6.metric("Battery Temperature", f"{temperature_data[-1]:.1f} °C")

st.divider()

# ---------------- GRAPHS ----------------
def make_chart(title, y_label, values):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=time,
        y=values,
        mode="lines",
        name=y_label
    ))
    fig.update_layout(
        title=title,
        xaxis_title="Time (seconds)",
        yaxis_title=y_label,
        height=350
    )
    st.plotly_chart(fig, use_container_width=True)

left, right = st.columns(2)

with left:
    make_chart("Vehicle Speed", "Speed (km/h)", speed_data)
    make_chart("Battery State of Charge", "SOC (%)", soc_data)
    make_chart("Motor RPM", "RPM", rpm_data)

with right:
    make_chart("Battery Power", "Power (kW)", power_data)
    make_chart("Battery Temperature", "Temperature (°C)", temperature_data)
    make_chart("Motor Torque", "Torque (Nm)", torque_data)

st.divider()

st.subheader("Battery Status")

st.progress(int(soc_data[-1]))
st.write(f"Estimated battery voltage: **{voltage_data[-1]:.1f} V**")

if temperature_data[-1] > 45:
    st.warning("High battery temperature: thermal protection should be investigated.")
else:
    st.success("Battery temperature is within the model's normal operating range.")

st.caption(
    "Educational simulation using simplified mathematical models. "
    "It is not a validated vehicle or battery safety controller."
)
