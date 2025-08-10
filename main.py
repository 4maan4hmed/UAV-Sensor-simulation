import asyncio
import json
import random
import time
from dataclasses import dataclass, asdict
from enum import Enum

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

# --------------------------------------------------------------------------
# Data Structures & Configuration
# --------------------------------------------------------------------------
UPDATE_FREQUENCY_HZ = 5  # How many times per second to send data
SIMULATION_TICK_RATE = 1.0 / UPDATE_FREQUENCY_HZ

class ModelType(Enum):
    """Enumeration for the different model types."""
    MODEL_S = "Model-S (Lightweight)"
    MODEL_L = "Model-L (Robust)"

@dataclass
class SensorReading:
    """A simple data class to hold sensor values."""
    timestamp: str
    light_intensity: float
    turbidity: float
    depth: float
    temperature: float
    pressure: float

# --------------------------------------------------------------------------
# Simulation Core
# --------------------------------------------------------------------------
class UavSimulator:
    """Manages the simulation state and advanced environmental logic."""

    def __init__(self):
        # --- Environmental Parameters (controlled by user via UI) ---
        self.sunlight_intensity = 1.0  # 0.0 (night) to 1.0 (midday sun)
        self.turbidity_control = 0.1   # 0.0 (clear) to 1.0 (very murky)
        self.base_depth = 10.0         # meters
        self.flow_rate = 0.1           # 0.0 (still) to 1.0 (strong current)

        # --- Internal State ---
        self.current_model = ModelType.MODEL_S
        self.vision_score_threshold_high = 0.75
        self.vision_score_threshold_low = 0.40
        self.start_time = time.time()

    def get_sensor_reading(self) -> SensorReading:
        """
        Generates a new set of sensor readings based on a more complex
        environmental model.
        """
        # --- Calculate Noise based on Flow Rate ---
        # Higher flow adds more random fluctuation to readings.
        noise_factor = self.flow_rate * 5.0

        # --- Light Intensity Calculation ---
        # Base light is determined by sun intensity.
        # Light attenuates (fades) exponentially with depth and turbidity.
        surface_light = 1000 * self.sunlight_intensity
        light_attenuation = (self.base_depth * 0.1) + (self.turbidity_control * 2.0)
        light_intensity = surface_light * (2.718 ** -light_attenuation)
        light_intensity += random.uniform(-noise_factor * 2, noise_factor * 2)

        # --- Turbidity Calculation ---
        # Directly influenced by the control, with some noise.
        turbidity = self.turbidity_control * 50 + random.uniform(-noise_factor, noise_factor)

        # --- Depth, Pressure, and Temperature Calculation ---
        depth = self.base_depth + random.uniform(-0.1, 0.1) * (1 + noise_factor)
        # Pressure increases with depth (1 bar per 10m) + atmospheric pressure.
        pressure = 1.0 + (depth / 10.0)
        # Temperature decreases with depth from a surface temp of 25°C.
        temperature = 25.0 - (depth * 0.15) + random.uniform(-0.1, 0.1) * noise_factor

        return SensorReading(
            timestamp=time.strftime("%H:%M:%S"),
            light_intensity=max(0, round(light_intensity, 2)),
            turbidity=max(0, round(turbidity, 2)),
            depth=max(0, round(depth, 2)),
            temperature=round(temperature, 2),
            pressure=max(0, round(pressure, 2))
        )

    def calculate_vision_score(self, reading: SensorReading) -> float:
        """Calculates a score from 0 to 1 representing visual conditions."""
        light_score = min(1.0, reading.light_intensity / 800.0)
        turbidity_score = max(0, 1.0 - (reading.turbidity / 40.0))
        return round((light_score * 0.6 + turbidity_score * 0.4), 2)

    def update_model(self, vision_score: float) -> tuple[ModelType, bool]:
        """Switches the model based on the vision score."""
        switched = False
        if self.current_model == ModelType.MODEL_S and vision_score < self.vision_score_threshold_low:
            self.current_model = ModelType.MODEL_L
            switched = True
        elif self.current_model == ModelType.MODEL_L and vision_score > self.vision_score_threshold_high:
            self.current_model = ModelType.MODEL_S
            switched = True
        return self.current_model, switched

    def get_uptime(self) -> str:
        """Calculates the total running time of the simulation."""
        uptime_seconds = int(time.time() - self.start_time)
        hours, remainder = divmod(uptime_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}"

# --------------------------------------------------------------------------
# FastAPI Application
# --------------------------------------------------------------------------
app = FastAPI()
simulator = UavSimulator()
connected_clients: list[WebSocket] = []

@app.get("/")
async def get():
    """Serves the main HTML page."""
    with open("index.html", "r") as f:
        return HTMLResponse(f.read())

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Handles WebSocket connections for real-time data streaming."""
    await websocket.accept()
    connected_clients.append(websocket)
    try:
        while True:
            # Receive commands from the client to update simulation parameters
            data = await websocket.receive_text()
            update_data = json.loads(data)
            
            # Update simulator state based on received commands
            if 'sunlight_intensity' in update_data:
                simulator.sunlight_intensity = float(update_data['sunlight_intensity'])
            if 'turbidity_control' in update_data:
                simulator.turbidity_control = float(update_data['turbidity_control'])
            if 'base_depth' in update_data:
                simulator.base_depth = float(update_data['base_depth'])
            if 'flow_rate' in update_data:
                simulator.flow_rate = float(update_data['flow_rate'])
                
    except WebSocketDisconnect:
        connected_clients.remove(websocket)
    except Exception as e:
        if websocket in connected_clients:
            connected_clients.remove(websocket)

async def broadcast_data():
    """Continuously generates data and sends it to all connected clients."""
    while True:
        if connected_clients:
            # 1. Get new sensor data from the advanced model
            sensor_data = simulator.get_sensor_reading()
            
            # 2. Calculate vision score
            vision_score = simulator.calculate_vision_score(sensor_data)
            
            # 3. Determine if model should switch
            current_model, model_switched = simulator.update_model(vision_score)

            # 4. Prepare data package
            data_package = {
                "sensor_data": asdict(sensor_data),
                "vision_score": vision_score,
                "current_model": current_model.value,
                "model_switched": model_switched,
                "system_uptime": simulator.get_uptime(),
                "data_rate": f"{UPDATE_FREQUENCY_HZ} Hz"
            }
            message = json.dumps(data_package)

            # 5. Broadcast to all clients
            for client in connected_clients:
                await client.send_text(message)
        
        # Run the loop at the specified high frequency
        await asyncio.sleep(SIMULATION_TICK_RATE)

@app.on_event("startup")
async def on_startup():
    """Starts the background data broadcast task when the server starts."""
    asyncio.create_task(broadcast_data())

if __name__ == "__main__":
    print("="*50)
    print("  Advanced UAV Sensor Simulation - Mission Control Backend")
    print(f"  Data Rate: {UPDATE_FREQUENCY_HZ} Hz ({int(SIMULATION_TICK_RATE*1000)}ms interval)")
    print("="*50)
    print("Starting server... Open your browser to http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
