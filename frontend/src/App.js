import React, { useState, useRef } from 'react';
import axios from 'axios';
import './App.css';

const API_BASE_URL = 'http://localhost:8000';

function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [protectionLevel, setProtectionLevel] = useState('strong');
  const [processing, setProcessing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const fileInputRef = useRef(null);
  const dropZoneRef = useRef(null);

  const handleFileSelect = (file) => {
    if (!file) return;

    // Validate file type
    if (!file.type.startsWith('video/')) {
      setError('Please select a valid video file');
      return;
    }

    // Validate file size (200MB)
    if (file.size > 200 * 1024 * 1024) {
      setError('File size must be less than 200MB');
      return;
    }

    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    setError(null);
    setResult(null);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropZoneRef.current.classList.remove('drag-over');

    const file = e.dataTransfer.files[0];
    handleFileSelect(file);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropZoneRef.current.classList.add('drag-over');
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropZoneRef.current.classList.remove('drag-over');
  };

  const handleFileInputChange = (e) => {
    const file = e.target.files[0];
    handleFileSelect(file);
  };

  const handleProcess = async () => {
    if (!selectedFile) return;

    setProcessing(true);
    setProgress(0);
    setError(null);
    setResult(null);

    const formData = new FormData();
    formData.append('video', selectedFile);
    formData.append('protection_level', protectionLevel);

    try {
      // Simulate progress
      const progressInterval = setInterval(() => {
        setProgress((prev) => Math.min(prev + 10, 90));
      }, 500);

      const response = await axios.post(`${API_BASE_URL}/api/process`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      clearInterval(progressInterval);
      setProgress(100);
      setResult(response.data);
      
      // Auto-download after processing
      setTimeout(async () => {
        try {
          const downloadResponse = await axios.get(`${API_BASE_URL}${response.data.download_url}`, {
            responseType: 'blob',
          });

          const url = window.URL.createObjectURL(new Blob([downloadResponse.data]));
          const link = document.createElement('a');
          link.href = url;
          link.setAttribute('download', response.data.download_url.split('/').pop());
          document.body.appendChild(link);
          link.click();
          link.remove();

          // Cleanup on server
          await axios.delete(`${API_BASE_URL}/api/cleanup/${response.data.download_url.split('/').pop()}`);
        } catch (downloadErr) {
          console.error('Auto-download failed:', downloadErr);
        }
      }, 500);
    } catch (err) {
      setError(err.response?.data?.detail || 'Processing failed. Please try again.');
    } finally {
      setProcessing(false);
    }
  };

  const handleDownload = async () => {
    if (!result) return;

    try {
      const response = await axios.get(`${API_BASE_URL}${result.download_url}`, {
        responseType: 'blob',
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', result.download_url.split('/').pop());
      document.body.appendChild(link);
      link.click();
      link.remove();

      // Cleanup on server
      await axios.delete(`${API_BASE_URL}/api/cleanup/${result.download_url.split('/').pop()}`);
    } catch (err) {
      setError('Download failed. Please try again.');
    }
  };

  return (
    <div className="App">
      <header className="header">
        <h1>Adversarial Video Processor</h1>
        <p>Apply imperceptible adversarial noise to protect your videos</p>
      </header>

      <main className="main">
        <div className="upload-section">
          <div
            ref={dropZoneRef}
            className="drop-zone"
            onDrop={handleDrop}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onClick={() => fileInputRef.current.click()}
          >
            {!selectedFile ? (
              <>
                <svg className="upload-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                </svg>
                <p className="drop-text">Drag and drop video file here</p>
                <p className="drop-subtext">or click to browse</p>
                <p className="file-limit">Max file size: 200MB</p>
              </>
            ) : (
              <div className="file-info">
                <svg className="file-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                </svg>
                <p className="file-name">{selectedFile.name}</p>
                <p className="file-size">{(selectedFile.size / (1024 * 1024)).toFixed(2)} MB</p>
              </div>
            )}
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept="video/*"
            onChange={handleFileInputChange}
            style={{ display: 'none' }}
          />
        </div>

        {previewUrl && (
          <div className="preview-section">
            <h3>Original Video Preview</h3>
            <video className="video-preview" controls src={previewUrl} />
          </div>
        )}

        {selectedFile && !processing && !result && (
          <div className="controls-section">
            <button className="process-btn" onClick={handleProcess}>
              Process Video
            </button>
          </div>
        )}

        {processing && (
          <div className="progress-section">
            <div className="spinner"></div>
            <p>Processing video... {progress}%</p>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${progress}%` }}></div>
            </div>
          </div>
        )}

        {error && (
          <div className="error-message">
            <p>{error}</p>
          </div>
        )}

        {result && (
          <div className="result-section">
            <div className="success-message">
              <svg className="success-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <h3>Processing Complete!</h3>
            </div>
            
            <div className="metadata">
              <h4>Processing Details:</h4>
              <ul>
                <li>Protection Level: <strong>{result.metadata.protection_level}</strong></li>
                <li>Resolution: <strong>{result.metadata.resolution}</strong></li>
                <li>FPS: <strong>{result.metadata.original_fps}</strong></li>
                <li>Total Frames: <strong>{result.metadata.total_frames}</strong></li>
                {result.metadata.sample_metrics && (
                  <>
                    <li>PSNR: <strong>{result.metadata.sample_metrics.psnr} dB</strong></li>
                    <li>SSIM: <strong>{result.metadata.sample_metrics.ssim}</strong></li>
                  </>
                )}
              </ul>
            </div>

            <button className="download-btn" onClick={handleDownload}>
              Download Result (ZIP)
            </button>
            
            <button 
              className="reset-btn" 
              onClick={() => {
                setSelectedFile(null);
                setPreviewUrl(null);
                setResult(null);
                setError(null);
              }}
            >
              Process Another Video
            </button>
          </div>
        )}
      </main>

      <footer className="footer">
        <p>Videos are processed locally and automatically deleted after download</p>
      </footer>
    </div>
  );
}

export default App;
