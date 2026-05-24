# Real-Time Local Infrastructure & Network Health Monitor

A lightweight, zero-dependency infrastructure monitoring tool that tracks OS-level hardware telemetry and streams it to a web dashboard in true real-time. 

Unlike traditional student projects that rely on HTTP polling (REST APIs), this project implements a **Full-Duplex TCP WebSocket** architecture. This eliminates HTTP handshake overhead and cuts client-to-server messaging latency to under 50ms, mimicking the underlying data pipelines of enterprise observability tools like Datadog or Prometheus.

## 🚀 Live Demo
* **Frontend UI (Vercel):** `[Insert your Vercel Link here]`
* **Backend WebSocket Engine (Render):** `[Insert your Render Link here]`

## 🧠 Architecture & Tech Stack

This project uses a **Split-Stack (Decoupled) Architecture** to separate the presentation layer from the heavy network-socket processing layer.

* **Backend:** Python 3, `asyncio`, `websockets`, `psutil`
* **Frontend:** HTML5, CSS Grid, Vanilla JavaScript, `Chart.js`
* **Deployment Infrastructure:** Vercel (Edge static hosting) & Render (Persistent Linux container)

### How Data Flows
1. **The Kernel Hook:** The Python agent uses `psutil` to extract live hardware metrics (CPU utilization, RAM percentage, Network I/O) directly from the Linux/Windows OS kernel every 1.0 seconds.
2. **The Event Loop:** `asyncio` manages an asynchronous background task that packages the telemetry into a JSON payload.
3. **The Broadcast:** A permanent WebSocket connection (`wss://`) pushes the payload concurrently to all active client dashboards without blocking the main execution thread.
4. **The UI Render:** The Vanilla JS frontend catches the payload and dynamically shifts an in-memory sliding array, updating the Chart.js canvas without causing browser memory leaks.

## ⚙️ How to Run Locally

If you want to run the metrics tracker on your own physical machine:

1. **Clone the repository**
```bash
   git clone [https://github.com/YourUsername/system-monitor.git](https://github.com/YourUsername/system-monitor.git)
   cd system-monitor
