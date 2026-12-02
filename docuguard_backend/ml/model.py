import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as models

class ResNet50FeatureExtractorV4(nn.Module):
    def __init__(self, pretrained: bool = True):
        super().__init__()

        weights = (
            models.ResNet50_Weights.DEFAULT
            if pretrained
            else None
        )
        base = models.resnet50(weights=weights)

        self.stem = nn.Sequential(
            base.conv1,
            base.bn1,
            base.relu,
            base.maxpool,
        )
        self.layer1 = base.layer1
        self.layer2 = base.layer2
        self.layer3 = base.layer3
        self.layer4 = base.layer4

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.stem(x)
        x = self.layer1(x)
        x = self.layer2(x)
        x = self.layer3(x)
        x = self.layer4(x)
        return x


class ForensicGuidedNoiseAttentionV4(nn.Module):
    def __init__(
        self,
        forensic_channels: int,
        fused_channels: int,
    ):
        super().__init__()

        hidden_channels = max(forensic_channels // 8, 64)
        self.attention_generator = nn.Sequential(
            nn.Conv2d(
                forensic_channels,
                hidden_channels,
                kernel_size=1,
                bias=False,
            ),
            nn.BatchNorm2d(hidden_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(hidden_channels, 1, kernel_size=1),
            nn.Sigmoid(),
        )

        self.fused_projection = nn.Sequential(
            nn.Conv2d(
                fused_channels,
                1024,
                kernel_size=1,
                bias=False,
            ),
            nn.BatchNorm2d(1024),
            nn.ReLU(inplace=True),
        )

    def forward(
        self,
        fused_features: torch.Tensor,
        forensic_features: torch.Tensor,
    ):
        attention_map = self.attention_generator(forensic_features)

        if attention_map.shape[-2:] != fused_features.shape[-2:]:
            attention_map = F.interpolate(
                attention_map,
                size=fused_features.shape[-2:],
                mode="bilinear",
                align_corners=False,
            )

        fused_features = self.fused_projection(fused_features)
        weighted_features = fused_features * (1.0 + attention_map)
        return weighted_features, attention_map


class DualStreamNoiseAttentionModelV4(nn.Module):
    _architecture_version_value = None

    @property
    def ARCHITECTURE_VERSION(self):
        if self._architecture_version_value is None:
            if 'CFG' in globals():
                self._architecture_version_value = globals()['CFG'].architecture_version
            else:
                self._architecture_version_value = "unknown_architecture_version_fallback"
        return self._architecture_version_value

    def __init__(
        self,
        num_classes: int = 2,
        pretrained: bool = True,
    ):
        super().__init__()

        self.visual_stream = ResNet50FeatureExtractorV4(pretrained)
        self.forensic_stream = ResNet50FeatureExtractorV4(pretrained)

        self.noise_attention = ForensicGuidedNoiseAttentionV4(
            forensic_channels=2048,
            fused_channels=4096,
        )

        self.classifier = nn.Sequential(
            nn.AdaptiveAvgPool2d((1, 1)),
            nn.Flatten(),
            nn.Linear(1024, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(inplace=True),
            nn.Dropout(0.35),
            nn.Linear(256, 64),
            nn.ReLU(inplace=True),
            nn.Dropout(0.20),
            nn.Linear(64, num_classes),
        )

        self.backbone_stage = "frozen"

    def freeze_all_backbones(self) -> None:
        for stream in [self.visual_stream, self.forensic_stream]:
            for parameter in stream.parameters():
                parameter.requires_grad = False
        self.backbone_stage = "frozen"

    def unfreeze_layer4(self) -> None:
        self.freeze_all_backbones()
        for stream in [self.visual_stream, self.forensic_stream]:
            for parameter in stream.layer4.parameters():
                parameter.requires_grad = True
        self.backbone_stage = "layer4"

    def freeze_backbone_batchnorm(self) -> None:
        for stream in [self.visual_stream, self.forensic_stream]:
            for module in stream.modules():
                if isinstance(module, nn.BatchNorm2d):
                    module.eval()

    def train(self, mode: bool = True):
        super().train(mode)
        if mode:
            self.freeze_backbone_batchnorm()
        return self

    def forward(
        self,
        image: torch.Tensor,
        residual: torch.Tensor,
    ):
        visual_features = self.visual_stream(image)
        forensic_features = self.forensic_stream(residual)

        fused_features = torch.cat(
            [visual_features, forensic_features],
            dim=1,
        )

        weighted_features, attention_map = self.noise_attention(
            fused_features,
            forensic_features,
        )
        logits = self.classifier(weighted_features)
        return logits, attention_map