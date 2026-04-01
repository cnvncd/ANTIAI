import cv2
import numpy as np
from scipy.fftpack import dct, idct
from typing import Tuple


class AdversarialNoiseGenerator:
    """
    Generate adversarial perturbations that are perceptually invisible to humans
    but actively disrupt AI/CV pipelines (object detection, classification, tracking).

    Strategy:
      - L-infinity bounded pixel noise (stays under JND threshold)
      - DCT mid-frequency poisoning (disrupts CNN feature maps)
      - Texture gradient inversion (breaks edge detectors used by YOLO/SSD)
      - Checkerboard pattern in imperceptible range (attacks upsampling layers)
    """

    # Maximum-strength protection (now 2.25x the original 'strong' mode)
    _EPSILON = 23
    _FREQ_STRENGTH = 0.063

    def __init__(self, protection_level: str = "strong"):
        """Initialize noise generator with fixed high protection settings."""
        self.epsilon = self._EPSILON
        self.freq_strength = self._FREQ_STRENGTH
        # Pre-build checkerboard kernel once (reused per frame)
        self._checker = self._build_checkerboard(8)

    def apply_noise(self, frame: np.ndarray) -> np.ndarray:
        """
        Apply combined adversarial noise to a single BGR frame.
        All noise components stay within L-inf epsilon so humans cannot distinguish.
        """
        f = frame.astype(np.float32)

        # 1. Perturb frequency domain (disrupts CNN convolution layers)
        freq = self._frequency_attack(f)

        # 2. Gradient-sign noise (FGSM-inspired, no model needed — uses image gradients)
        grad = self._gradient_sign_noise(f)

        # 3. Imperceptible checkerboard (breaks deconvolution/upsampling artifacts in detectors)
        checker = self._checkerboard_noise(f.shape)

        # Weighted combination — all bounded by epsilon
        combined = freq + grad * 0.5 + checker * 0.3
        combined = np.clip(combined, -self.epsilon, self.epsilon)

        result = np.clip(f + combined, 0, 255)
        return result.astype(np.uint8)

    # ------------------------------------------------------------------
    # Private attack components
    # ------------------------------------------------------------------

    def _frequency_attack(self, frame: np.ndarray) -> np.ndarray:
        """
        Perturb DCT mid-frequency coefficients.
        Mid-frequencies are invisible to HVS but critical for CNN feature extraction.
        """
        h, w, c = frame.shape
        noise = np.zeros_like(frame)

        for ch in range(c):
            coeffs = dct(dct(frame[:, :, ch].T, norm="ortho").T, norm="ortho")
            mask = self._freq_mask(h, w)
            # Sign of existing coefficients — push them in their own direction to confuse
            perturbation = np.sign(coeffs) * self.freq_strength * np.abs(coeffs).max()
            coeffs += perturbation * mask
            restored = idct(idct(coeffs.T, norm="ortho").T, norm="ortho")
            noise[:, :, ch] = restored - frame[:, :, ch]

        return noise

    def _gradient_sign_noise(self, frame: np.ndarray) -> np.ndarray:
        """
        FGSM-inspired attack using image spatial gradients as a proxy for loss gradient.
        Edges and textures are perturbed in the direction that maximises local contrast
        change — this maximally confuses feature detectors without visible artifacts.
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        grad_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        grad_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        # Combined gradient sign
        grad_sign = np.sign(grad_x + grad_y).astype(np.float32)
        # Spread across all channels
        noise = np.stack([grad_sign] * 3, axis=2) * self.epsilon
        return noise

    def _checkerboard_noise(self, shape: Tuple[int, int, int]) -> np.ndarray:
        """
        Tile a checkerboard pattern across the frame.
        This exploits the checkerboard artifact known to appear in transposed convolutions
        used by many detector/segmentation networks, causing systematic prediction errors.
        """
        h, w, c = shape
        tile_h = int(np.ceil(h / self._checker.shape[0]))
        tile_w = int(np.ceil(w / self._checker.shape[1]))
        tiled = np.tile(self._checker, (tile_h, tile_w))[:h, :w]
        return np.stack([tiled * self.epsilon] * c, axis=2)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_checkerboard(block: int) -> np.ndarray:
        """Build a single-period checkerboard of ±1 values."""
        row = np.array([1 if (i // block) % 2 == 0 else -1 for i in range(block * 2)])
        col = np.array([1 if (j // block) % 2 == 0 else -1 for j in range(block * 2)])
        return np.outer(row, col).astype(np.float32)

    @staticmethod
    def _freq_mask(h: int, w: int) -> np.ndarray:
        """
        Ring mask in DCT coefficient space targeting 15%–55% of the spatial frequency range.
        These are invisible to the human visual system but heavily used by CNN filters.
        """
        cy, cx = h // 2, w // 2
        y, x = np.ogrid[:h, :w]
        d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        max_d = np.sqrt(cy ** 2 + cx ** 2)
        mask = np.zeros((h, w), dtype=np.float32)
        mask[(d > 0.15 * max_d) & (d < 0.55 * max_d)] = 1.0
        return mask

    # ------------------------------------------------------------------
    # Quality metrics (kept for API metadata)
    # ------------------------------------------------------------------

    def calculate_metrics(self, original: np.ndarray, noised: np.ndarray) -> dict:
        """Calculate PSNR and SSIM between original and noised frame."""
        mse = np.mean((original.astype(np.float64) - noised.astype(np.float64)) ** 2)
        psnr = float("inf") if mse == 0 else 20 * np.log10(255.0 / np.sqrt(mse))
        ssim = self._ssim(original, noised)
        return {"psnr": round(psnr, 2), "ssim": round(ssim, 4)}

    @staticmethod
    def _ssim(img1: np.ndarray, img2: np.ndarray) -> float:
        C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
        a = img1.astype(np.float64)
        b = img2.astype(np.float64)
        mu1 = cv2.GaussianBlur(a, (11, 11), 1.5)
        mu2 = cv2.GaussianBlur(b, (11, 11), 1.5)
        s1 = cv2.GaussianBlur(a ** 2, (11, 11), 1.5) - mu1 ** 2
        s2 = cv2.GaussianBlur(b ** 2, (11, 11), 1.5) - mu2 ** 2
        s12 = cv2.GaussianBlur(a * b, (11, 11), 1.5) - mu1 * mu2
        ssim_map = ((2 * mu1 * mu2 + C1) * (2 * s12 + C2)) / (
            (mu1 ** 2 + mu2 ** 2 + C1) * (s1 + s2 + C2)
        )
        return float(ssim_map.mean())
