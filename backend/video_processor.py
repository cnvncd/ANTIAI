import os
import cv2
import numpy as np
import subprocess
import json
import shutil
from pathlib import Path
from typing import List, Tuple
from adversarial_noise import AdversarialNoiseGenerator


class VideoProcessor:
    """Process videos with adversarial noise."""

    def __init__(self, temp_dir: str = "temp"):
        """Initialize video processor."""
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(exist_ok=True)

    def process_video(
        self,
        input_path: str,
        output_path: str,
        protection_level: str = "light",
        progress_callback=None,
    ) -> dict:
        """
        Process video by applying adversarial noise to each frame.

        Args:
            input_path: Path to input video
            output_path: Path to output video
            protection_level: "light" or "strong"
            progress_callback: Optional callback function for progress updates

        Returns:
            Metadata dictionary with processing info
        """
        # Create unique temp directory for this video
        video_id = os.path.basename(input_path).split(".")[0]
        work_dir = self.temp_dir / video_id
        work_dir.mkdir(exist_ok=True)

        frames_dir = work_dir / "frames"
        noised_dir = work_dir / "noised"
        frames_dir.mkdir(exist_ok=True)
        noised_dir.mkdir(exist_ok=True)

        try:
            # Preprocess video: normalize to 540x960 and 24 FPS
            if progress_callback:
                progress_callback("Preprocessing video to 540x960 @ 24 FPS...")

            preprocessed_path = work_dir / "preprocessed.mp4"
            self._preprocess_video(input_path, str(preprocessed_path))

            # Extract video info from preprocessed video
            video_info = self._get_video_info(str(preprocessed_path))

            # Extract audio from preprocessed video
            audio_path = work_dir / "audio.aac"
            self._extract_audio(str(preprocessed_path), str(audio_path))

            # Extract frames from preprocessed video
            if progress_callback:
                progress_callback("Extracting frames...")
            frame_paths = self._extract_frames(str(preprocessed_path), str(frames_dir))

            # Apply adversarial noise
            noise_gen = AdversarialNoiseGenerator(protection_level)
            metrics_list = []

            total_frames = len(frame_paths)
            if progress_callback:
                progress_callback(f"Processing frames: 0/{total_frames}")

            for i, frame_path in enumerate(frame_paths):
                frame = cv2.imread(frame_path)
                noised_frame = noise_gen.apply_noise(frame)

                # Save noised frame
                output_frame_path = noised_dir / f"frame_{i:06d}.png"
                cv2.imwrite(str(output_frame_path), noised_frame)

                # Update progress
                if progress_callback and (i + 1) % 5 == 0:  # Update every 5 frames
                    progress_callback(f"Processing frames: {i + 1}/{total_frames}")

                # Calculate metrics for first frame as sample
                if i == 0:
                    metrics = noise_gen.calculate_metrics(frame, noised_frame)
                    metrics_list.append(metrics)

            # Final progress update
            if progress_callback:
                progress_callback(f"Processing frames: {total_frames}/{total_frames}")

            # Reconstruct video
            if progress_callback:
                progress_callback("Reconstructing video...")
            self._reconstruct_video(
                str(noised_dir),
                str(audio_path),
                output_path,
                video_info["fps"],
                video_info["width"],
                video_info["height"],
            )

            # Create metadata
            metadata = {
                "protection_level": protection_level,
                "original_fps": video_info["fps"],
                "resolution": f"{video_info['width']}x{video_info['height']}",
                "total_frames": len(frame_paths),
                "sample_metrics": metrics_list[0] if metrics_list else {},
                "codec": video_info.get("codec", "h264"),
            }

            return metadata

        finally:
            # Cleanup
            shutil.rmtree(work_dir, ignore_errors=True)

    def _get_video_info(self, video_path: str) -> dict:
        """Extract video metadata using ffprobe."""
        cmd = [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_streams",
            video_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        data = json.loads(result.stdout)

        video_stream = next(s for s in data["streams"] if s["codec_type"] == "video")

        fps_parts = video_stream["r_frame_rate"].split("/")
        fps = int(fps_parts[0]) / int(fps_parts[1])

        return {
            "fps": fps,
            "width": video_stream["width"],
            "height": video_stream["height"],
            "codec": video_stream.get("codec_name", "h264"),
        }

    def _preprocess_video(self, input_path: str, output_path: str):
        """Preprocess video to normalize to 540x960 and 24 FPS."""
        cmd = [
            "ffmpeg",
            "-i",
            input_path,
            "-vf",
            "scale=540:960",  # Scale to 540x960
            "-r",
            "24",  # Set to 24 FPS
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-y",
            output_path,
        ]
        subprocess.run(cmd, capture_output=True)

    def _extract_audio(self, video_path: str, audio_path: str):
        """Extract audio from video."""
        cmd = ["ffmpeg", "-i", video_path, "-vn", "-acodec", "copy", "-y", audio_path]
        subprocess.run(cmd, capture_output=True)

    def _extract_frames(self, video_path: str, frames_dir: str) -> List[str]:
        """Extract frames from video."""
        cap = cv2.VideoCapture(video_path)
        frame_paths = []
        frame_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame_path = os.path.join(frames_dir, f"frame_{frame_count:06d}.png")
            cv2.imwrite(frame_path, frame)
            frame_paths.append(frame_path)
            frame_count += 1

        cap.release()
        return frame_paths

    def _reconstruct_video(
        self,
        frames_dir: str,
        audio_path: str,
        output_path: str,
        fps: float,
        width: int,
        height: int,
    ):
        """Reconstruct video from frames and audio."""
        # Create video from frames
        temp_video = str(Path(output_path).parent / "temp_video.mp4")

        cmd = [
            "ffmpeg",
            "-framerate",
            str(fps),
            "-i",
            os.path.join(frames_dir, "frame_%06d.png"),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-y",
            temp_video,
        ]
        subprocess.run(cmd, capture_output=True)

        # Add audio if exists
        if os.path.exists(audio_path) and os.path.getsize(audio_path) > 0:
            cmd = [
                "ffmpeg",
                "-i",
                temp_video,
                "-i",
                audio_path,
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-strict",
                "experimental",
                "-y",
                output_path,
            ]
            subprocess.run(cmd, capture_output=True)
            os.remove(temp_video)
        else:
            shutil.move(temp_video, output_path)
