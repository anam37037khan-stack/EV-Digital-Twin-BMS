
import streamlit as st
import numpy as np
import plotly.graph_objects as go

st.set_page_config(
    page_title="EV Digital Twin",
    page_icon="🔋",
    layout="wide"
)

st.title("⚡ EV Digital Twin & Battery Management System")
st.caption("Vehicle Dynamics | Multi-Cell Battery Simulation")

# ---------------- VEHICLE PARAMETERS ----------------

MASS = 1600
WHEEL_RADIUS = 0.31
GEAR_RATIO = 9.0
MOTOR_MAX_TORQUE = 220
MOTOR_MAX_POWER = 100000
DRIVE_EFFICIENCY = 0.92
MAX_BRAKE_FORCE = 8000

ROLLING_COEFFICIENT = 0.012
AIR_DENSITY = 1.225
DRAG_COEFFICIENT = 0.65
FRONTAL_AREA = 2.2
GRAVITY = 9.81

# ---------------- BATTERY PARAMETERS ----------------

SERIES_GROUPS = 108
GROUP_CAPACITY_AH = 150
GROUP_RESISTANCE = 0.0009

NOMINAL_CELL_VOLTAGE = 3.7
BATTERY_CAPACITY_KWH = 59.94

# ---------------- BATTERY OCV MODEL ----------------

SOC_POINTS = np.array([0, 10, 50, 90, 100])
OCV_POINTS = np.array([3.0, 3.3, 3.7, 4.05, 4.2])


def calculate_ocv(soc_values):
    return np.interp(
        soc_values,
        SOC_POINTS,
        OCV_POINTS
    )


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
    -15, 15, 0
)

mode_factor = {
    "Eco": 0.65,
    "Normal": 0.85,
    "Sport": 1.0
}[mode]

grade_angle = np.arctan(road_grade / 100)

# ---------------- INITIAL CONDITIONS ----------------

dt = 0.1
time = np.arange(0, duration + dt, dt)

speed = 0.0
temperature = 25.0

# Small initial SOC variation between groups
cell_soc = np.linspace(
    89.5, 90.5, SERIES_GROUPS
)

# ---------------- DATA STORAGE ----------------

speed_data = []
rpm_data = []
torque_data = []
power_data = []
soc_data = []
temperature_data = []
voltage_data = []
current_data = []
acceleration_data = []
minimum_cell_voltage_data = []
maximum_cell_voltage_data = []

# ---------------- SIMULATION ----------------

for t in time:

    velocity = speed / 3.6

    # Motor RPM
    motor_rpm = (
        velocity / WHEEL_RADIUS
        * GEAR_RATIO * 60 / (2 * np.pi)
    )

    angular_velocity = motor_rpm * 2 * np.pi / 60

    # Motor torque
    requested_torque = (
        throttle / 100
        * MOTOR_MAX_TORQUE
        * mode_factor
    )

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

    # Traction force
    traction_force = (
        motor_torque * GEAR_RATIO
        * DRIVE_EFFICIENCY / WHEEL_RADIUS
    )

    # Road resistance
    rolling_resistance = (
        0.012 * MASS * GRAVITY
        * np.cos(grade_angle)
    )

    air_resistance = (
        0.5 * AIR_DENSITY
        * DRAG_COEFFICIENT
        * FRONTAL_AREA * velocity**2
    )

    grade_resistance = (
        MASS * GRAVITY * np.sin(grade_angle)
    )

    brake_force = (
        brake / 100 * MAX_BRAKE_FORCE
    )

    net_force = (
        traction_force
        - rolling_resistance
        - air_resistance
        - grade_resistance
        - brake_force
    )

    acceleration = net_force / MASS

    # Update vehicle speed
    new_velocity = max(
        0, velocity + acceleration * dt
    )

    new_velocity = min(
        new_velocity, 160 / 3.6
    )

    speed = new_velocity * 3.6

    # ---------------- BATTERY POWER ----------------

    mechanical_power = (
        motor_torque * angular_velocity
    )

    regen_power = (
        min(brake_force, 2500)
        * velocity * 0.65
    )

    battery_power = (
        mechanical_power / DRIVE_EFFICIENCY
        - regen_power
    )

    # ---------------- MULTI-CELL MODEL ----------------

    # Estimate open-circuit voltage of each group
    cell_ocv = calculate_ocv(cell_soc)

    # Total pack open-circuit voltage
    pack_ocv = np.sum(cell_ocv)

    # Total pack internal resistance
    pack_resistance = (
        SERIES_GROUPS * GROUP_RESISTANCE
    )

    # Estimate battery current
    pack_voltage_estimate = max(
        1.0, pack_ocv
    )

    battery_current = (
        battery_power / pack_voltage_estimate
    )

    # Update SOC of each group
    cell_soc -= (
        battery_current * dt
        / (GROUP_CAPACITY_AH * 3600)
        * 100
    )

    cell_soc = np.clip(
        cell_soc, 0, 100
    )

    # Recalculate group voltages
    cell_ocv = calculate_ocv(cell_soc)

    cell_voltages = (
        cell_ocv
        - battery_current * GROUP_RESISTANCE
    )

    pack_voltage = np.sum(cell_voltages)

    # Overall battery SOC
    pack_soc = np.mean(cell_soc)

    # ---------------- TEMPERATURE MODEL ----------------

    temperature += (
        (abs(battery_power) / 100000) * 0.015
        - (temperature - 25) * 0.0005
    ) * dt

    # ---------------- STORE RESULTS ----------------

    speed_data.append(speed)
    rpm_data.append(motor_rpm)
    torque_data.append(motor_torque)
    power_data.append(battery_power / 1000)

    soc_data.append(pack_soc)
    temperature_data.append(temperature)
    voltage_data.append(pack_voltage)
    current_data.append(battery_current)
    acceleration_data.append(acceleration)

    minimum_cell_voltage_data.append(
        np.min(cell_voltages)
    )

    maximum_cell_voltage_data.append(
        np.max(cell_voltages)
    )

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
    "Battery Current",
    f"{current_data[-1]:.2f} A"
)

