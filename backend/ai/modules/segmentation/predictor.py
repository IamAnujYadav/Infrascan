"""U-Net crack segmentation (trained on Crack500)."""
from pathlib import Path

import cv2
import numpy as np
from tensorflow import keras

from ai import config
from ai.core.base import BaseModule
from ai.core.schemas import SegmentationResult
from ai.modules.segmentation import postprocess


def _tile_starts(size, tile, step):
    """Start positions of overlapping tiles that cover the whole length."""
    if size <= tile:
        return [0]
    starts = list(range(0, size - tile + 1, step))
    if starts[-1] + tile < size:
        starts.append(size - tile)
    return starts


class CrackSegmenter(BaseModule):
    name = "segmentation"
    version = config.SEGMENTER_VERSION
    weights_path = config.SEGMENTER_PATH

    def _load(self):
        self.model = keras.models.load_model(self.weights_path, compile=False)
        shape = self.model.input_shape[1:3]               # (height, width), None = any size
        self.fixed_size = None if (shape[0] is None or shape[1] is None) else (int(shape[0]), int(shape[1]))
        self.input_size = self.fixed_size or (config.SEGMENTER_TILE, config.SEGMENTER_TILE)

    def _scale(self, image_rgb):
        """float32 copy of the image, scaled exactly like in training."""
        x = image_rgb.astype("float32")
        if config.SEGMENTER_USE_PREPROCESS:
            x = keras.applications.resnet50.preprocess_input(x)
        elif config.SEGMENTER_DIV_255:
            x = x / 255.0
        return x

    def _predict_patch(self, patch):
        """U-Net on one tile. Edge tiles are padded (to the model size, or to a multiple of 32)."""
        ph, pw = patch.shape[:2]
        if self.fixed_size is not None:
            pad_h, pad_w = self.fixed_size[0] - ph, self.fixed_size[1] - pw
        else:
            pad_h, pad_w = (-ph) % 32, (-pw) % 32
        if pad_h or pad_w:
            mode = "reflect" if (pad_h < ph and pad_w < pw) else "edge"
            patch = np.pad(patch, ((0, pad_h), (0, pad_w), (0, 0)), mode=mode)
        out = self.model(patch[None], training=False).numpy()[0]
        prob = out[..., 0] if out.ndim == 3 else out
        return prob[:ph, :pw]

    def probability_map(self, image_rgb):
        """Crack probability for every pixel of the ORIGINAL image (values 0 to 1).
        CHANGED: the image is no longer squeezed into one small square. It is cut into
        overlapping tiles at (nearly) native resolution, so thin cracks are not lost."""
        h, w = image_rgb.shape[:2]

        scale = min(1.0, config.SEGMENTER_MAX_SIDE / max(h, w))      # speed limit for CPU servers
        if scale < 1.0:
            image_rgb = cv2.resize(image_rgb, (max(1, int(w * scale)), max(1, int(h * scale))),
                                   interpolation=cv2.INTER_AREA)
        sh, sw = image_rgb.shape[:2]
        x = self._scale(image_rgb)

        tile_h, tile_w = self.fixed_size or (config.SEGMENTER_TILE, config.SEGMENTER_TILE)
        step_h = max(1, tile_h - config.SEGMENTER_TILE_OVERLAP)
        step_w = max(1, tile_w - config.SEGMENTER_TILE_OVERLAP)

        prob = np.zeros((sh, sw), np.float32)
        count = np.zeros((sh, sw), np.float32)
        for y0 in _tile_starts(sh, tile_h, step_h):
            for x0 in _tile_starts(sw, tile_w, step_w):
                y1, x1 = min(y0 + tile_h, sh), min(x0 + tile_w, sw)
                prob[y0:y1, x0:x1] += self._predict_patch(x[y0:y1, x0:x1])
                count[y0:y1, x0:x1] += 1
        prob /= np.maximum(count, 1)

        if (sh, sw) != (h, w):
            prob = cv2.resize(prob, (w, h), interpolation=cv2.INTER_LINEAR)
        return prob

    def predict(self, image_rgb, mask_path=None, overlay_path=None):
        """Returns (SegmentationResult, mask).
        mask is a uint8 array (0 / 1) with the same size as the image.
        The geometry module (Stage 6) uses this mask to measure the crack."""
        self.ensure_loaded()

        prob = self.probability_map(image_rgb)
        binary = (prob >= config.SEGMENTER_THRESHOLD).astype(np.uint8)
        mask = postprocess.clean_mask(binary)          # remove tiny noise
        mask = postprocess.keep_crack_like(mask)       # remove thick blobs

        saved_mask = saved_overlay = None
        if mask_path is not None:
            Path(mask_path).parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(mask_path), mask * 255)
            saved_mask = str(mask_path)
        if overlay_path is not None:
            Path(overlay_path).parent.mkdir(parents=True, exist_ok=True)
            overlay = postprocess.draw_overlay(image_rgb, mask)
            cv2.imwrite(str(overlay_path), cv2.cvtColor(overlay, cv2.COLOR_RGB2BGR))
            saved_overlay = str(overlay_path)

        result = SegmentationResult(
            crack_area_percent=round(float(mask.mean() * 100), 2),
            mask_path=saved_mask,
            overlay_path=saved_overlay,
            model_version=self.version,
        )
        return result, mask