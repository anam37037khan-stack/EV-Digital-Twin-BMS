
import streamlit as st
import numpy as np
import plotly.graph_objects as go

# ---------------- PAGE CONFIGURATION ----------------

st.set_page_config(
    page_title="EV Digital Twin",
    page_icon="🔋",
    layout="wide"
)

st.title("⚡ Virtual EV Digital Twin")
st.caption(
    "Electric Vehicle Simulation and Battery Management System"
)

# ---------------- VEHICLE PARAMETERS ----------------

MASS = 1600
WHEEL_RADIUS = 0.31
GEAR_RATIO = 9.0
MOTOR_MAX_TORQUE = 220
MOTOR_MAX_POWER = 100000

DRIVE_EFFICIENCY = 0.92
BATTERY_CAPACITY = 60
BATTERY_VOLTAGE = 400

MAX_BRAKE_FORCE = 8000

ROLLING_RESISTANCE_COEFF = 0.012
AIR_DENSITY = 1.225
DRAG_COEFF = 0.65
FRONTAL_AREA = 2.2
GRAVITY = 9.81

# ---------------- USER CONTROLS ----------------

st.sidebar.header("Vehicle Controls")

throttle = st.sidebar.slider(
    "Accelerator (%)", 0, 100, 50
)

brake = st.sidebar.slider(
    "Brake (%)", 0, 100, 0
)

mode = st.sidebar.selectbox(
    "Driving Mode",
    ["Eco", "Normal", "Sport"]
)

duration = st.sidebar.slider(
    "Simulation Duration (seconds)",
    10, 120, 60
)

road_grade = st.sidebar.slider(
    "Road Gradient (%)",
    min_value=-15,
    max_value=15,
    value=0
)

mode_factor = {
    "Eco": 0.65,
    "Normal": 0.85,
    "Sport": 1.0
}[mode]

grade_angle = np.arctan(road_grade / 100)

# ---------------- SIMULATION INITIAL CONDITIONS ----------------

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
acceleration_data = []

# ---------------- VEHICLE SIMULATION LOOP ----------------

for t in time:

    # Convert speed from km/h to m/s
    velocity = speed / 3.6

    # Calculate motor RPM
    motor_rpm = (
        velocity / WHEEL_RADIUS
        * GEAR_RATIO * 60 / (2 * np.pi)
    )

    # Calculate requested motor torque
    requested_torque = (
        throttle / 100
        * MOTOR_MAX_TORQUE
        * mode_factor
    )

    # Motor power limitation
    angular_velocity = motor_rpm * 2 * np.pi / 60

    if angular_velocity > 0:
        power_limited_torque = (
            MOTOR_MAX_POWER / angular_velocity
        )

        motor_torque = min(
            requested_torque,
            power_limited_torque
        )
    else:
        motor_torque = requested_torque

    motor_torque = max(0, motor_torque)

    # Calculate traction force
    traction_force = (
        motor_torque
        * GEAR_RATIO
        * DRIVE_EFFICIENCY
        / WHEEL_RADIUS
    )

    # Calculate resistance forces
    rolling_resistance = (
        ROLLING_RESISTANCE_COEFF
        * MASS
        * GRAVITY
        * np.cos(grade_angle)
    )

    air_resistance = (
        0.5
        * AIR_DENSITY
        * DRAG_COEFF
        * FRONTAL_AREA
        * velocity**2
    )

    grade_resistance = (
        MASS
        * GRAVITY
        * np.sin(grade_angle)
    )

    # Mechanical braking force
    brake_force = (
        brake / 100 * MAX_BRAKE_FORCE
    )

    # Calculate net force
    net_force = (
        traction_force
        - rolling_resistance
        - air_resistance
        - grade_resistance
        - brake_force
    )

    # Calculate acceleration
    acceleration = net_force / MASS

    # Update vehicle speed
    new_velocity = velocity + acceleration * dt

    # Vehicle cannot move backwards in this model
    new_velocity = max(0, new_velocity)

    # Maximum speed limit
    new_velocity = min(
        new_velocity,
        160 / 3.6
    )

    speed = new_velocity * 3.6

    # ---------------- POWER CALCULATION ----------------

    mechanical_power = (
        motor_torque * angular_velocity
    )

    # Simplified regenerative braking
    regen_power = (
        min(brake_force, 2500)
        * velocity
        * 0.65
    )

    battery_power = (
        mechanical_power / DRIVE_EFFICIENCY
        - regen_power
    )

    # ---------------- BATTERY SOC ----------------

    energy_change = (
        battery_power * dt / 3600
    )

    soc -= (
        energy_change
        / (BATTERY_CAPACITY * 1000)
        * 100
    )

    soc = np.clip(soc, 0, 100)

    # ---------------- BATTERY TEMPERATURE ----------------

    temperature += (
        (abs(battery_power) / 100000) * 0.015
        - (temperature - 25) * 0.0005
    ) * dt

    # ---------------- BATTERY VOLTAGE ----------------

    voltage = (
        BATTERY_VOLTAGE
        * (0.90 + 0.10 * soc / 100)
    )

    # ---------------- STORE RESULTS ----------------

    speed_data.append(speed)
    rpm_data.append(motor_rpm)
    torque_data.append(motor_torque)
    power_data.append(battery_power / 1000)
    soc_data.append(soc)
    temperature_data.append(temperature)
    voltage_data.append(voltage)
    acceleration_data.append(acceleration)

