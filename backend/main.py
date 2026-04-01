from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
import zipfile
import json
from pathlib import Path
from video_processor import VideoProcessor

app = FastAPI(title="Adversarial Video Processor")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directories
UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

processor = VideoProcessor()


@app.get("/")
async def root():
    return {"message": "Adversarial Video Processor API"}


@app.post("/api/process")
async def process_video(
    video: UploadFile = File(...), protection_level: str = Form("light")
):
    """
    Process uploaded video with adversarial noise.

    Args:
        video: Video file
        protection_level: "light" or "strong"
    """
    if protection_level not in ["light", "strong"]:
        raise HTTPException(400, "Invalid protection level")

    # Validate file size (200MB max)
    file_size = 0
    chunk_size = 1024 * 1024  # 1MB
    temp_path = UPLOAD_DIR / video.filename

    try:
        with open(temp_path, "wb") as f:
            while chunk := await video.read(chunk_size):
                file_size += len(chunk)
                if file_size > 200 * 1024 * 1024:  # 200MB
                    raise HTTPException(400, "File too large (max 200MB)")
                f.write(chunk)

        # Process video
        video_id = Path(video.filename).stem
        original_ext = Path(video.filename).suffix or ".mp4"
        output_video_path = OUTPUT_DIR / f"{video_id}_processed{original_ext}"

        metadata = processor.process_video(
            str(temp_path), str(output_video_path), protection_level
        )

        # Create sample frames (first frame before/after)
        sample_dir = OUTPUT_DIR / f"{video_id}_samples"
        sample_dir.mkdir(exist_ok=True)

        # Extract first frame from original and processed
        import cv2

        cap_orig = cv2.VideoCapture(str(temp_path))
        ret, frame_orig = cap_orig.read()
        if ret:
            cv2.imwrite(str(sample_dir / "original_frame.png"), frame_orig)
        cap_orig.release()

        cap_proc = cv2.VideoCapture(str(output_video_path))
        ret, frame_proc = cap_proc.read()
        if ret:
            cv2.imwrite(str(sample_dir / "processed_frame.png"), frame_proc)
        cap_proc.release()

        # Save metadata
        with open(sample_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)

        # Create ZIP file
        zip_path = OUTPUT_DIR / f"{video_id}_result.zip"
        # Preserve original extension for the filename inside zip
        original_ext = Path(video.filename).suffix or ".mp4"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(output_video_path, f"processed_video{original_ext}")

        # Cleanup
        os.remove(temp_path)
        shutil.rmtree(sample_dir)
        os.remove(output_video_path)

        return {
            "status": "success",
            "download_url": f"/api/download/{video_id}_result.zip",
            "metadata": metadata,
        }

    except Exception as e:
        # Cleanup on error
        if temp_path.exists():
            os.remove(temp_path)
        print(f"ERROR: {str(e)}")
        import traceback

        traceback.print_exc()
        raise HTTPException(500, f"Processing failed: {str(e)}")


@app.get("/api/download/{filename}")
async def download_file(filename: str):
    """Download processed video ZIP file."""
    file_path = OUTPUT_DIR / filename

    if not file_path.exists():
        raise HTTPException(404, "File not found")

    return FileResponse(path=file_path, filename=filename, media_type="application/zip")


@app.delete("/api/cleanup/{filename}")
async def cleanup_file(filename: str):
    """Delete processed file after download."""
    file_path = OUTPUT_DIR / filename

    if file_path.exists():
        os.remove(file_path)
        return {"status": "deleted"}

    return {"status": "not_found"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
