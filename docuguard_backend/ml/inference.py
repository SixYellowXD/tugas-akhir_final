from pathlib import Path
from typing import Any

import torch

from ml.model import DualStreamNoiseAttentionModelV4
from ml.preprocessing import preprocess_image_bytes


DEFAULT_THRESHOLD = 0.420

# Model dilatih pada dokumen yang sudah diluruskan dan memenuhi bingkai. Jika sudut dokumen
# tidak terdeteksi, input berbeda jauh dari data latih sehingga prediksi tidak dapat dipercaya.
REQUIRE_RECTIFICATION = True


class DocuGuardPredictor:
    def __init__(
        self,
        weights_path: Path,
        threshold: float = DEFAULT_THRESHOLD,
    ) -> None:
        self.weights_path = Path(weights_path)
        self.threshold = threshold

        self.device = torch.device(
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        self.model = self._load_model()

    def _load_model(self):
        if not self.weights_path.exists():
            raise FileNotFoundError(
                f"Bobot tidak ditemukan: "
                f"{self.weights_path}"
            )

        model = DualStreamNoiseAttentionModelV4(
            num_classes=2,
            pretrained=False,
        ).to(self.device)

        state_dict = torch.load(
            self.weights_path,
            map_location=self.device,
            weights_only=True,
        )

        load_result = model.load_state_dict(
            state_dict,
            strict=True,
        )

        if load_result.missing_keys:
            raise RuntimeError(
                "Missing keys: "
                f"{load_result.missing_keys}"
            )

        if load_result.unexpected_keys:
            raise RuntimeError(
                "Unexpected keys: "
                f"{load_result.unexpected_keys}"
            )

        model.eval()

        return model

    @torch.inference_mode()
    def predict(
        self,
        image_bytes: bytes,
    ) -> dict[str, Any]:
        visual_tensor, residual_tensor, rectification_applied, rectification_mode = (
            preprocess_image_bytes(image_bytes)
        )

        if REQUIRE_RECTIFICATION and not rectification_applied:
            raise ValueError(
                "Dokumen tidak terdeteksi. Foto ulang dengan dokumen memenuhi "
                "sebagian besar bingkai, di atas latar yang kontras, dan tanpa "
                "jari menutupi sudut dokumen."
            )

        visual_tensor = visual_tensor.to(
            self.device
        )

        residual_tensor = residual_tensor.to(
            self.device
        )

        model_output = self.model(
            visual_tensor,
            residual_tensor,
        )

        if isinstance(model_output, tuple):
            logits = model_output[0]
            attention_map = model_output[1]
        else:
            logits = model_output
            attention_map = None

        probabilities = torch.softmax(
            logits,
            dim=1,
        )[0]

        authentic_probability = float(
            probabilities[0].cpu().item()
        )

        forged_probability = float(
            probabilities[1].cpu().item()
        )

        is_forged = (
            forged_probability >= self.threshold
        )

        prediction = (
            "Dokumen Palsu"
            if is_forged
            else "Dokumen Asli"
        )

        confidence_score = (
            forged_probability
            if is_forged
            else authentic_probability
        )

        result = {
            "prediction": prediction,
            "class_name": (
                "forged"
                if is_forged
                else "authentic"
            ),
            "authentic_probability": round(
                authentic_probability * 100,
                2,
            ),
            "forged_probability": round(
                forged_probability * 100,
                2,
            ),
            "confidence_score": round(
                confidence_score * 100,
                2,
            ),
            "threshold": round(
                self.threshold * 100,
                2,
            ),
            "device": str(self.device),
            "document_rectified": rectification_applied,
            "rectification_mode": rectification_mode,
        }

        if attention_map is not None:
            result["attention_shape"] = list(
                attention_map.shape
            )

        return result