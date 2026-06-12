import subprocess
import sys
import time
import os
import signal


def run_app():
    print("=" * 60)
    print(" STARTING RAGACADAMIA APP LAUNCHER ")
    print("=" * 60)
    
    # Identify path to current python interpreter to avoid path conflicts
    python_exe = sys.executable

    # Command arguments
    backend_cmd = [
        python_exe, "-m", "uvicorn", "backend.main:app", 
        "--host", "127.0.0.1", 
        "--port", "8000"
    ]
    
    frontend_cmd = [
        python_exe, "-m", "streamlit", "run", "frontend/app.py",
        "--server.port", "8501",
        "--server.address", "127.0.0.1"
    ]

    processes = []
    try:
        print("\nStarting Backend Server (FastAPI on http://127.0.0.1:8000)...")
        backend_proc = subprocess.Popen(
            backend_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        processes.append(("Backend", backend_proc))
        
        # Give backend 2 seconds to initialize ports
        time.sleep(2)
        
        print("Starting Frontend Server (Streamlit on http://127.0.0.1:8501)...")
        frontend_proc = subprocess.Popen(
            frontend_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        processes.append(("Frontend", frontend_proc))

        print("\nBoth servers are running! Press Ctrl+C to terminate.")
        print("-" * 60)

        # Make output non-blocking or just poll and print
        os.set_inheritable(backend_proc.stdout.fileno(), True)
        os.set_inheritable(frontend_proc.stdout.fileno(), True)

        # Set read streams to non-blocking (Windows needs special handling or direct polling check)
        # To remain simple and cross-platform: we poll processes and stream stdout
        while True:
            # Check if processes are still alive
            for name, proc in processes:
                exit_code = proc.poll()
                if exit_code is not None:
                    print(f"\n[SYSTEM] {name} process exited with code {exit_code}.")
                    # If one fails, exit loop to trigger cleanup
                    raise KeyboardInterrupt

            # Simple sleep to reduce CPU usage
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nShutting down servers...")
    finally:
        for name, proc in processes:
            if proc.poll() is None:
                print(f"Terminating {name}...")
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    print(f"Force-killing {name}...")
                    proc.kill()
        print("Shutdown complete. Bye!")


if __name__ == "__main__":
    run_app()
