
---

##  Setup & Installation

### 1. **Clone the Repository**

```bash
git clone https://github.com/4maan4hmed/UAV-Sensor-simulation
cd UAV-Sensor-simulation
```

### 2. **Create Project Structure**

If not already present:

```bash
mkdir static
```

Place your **frontend files** (HTML, CSS, JS) inside the `static/` folder.

### 3. **Install Dependencies**

```bash
pip install -r requirements.txt
```

**requirements.txt**

```
fastapi==0.104.1
uvicorn[standard]==0.24.0
websockets==12.0
numpy==1.24.3
python-multipart==0.0.6
```

### 4. **Run the Application**

```bash
python main.py
```

This will:

* Start the **FastAPI server** on [http://localhost:8000](http://localhost:8000)
* Begin the **simulation loop**
* Serve the **dashboard** at [http://localhost:8000](http://localhost:8000)

### 5. **View in Browser**

Open:

```
http://localhost:8000
```

You should now see the live dashboard.

---