# ---------------- DASHBOARD ----------------

st.subheader("Vehicle Performance")

c1, c2, c3 = st.columns(3)

c1.metric(
    "Vehicle Speed",
    f"{speed_data[-1]:.1f} km/h"
)

c2.metric(
    "Motor RPM",
    f"{rpm_data[-1]:.0f} RPM"
)

c3.metric(
    "Battery SOC",
    f"{soc_data[-1]:.2f}%"
)

c4, c5, c6 = st.columns(3)

c4.metric(
    "Motor Torque",
    f"{torque_data[-1]:.1f} Nm"
)

c5.metric(
    "Battery Power",
    f"{power_data[-1]:.2f} kW"
)

c6.metric(
    "Battery Temperature",
    f"{temperature_data[-1]:.1f} °C"
)

st.divider()

# ---------------- GRAPH FUNCTION ----------------

def make_chart(title, y_label, values):

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=time,
            y=values,
            mode="lines",
            name=y_label
        )
    )

    fig.update_layout(
        title=title,
        xaxis_title="Time (seconds)",
        yaxis_title=y_label,
        height=350
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

# ---------------- DISPLAY GRAPHS ----------------

left, right = st.columns(2)

with left:

    make_chart(
        "Vehicle Speed",
        "Speed (km/h)",
        speed_data
    )

    make_chart(
        "Battery State of Charge",
        "SOC (%)",
        soc_data
    )

    make_chart(
        "Motor RPM",
        "RPM",
        rpm_data
    )

    make_chart(
        "Vehicle Acceleration",
        "Acceleration (m/s²)",
        acceleration_data
    )

with right:

    make_chart(
        "Battery Power",
        "Power (kW)",
        power_data
    )

    make_chart(
        "Battery Temperature",
        "Temperature (°C)",
        temperature_data
    )

    make_chart(
        "Motor Torque",
        "Torque (Nm)",
        torque_data
    )

# ---------------- BATTERY STATUS ----------------

st.divider()

st.subheader("Battery Status")

st.progress(int(soc_data[-1]))

st.write(
    f"Estimated battery voltage: "
    f"**{voltage_data[-1]:.1f} V**"
)

if temperature_data[-1] > 45:

    st.warning(
        "High battery temperature: "
        "thermal protection should be investigated."
    )

else:

    st.success(
        "Battery temperature is within "
        "the model's normal operating range."
    )

# ---------------- ROAD CONDITIONS ----------------

st.divider()

st.subheader("Road Conditions")

st.write(
    f"Selected road gradient: **{road_grade}%**"
)

if road_grade > 0:

    st.info("Vehicle is travelling uphill.")

elif road_grade < 0:

    st.info("Vehicle is travelling downhill.")

else:

    st.info("Vehicle is travelling on a flat road.")

# ---------------- PROJECT INFORMATION ----------------

st.divider()

st.caption(
    "Educational EV simulation using simplified "
    "mathematical models. Not a validated vehicle "
    "or battery safety controller."
)