st.divider()

# ---------------- BATTERY CELL MONITORING ----------------

st.subheader("🔋 Multi-Cell Battery Monitoring")

b1, b2, b3 = st.columns(3)

b1.metric(
    "Battery Pack Voltage",
    f"{voltage_data[-1]:.2f} V"
)

b2.metric(
    "Minimum Group Voltage",
    f"{minimum_cell_voltage_data[-1]:.3f} V"
)

b3.metric(
    "Maximum Group Voltage",
    f"{maximum_cell_voltage_data[-1]:.3f} V"
)

# Final voltage of all 108 equivalent groups
cell_fig = go.Figure()

cell_fig.add_trace(
    go.Scatter(
        x=np.arange(1, SERIES_GROUPS + 1),
        y=cell_voltages,
        mode="lines+markers",
        name="Group voltage"
    )
)

cell_fig.update_layout(
    title="Voltage Distribution Across 108 Series Groups",
    xaxis_title="Battery Group Number",
    yaxis_title="Voltage (V)",
    height=400
)

st.plotly_chart(
    cell_fig,
    use_container_width=True
)

# ---------------- PERFORMANCE GRAPHS ----------------

st.subheader("Simulation Performance")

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
        height=330
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


left, right = st.columns(2)

with left:

    make_chart(
        "Vehicle Speed",
        "Speed (km/h)",
        speed_data
    )

    make_chart(
        "Battery SOC",
        "SOC (%)",
        soc_data
    )

    make_chart(
        "Battery Current",
        "Current (A)",
        current_data
    )

with right:

    make_chart(
        "Battery Power",
        "Power (kW)",
        power_data
    )

    make_chart(
        "Battery Voltage",
        "Voltage (V)",
        voltage_data
    )

    make_chart(
        "Battery Temperature",
        "Temperature (°C)",
        temperature_data
    )

# ---------------- BATTERY STATUS ----------------

st.divider()

st.subheader("Battery Status")

st.progress(
    int(np.clip(soc_data[-1], 0, 100))
)

st.write(
    f"Estimated battery charge: "
    f"**{soc_data[-1]:.2f}%**"
)

if minimum_cell_voltage_data[-1] < 3.0:
    st.warning("Low cell-group voltage detected.")

elif maximum_cell_voltage_data[-1] > 4.2:
    st.warning("High cell-group voltage detected.")

else:
    st.success(
        "All simulated cell-group voltages "
        "are within the model's voltage limits."
    )

st.caption(
    "Educational equivalent battery model. "
    "The simulated groups represent parallel cell groups. "
    "This is not a validated BMS or real battery controller."
)
