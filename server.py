import os
import asyncio
import json
import logging
import psutil
import websockets

# Configure logging for educational and debugging purposes.
# In a production system, this helps us monitor the health of the broadcast service.
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Thread-safe (in the context of the asyncio event loop) set of connected WebSocket clients.
# This connection pool allows us to track who is currently listening to the metrics.
# A set is ideal here for O(1) addition and removal.
connected_clients = set()

async def collect_metrics() -> dict:
    """
    Polls the OS kernel for hardware metrics using the psutil library.
    Returns a dictionary structured as a clean JSON payload.
    """
    # CPU usage: current total percentage across all logical cores.
    # We pass interval=None to ensure this call doesn't block the async loop.
    cpu_usage = psutil.cpu_percent(interval=None)
    
    # RAM usage: percentage of physical memory currently utilized.
    ram = psutil.virtual_memory()
    ram_usage = ram.percent
    
    # Network I/O: accumulated bytes sent and received since boot.
    net_io = psutil.net_io_counters()
    network_sent = net_io.bytes_sent
    network_recv = net_io.bytes_recv
    
    # Disk I/O: read and write counters (accumulated bytes since boot).
    disk_io_counters = psutil.disk_io_counters()
    disk_read = disk_io_counters.read_bytes if disk_io_counters else 0
    disk_write = disk_io_counters.write_bytes if disk_io_counters else 0
    
    return {
        "cpu_usage": cpu_usage,
        "ram_usage": ram_usage,
        "network_sent": network_sent,
        "network_recv": network_recv,
        "disk_io": {
            "read_bytes": disk_read,
            "write_bytes": disk_write
        }
    }

async def collect_and_broadcast():
    """
    Infinite background loop that samples metrics exactly once per second
    and broadcasts the JSON payload to all connected clients asynchronously.
    """
    # Prime the CPU usage metric (the first call to cpu_percent with interval=None 
    # typically returns 0.0 or a baseline, so we call it once before the loop).
    psutil.cpu_percent(interval=None)
    
    while True:
        try:
            # 1. Sample the metrics safely
            metrics = await collect_metrics()
            payload = json.dumps(metrics)
            
            # 2. Broadcast to all active clients
            if connected_clients:
                # We map the send() coroutine to every connected client.
                send_tasks = [client.send(payload) for client in connected_clients]
                
                # Using asyncio.gather with return_exceptions=True is an architectural 
                # requirement for robust broadcasting. It ensures that if one socket 
                # times out or drops unexpectedly, it does NOT crash the entire broadcast loop.
                results = await asyncio.gather(*send_tasks, return_exceptions=True)
                
                # Iterate through results to catch any failed sends
                for client, result in zip(connected_clients.copy(), results):
                    if isinstance(result, Exception):
                        logging.warning(f"Failed to send payload to a client: {result}")
                        
        except Exception as e:
            logging.error(f"Unexpected error in metrics collection/broadcast: {e}")
            
        # 3. Wait exactly one second before the next sampling to maintain a steady cadence
        await asyncio.sleep(1.0)

async def client_handler(websocket):
    """
    Handles individual client WebSocket connections.
    Registers the client upon connection, keeps the socket alive, 
    and handles graceful cleanup upon disconnection to prevent memory leaks.
    """
    client_address = websocket.remote_address
    logging.info(f"New client connected: {client_address}. Active clients: {len(connected_clients) + 1}")
    
    # Register the new client into our connection pool
    connected_clients.add(websocket)
    
    try:
        # Keep the connection open and listen for incoming messages.
        # In a purely broadcasting architecture, the client just listens, 
        # but we must await the socket to keep the connection context active.
        async for _ in websocket:
            pass 
    except websockets.exceptions.ConnectionClosed as e:
        logging.info(f"Client disconnected abruptly: {client_address} - {e}")
    finally:
        # Graceful cleanup: regardless of how the connection ended, remove it from the pool.
        # This prevents our server from leaking memory or sending to dead sockets.
        connected_clients.remove(websocket)
        logging.info(f"Client cleaned up: {client_address}. Active clients: {len(connected_clients)}")

async def main():
    """
    Main orchestration entry point.
    Starts the WebSocket server and the background metrics broadcasting loop.
    """
    # Grab Render's dynamic cloud port, or default to 8765 if running locally
    port = int(os.environ.get("PORT", 8765))
    
    # 1. Start the WebSocket server on 0.0.0.0 (allows external internet connections)
    server = await websockets.serve(client_handler, "0.0.0.0", port)
    
    logging.info("Real-Time Infrastructure Monitor started.")
    logging.info(f"WebSocket server listening on port {port}")
    
    # 2. Start the background metrics collection loop as an independent task
    broadcast_task = asyncio.create_task(collect_and_broadcast())
    
    # 3. Keep the main asyncio event loop running forever
    await asyncio.Future()

if __name__ == "__main__":
    try:
        # Use asyncio.run() to elegantly create and manage the main event loop
        asyncio.run(main())
    except KeyboardInterrupt:
        # pyrefly: ignore [parse-error]
        logging.info("Server manually shut down via KeyboardInterrupt.")