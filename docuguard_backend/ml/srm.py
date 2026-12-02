import cv2
import numpy as np


SRM_KERNELS = np.array(
    [
        [
            [0, 0, 0],
            [0, 1, -1],
            [0, 0, 0],
        ],
        [
            [0, 0, 0],
            [0, 1, 0],
            [0, -1, 0],
        ],
        [
            [0, -1, 0],
            [-1, 4, -1],
            [0, -1, 0],
        ],
    ],
    dtype=np.float32,
)


def apply_srm_residual_v4(
    image_rgb: np.ndarray,
) -> np.ndarray:
    gray = cv2.cvtColor(
        image_rgb,
        cv2.COLOR_RGB2GRAY,
    ).astype(np.float32)

    residual_channels = []

    for kernel in SRM_KERNELS:
        residual = cv2.filter2D(
            gray,
            ddepth=cv2.CV_32F,
            kernel=kernel,
            borderType=cv2.BORDER_REFLECT101,
        )

        residual = np.clip(
            residual,
            -20.0,
            20.0,
        )

        residual = residual / 20.0
        residual_channels.append(residual)

    residual_array = np.stack(
        residual_channels,
        axis=0,
    )

    return residual_array.astype(np.float32)