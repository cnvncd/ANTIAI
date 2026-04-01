# Adversarial Video Processor

A complete web application that applies imperceptible adversarial noise to video files. The system processes videos frame-by-frame, adding subtle perturbations that are invisible to humans but can disrupt common computer vision pipelines.

## Features

- **Modern React Frontend**: Clean UI with drag-and-drop video upload
- **Multiple Video Upload**: Upload multiple videos at once (max 200MB total)
- **FastAPI Backend**: Efficient video processing with Python
- **Adversarial Noise Generation**: 
  - Pixel-level perturbations (L-infinity bounded)
  - Frequency domain perturbations (DCT-based)
  - Temporally consistent (no flickering)
  - High visual quality (PSNR > 35, high SSIM)
- **Two Protection Levels**:
  - Light Protection: Subtle noise (epsilon=8)
  - Stronger Protection: More aggressive noise (epsilon=12)
- **Complete Video Reconstruction**: Preserves original FPS, resolution, and audio
- **Quality Metrics**: PSNR and SSIM calculations
- **ZIP Output**: All processed videos packaged with metadata

## Requirements

### Backend
- Python 3.8+
- FFmpeg (must be installed and in PATH)
- OpenCV
- NumPy, SciPy

### Frontend
- Node.js 14+
- npm or yarn

## Installation

### 1. Install FFmpeg

**Windows:**
```bash
# Download from https://ffmpeg.org/download.html
# Add to PATH
```

**macOS:**
```bash
brew install ffmpeg
```

**Linux:**
```bash
sudo apt-get install ffmpeg
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install
```

## Running the Application

### 1. Start Backend Server

```bash
cd backend
python main.py
```

The API will be available at `http://localhost:8000`

### 2. Start Frontend Development Server

```bash
cd frontend
npm start
```

The application will open at `http://localhost:3000`

## Usage

1. **Upload Videos**: Drag and drop multiple video files (max 200MB total) or click to browse
2. **Manage Files**: View the list of selected videos and remove any if needed
3. **Preview**: View the first video preview
4. **Select Protection Level**: Choose between "Light Protection" or "Stronger Protection"
5. **Process**: Click "Process Video" and wait for completion
6. **Download**: Download the ZIP file containing:
   - `processed_[filename].mp4`: All processed videos with adversarial noise
   - `metadata.json`: Processing details and quality metrics for all videos

## How It Works

### Adversarial Noise Generation

The system applies two types of imperceptible perturbations:

1. **Structured Pixel-Level Noise**:
   - Random noise bounded by L-infinity norm (epsilon)
   - Spatially smoothed to avoid pure random patterns
   - Maintains visual coherence

2. **Frequency Domain Perturbations**:
   - DCT-based modifications to mid-frequency components
   - Less perceptible than spatial domain changes
   - Targets frequencies between 20-60% of max frequency

### Video Processing Pipeline

1. Extract video metadata (FPS, resolution, codec)
2. Separate audio track
3. Extract all frames
4. Apply adversarial noise to each frame
5. Reconstruct video from noised frames
6. Reattach original audio
7. Package result with samples and metadata

### Quality Metrics

- **PSNR (Peak Signal-to-Noise Ratio)**: Measures pixel-level similarity (higher is better, >35 dB is excellent)
- **SSIM (Structural Similarity Index)**: Measures perceptual similarity (0-1, closer to 1 is better)

## API Endpoints

### POST `/api/process`
Process multiple videos with adversarial noise.

**Parameters:**
- `videos` (files): Multiple video files to process
- `protection_level` (string): "light" or "strong"

**Response:**
```json
{
  "status": "success",
  "download_url": "/api/download/batch_result.zip",
  "total_videos": 3,
  "metadata": {
    "batch_id": "abc123",
    "total_videos": 3,
    "protection_level": "light",
    "videos": [
      {
        "original_filename": "video1.mp4",
        "video_index": 1,
        "original_fps": 30.0,
        "resolution": "1920x1080",
        "total_frames": 300
      }
    ]
  }
}
```

### GET `/api/download/{filename}`
Download processed video ZIP file.

### DELETE `/api/cleanup/{filename}`
Delete processed file after download.

## Project Structure

```
.
├── backend/
│   ├── main.py                 # FastAPI application
│   ├── adversarial_noise.py    # Noise generation logic
│   ├── video_processor.py      # Video processing pipeline
│   └── requirements.txt        # Python dependencies
├── frontend/
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.js             # Main React component
│   │   ├── App.css            # Styles
│   │   └── index.js           # Entry point
│   └── package.json           # Node dependencies
└── README.md
```

## Testing

### Test with Sample Video

```bash
# Create a simple test video (requires FFmpeg)
ffmpeg -f lavfi -i testsrc=duration=5:size=640x480:rate=30 -pix_fmt yuv420p test_video.mp4

# Upload through the web interface
```

### Manual API Testing

```bash
# Test backend directly with multiple videos
curl -X POST http://localhost:8000/api/process \
  -F "videos=@test_video1.mp4" \
  -F "videos=@test_video2.mp4" \
  -F "protection_level=light"
```

## Performance

- Handles multiple videos up to 200MB total
- Processing time depends on:
  - Number of videos
  - Video length
  - Resolution
  - Protection level
  - System hardware
- Typical processing: ~1-2 seconds per second of video

## Limitations

- Maximum total file size: 200MB
- Requires FFmpeg installation
- Processing is CPU-intensive
- Temporary files are stored during processing

## Technical Details

### Adversarial Approach

The implementation uses a combination of:
- **Spatial domain perturbations**: Direct pixel modifications with smoothing
- **Frequency domain perturbations**: DCT coefficient modifications
- **Temporal consistency**: Frame-independent but deterministic noise patterns

This approach is designed to:
- Maintain high visual quality
- Disrupt edge detection and feature extraction
- Avoid compression artifacts
- Preserve video playback compatibility

### Video Encoding

- Codec: H.264 (libx264)
- Preset: Medium (balance between speed and quality)
- CRF: 18 (high quality)
- Audio: AAC codec, copied from original

## Troubleshooting

**FFmpeg not found:**
- Ensure FFmpeg is installed and in system PATH
- Test with: `ffmpeg -version`

**Import errors:**
- Activate virtual environment
- Reinstall dependencies: `pip install -r requirements.txt`

**CORS errors:**
- Ensure backend is running on port 8000
- Check frontend API_BASE_URL in App.js

**Processing fails:**
- Check video format compatibility
- Verify file size < 200MB
- Check backend logs for errors

## License

This project is for educational and research purposes.

## Disclaimer

This tool is designed for legitimate video protection and research purposes. Users are responsible for ensuring their use complies with applicable laws and regulations.
