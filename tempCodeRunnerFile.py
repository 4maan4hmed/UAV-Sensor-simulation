import asyncio
import json
import random
import time
import os
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
import uvicorn

# Simple data classes
@dataclass
class SensorReading:
    timestamp: float
    light_intensity: float
    turbidity: float
    depth: float
    dom_concentration: float
    temperature: float

class ModelType(Enum):
    YOLOV8N = "YOLOv8n"
    YOLOV8L = "YOLOv8l"

class SimpleEnvironmentSimulator:
    def __init__(self):
        self.depth = 20.0
        self.time_factor = 1.0
        
    def get_sensor_reading(self):
        # Simple random sensor data for testing
        return SensorReading(
            timestamp=time.time(),
            light_intensity=random.uniform(100, 800),
            turbidity=random.uniform(2, 25),
            depth=self.depth + random.uniform(-2, 2),
            dom_concentration=random.uniform(3, 15),
            temperature=random.uniform(15, 25)
        )

class SimpleModelSwitcher:
    def __init__(self):
        self.current_model = ModelType.YOLOV8N
        
    def calculate_vision_score(self, reading):
        # Simple vision score calculation
        light_score = min(1.0, reading.light_intensity / 500.0)
        turbidity_score = max(0, 1.0 - (reading.turbidity / 30.0))
        return (light_score + turbidity_score) / 2
    
    def should_switch_model(self, reading):
        vision_score = self.calculate_vision_score(reading)
        
        if self.current_model == ModelType.YOLOV8N and vision_score < 0.3:
            self.current_model = ModelType.YOLOV8L
            return True, ModelType.YOLOV8L, vision_score
        elif self.current_model == ModelType.YOLOV8L and vision_score > 0.6:
            self.current_model = ModelType.YOLOV8N
            return True, ModelType.YOLOV8N, vision_score
            
        return False, self.current_model, vision_score

class SimpleDetectionSystem:
    def __init__(self):
        self.environment = SimpleEnvironmentSimulator()
        self.model_switcher = SimpleModelSwitcher()
        self.connected_clients = []
        self.running = False
        
    async def start_simulation(self):
        print("Starting simulation...")
        self.running = True
        
        while self.running:
            try:
                # Get sensor data
                sensor_data = self.environment.get_sensor_reading()
                
                # Check model switching
                switched, model_type, vision_score = self.model_switcher.should_switch_model(sensor_data)
                
                # Create data package
                data_package = {
                    "timestamp": sensor_data.timestamp,
                    "sensor_data": asdict(sensor_data),
                    "vision_score": vision_score,
                    "current_model": model_type.value,
                    "model_switched": switched,
                    "performance": {
                        "energy_consumption": 15 if model_type == ModelType.YOLOV8N else 45,
                        "processing_time": 25 if model_type == ModelType.YOLOV8N else 85,
                        "accuracy": 0.75 if model_type == ModelType.YOLOV8N else 0.92
                    },
                    "detection": {
                        "garbage_detected": random.choice([True, False]),
                        "object_count": random.randint(0, 3),
                        "confidence_scores": [random.uniform(0.6, 0.95) for _ in range(random.randint(0, 3))]
                    }
                }
                
                # Send to clients
                await self.broadcast_data(data_package)
                print(f"Sent data: Model={model_type.value}, Vision={vision_score:.2f}")
                
                await asyncio.sleep(2.0)  # Send data every 2 seconds
                
            except Exception as e:
                print(f"Error in simulation: {e}")
                await asyncio.sleep(2.0)
    
    async def broadcast_data(self, data):
        if self.connected_clients:
            message = json.dumps(data)
            disconnected = []
            
            for client in self.connected_clients:
                try:
                    await client.send_text(message)
                except:
                    disconnected.append(client)
            
            for client in disconnected:
                self.connected_clients.remove(client)
    
    def add_client(self, websocket):
        self.connected_clients.append(websocket)
        print(f"Client connected. Total: {len(self.connected_clients)}")
    
    def remove_client(self, websocket):
        if websocket in self.connected_clients:
            self.connected_clients.remove(websocket)
            print(f"Client disconnected. Total: {len(self.connected_clients)}")

# Create FastAPI app
app = FastAPI()
detection_system = SimpleDetectionSystem()

# Check if static directory exists
if not os.path.exists("static"):
    print("WARNING: 'static' directory not found!")
    print("Please create a 'static' folder and put index.html inside it")

# Try to mount static files
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
    print("Static files mounted successfully")
except Exception as e:
    print(f"Could not mount static files: {e}")

@app.get("/")
async def read_root():
    """Serve the main page"""
    try:
        return FileResponse('static/index.html')
    except Exception as e:
        print(f"Error serving index.html: {e}")
        return HTMLResponse("""
        <html>
        <head><title>Debug Page</title></head>
        <body>
            <h1>Debug Information</h1>
            <p>Static files not found. Please check:</p>
            <ul>
                <li>Create a 'static' folder in the same directory as main.py</li>
                <li>Put index.html inside the static folder</li>
                <li>Restart the server</li>
            </ul>
            <p>Current working directory: """ + os.getcwd() + """</p>
            <p>Files in current directory: """ + str(os.listdir('.')) + """</p>
        </body>
        </html>
        """)

@app.get("/test")
async def test_endpoint():
    """Test endpoint to verify server is working"""
    return {"message": "Server is working!", "timestamp": time.time()}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    print("WebSocket connection attempt...")
    await websocket.accept()
    print("WebSocket connected!")
    detection_system.add_client(websocket)
    
    try:
        while True:
            # Keep connection alive
            data = await websocket.receive_text()
            print(f"Received: {data}")
    except WebSocketDisconnect:
        print("WebSocket disconnected")
        detection_system.remove_client(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        detection_system.remove_client(websocket)

@app.on_event("startup")
async def startup_event():
    print("Starting up application...")
    # Start simulation in background
    asyncio.create_task(detection_system.start_simulation())
    print("Simulation task started")

if __name__ == "__main__":
    print("=" * 50)
    print("UNDERWATER DETECTION SYSTEM - DEBUG VERSION")
    print("=" * 50)
    print(f"Current directory: {os.getcwd()}")
    print(f"Files in directory: {os.listdir('.')}")
    
    if os.path.exists("static"):
        print(f"Static directory contents: {os.listdir('static')}")
    else:
        print("❌ Static directory NOT FOUND!")
        print("Please create: static/index.html")
    
    print("=" * 50)
    print("Starting server on http://localhost:8000")
    print("Test endpoint: http://localhost:8000/test")
    print("=" * 50)
    
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")