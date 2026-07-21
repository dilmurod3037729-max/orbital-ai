import requests
import json
import time

# Configuration
CLUSTER_URL = "http://localhost:8000"  # URL of the Master Node (Orchestrator)

def check_status():
    """Check if the cluster is online and models are deployed."""
    try:
        response = requests.get(f"{CLUSTER_URL}/status")
        if response.status_code == 200:
            status = response.json()
            print(f"✅ Cluster Status: {status.get('status', 'Unknown')}")
            print(f"   Model: {status.get('model_name', 'None')}")
            print(f"   GPUs: {status.get('total_gpus', 0)}")
            return status
        else:
            print(f"❌ Error: {response.status_code} - {response.text}")
            return None
    except requests.exceptions.ConnectionError:
        print("❌ Could not connect to cluster. Is the Master Node running?")
        return None

def generate_text(prompt, max_tokens=100, temperature=0.7):
    """Generate text using the deployed model."""
    payload = {
        "prompt": prompt,
        "sampling_params": {
            "max_tokens": max_tokens,
            "temperature": temperature
        }
    }
    
    try:
        print(f"\n📝 Sending prompt: '{prompt}'...")
        start_time = time.time()
        response = requests.post(f"{CLUSTER_URL}/generate", json=payload)
        end_time = time.time()
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Response ({end_time - start_time:.2f}s):")
            print("-" * 40)
            print(result.get("text", ""))
            print("-" * 40)
            return result.get("text", "")
        else:
            print(f"❌ Generation Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"❌ Request Failed: {str(e)}")
        return None

if __name__ == "__main__":
    print("🚀 Orbital AI Client Example")
    print("============================")
    
    # 1. Check Status
    status = check_status()
    
    if status and status.get("status") == "Healthy":
        # 2. Generate Text if healthy
        generate_text("Explain the theory of relativity in simple terms.")
        generate_text("Write a python function to calculate fibonacci numbers.")
    elif status:
        print("\n⚠️ Cluster is busy or model is not deployed. Please check the dashboard.")
