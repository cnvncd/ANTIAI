from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import List
import os
import shutil
import zipfile
import json
import uuid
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
async def process_videos(
    videos: List[UploadFile] = File(...), protection_level: str = Form("light")
):
    """
    Process multiple uploaded videos with adversarial noise.

    Args:
        videos: List of video files
        protection_level: "light" or "strong"
    """
    if protection_level not in ["light", "strong"]:
        raise HTTPException(400, "Invalid protection level")

    if not videos:
        raise HTTPException(400, "No videos provided")

    # Generate unique batch ID
    batch_id = str(uuid.uuid4())[:8]
    batch_dir = UPLOAD_DIR / batch_id
    batch_dir.mkdir(exist_ok=True)

    temp_paths = []
    total_size = 0
    chunk_size = 1024 * 1024  # 1MB

    try:
        # Save all videos and validate total size
        for video in videos:
            filename = video.filename or "video.mp4"
            temp_path = batch_dir / filename
            file_size = 0

            with open(temp_path, "wb") as f:
                while chunk := await video.read(chunk_size):
                    file_size += len(chunk)
                    total_size += len(chunk)

                    # Check total size limit
                    if total_size > 200 * 1024 * 1024:  # 200MB
                        raise HTTPException(400, "Total file size exceeds 200MB limit")

                    f.write(chunk)

            temp_paths.append(temp_path)
            print(f"Uploaded: {filename} ({file_size / (1024 * 1024):.2f} MB)")

        print(f"Total size: {total_size / (1024 * 1024):.2f} MB")

        # Process all videos
        processed_videos = []
        all_metadata = []

        for idx, temp_path in enumerate(temp_paths):
            print(f"Processing video {idx + 1}/{len(temp_paths)}: {temp_path.name}")

            video_id = temp_path.stem
            original_ext = temp_path.suffix or ".mp4"
            output_video_path = (
                OUTPUT_DIR / f"{batch_id}_{video_id}_processed{original_ext}"
            )

            def progress_callback(message: str):
                print(f"[{idx + 1}/{len(temp_paths)}] {message}")

            metadata = processor.process_video(
                str(temp_path),
                str(output_video_path),
                protection_level,
                progress_callback,
            )

            metadata["original_filename"] = temp_path.name
            metadata["video_index"] = idx + 1
            all_metadata.append(metadata)
            processed_videos.append(output_video_path)

        # Create ZIP file with all processed videos
        zip_path = OUTPUT_DIR / f"{batch_id}_result.zip"

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            # Add all processed videos
            for idx, video_path in enumerate(processed_videos):
                original_name = temp_paths[idx].stem
                original_ext = temp_paths[idx].suffix or ".mp4"
                zipf.write(video_path, f"processed_{original_name}{original_ext}")

            # Add metadata for all videos
            metadata_json = json.dumps(
                {
                    "batch_id": batch_id,
                    "total_videos": len(processed_videos),
                    "protection_level": protection_level,
                    "videos": all_metadata,
                },
                indent=2,
            )
            zipf.writestr("metadata.json", metadata_json)

        # Cleanup
        shutil.rmtree(batch_dir)
        for video_path in processed_videos:
            os.remove(video_path)

        return {
            "status": "success",
            "download_url": f"/api/download/{batch_id}_result.zip",
            "total_videos": len(processed_videos),
            "metadata": {
                "batch_id": batch_id,
                "total_videos": len(processed_videos),
                "protection_level": protection_level,
                "videos": all_metadata,
            },
        }

    except Exception as e:
        # Cleanup on error
        if batch_dir.exists():
            shutil.rmtree(batch_dir)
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
