
import os
from dotenv import load_dotenv

from pathlib import Path
import threading
import requests as http_requests

from flask import Flask, jsonify, request
from services.product3dService import Product3dService
from PIL import Image, ImageOps

load_dotenv()
app = Flask(__name__)
product3d_service = Product3dService()

PRODUCT3D_CALLBACK_SECRET = os.environ.get("PRODUCT3D_CALLBACK_SECRET")  

def notify_laravel(callback_url, payload):
    """Callback JSON simple — utilisé pour 'processing' et 'failed'."""
    try:
        response = http_requests.post(
            callback_url,
            json=payload,
            headers={"X-Callback-Secret": PRODUCT3D_CALLBACK_SECRET},
            timeout=10,
        )
        print("STATUS:", response.status_code)
        print("RESPONSE:", response.text)
        if not response.ok:
            app.logger.error(f"Laravel callback returned {response.status_code}: {response.text}")
    except http_requests.RequestException as e:
        app.logger.error(f"Failed to notify Laravel: {e}")


def notify_laravel_with_model(callback_url, payload, glb_path):
    """Callback multipart avec fichier .glb — utilisé uniquement pour 'done'."""
    try:
        with open(glb_path, "rb") as f:
            files = {"model": ("mesh.glb", f, "model/gltf-binary")}
            response = http_requests.post(
                callback_url,
                data=payload,
                files=files,
                headers={"X-Callback-Secret": PRODUCT3D_CALLBACK_SECRET},
                timeout=30,
            )
        print("STATUS:", response.status_code)
        print("RESPONSE:", response.text)
        if not response.ok:
            app.logger.error(f"Laravel callback returned {response.status_code}: {response.text}")
    except http_requests.RequestException as e:
        app.logger.error(f"Failed to notify Laravel with model: {e}")

def run_pipeline_in_background(job_id, product_id, photos, callback_url):
    app.logger.info(f"[job {job_id}] Background thread started")
    try:
        result = product3d_service.process(
            job_id=job_id,
            product_id=product_id,
            photos=photos,
            progress_callback=lambda progress: (
                app.logger.info(f"[job {job_id}] progress: {progress}%"),
                notify_laravel(callback_url, {"job_id": job_id, "status": "processing", "progress": progress}),
            ),
        )
        app.logger.info(f"[job {job_id}] Pipeline finished successfully")

        notify_laravel_with_model(
            callback_url,
            {"job_id": job_id, "status": "done", "progress": 100},
            result["glb_path"],
        )
    except Exception as e:
        app.logger.exception(f"[job {job_id}] Pipeline failed")
        notify_laravel(callback_url, {
            "job_id": job_id,
            "status": "failed",
            "error_message": str(e),
        })
        
@app.post("/api/product3d/reconstruct")
def reconstruct():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Request body is required"}), 400

    job_id = data.get("job_id")
    product_id = data.get("product_id")
    photos = data.get("photos", [])
    callback_url = data.get("callback_url")

    if not callback_url:
        return jsonify({"success": False, "message": "callback_url is required"}), 400

    # process() n'est PLUS appelé ici, dans le thread de la requête.
    # Il est délégué à un thread séparé qui tourne en arrière-plan.
    thread = threading.Thread(
        target=run_pipeline_in_background,
        args=(job_id, product_id, photos, callback_url),
        daemon=True,
    )
    thread.start()

    return jsonify({
        "success": True,
        "message": "3D reconstruction started",
        "data": {"job_id": job_id, "status": "processing"},
    }), 202



if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True,
        use_reloader=False
)