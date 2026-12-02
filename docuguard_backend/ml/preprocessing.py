import cv2
import numpy as np
import torch

from ml.srm import apply_srm_residual_v4


IMAGE_SIZE = 384

IMAGENET_MEAN = np.array(
    [0.485, 0.456, 0.406],
    dtype=np.float32,
)

IMAGENET_STD = np.array(
    [0.229, 0.224, 0.225],
    dtype=np.float32,
)


# ---------------------------------------------------------------------------
# Deteksi & rectification dokumen
#
# Model dilatih pada citra MIDV-2020 yang sudah diluruskan (perspective
# warp) memakai anotasi resmi `doc_quad` (lihat Tahap 8-9 pada notebook
# training). Anotasi semacam ini tidak tersedia untuk foto bebas yang
# diunggah lewat aplikasi, sehingga di sini kuadrilateral dokumen
# dideteksi otomatis dari kontur citra.
#
# `order_quad_points` dan `warp_document_with_quad` sengaja dibuat identik
# (interpolasi INTER_CUBIC, border REPLICATE) dengan versi training agar
# distribusi citra hasil rectification tetap konsisten dengan data yang
# dipakai model saat belajar.
# ---------------------------------------------------------------------------

MIN_DOCUMENT_AREA_RATIO = 0.20  # dokumen harus menutupi >=20% area foto
MIN_RECTIFIED_SIDE = 64


def order_quad_points(points: np.ndarray) -> np.ndarray:
    points = np.asarray(points, dtype=np.float32).reshape(4, 2)
    ordered = np.zeros((4, 2), dtype=np.float32)

    sums = points.sum(axis=1)
    diffs = np.diff(points, axis=1).reshape(-1)

    ordered[0] = points[np.argmin(sums)]   # top-left
    ordered[2] = points[np.argmax(sums)]   # bottom-right
    ordered[1] = points[np.argmin(diffs)]  # top-right
    ordered[3] = points[np.argmax(diffs)]  # bottom-left
    return ordered


def warp_document_with_quad(
    image_rgb: np.ndarray,
    quad: np.ndarray,
    min_side: int = MIN_RECTIFIED_SIDE,
) -> np.ndarray:
    tl, tr, br, bl = order_quad_points(quad)

    width_top = np.linalg.norm(tr - tl)
    width_bottom = np.linalg.norm(br - bl)
    height_left = np.linalg.norm(bl - tl)
    height_right = np.linalg.norm(br - tr)

    out_w = max(min_side, int(round(max(width_top, width_bottom))))
    out_h = max(min_side, int(round(max(height_left, height_right))))

    destination = np.array(
        [
            [0, 0],
            [out_w - 1, 0],
            [out_w - 1, out_h - 1],
            [0, out_h - 1],
        ],
        dtype=np.float32,
    )

    transform = cv2.getPerspectiveTransform(
        order_quad_points(quad),
        destination,
    )

    return cv2.warpPerspective(
        image_rgb,
        transform,
        (out_w, out_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _auto_canny_thresholds(gray: np.ndarray, sigma: float = 0.33):
    """
    Ambang Canny adaptif berdasarkan median intensitas foto, alih-alih
    ambang tetap (50, 150). Foto dengan flash/kontras tinggi dan foto
    dengan pencahayaan redup punya rentang intensitas yang jauh
    berbeda, sehingga ambang tetap sering gagal di salah satu kondisi.
    """
    median = float(np.median(gray))
    lower = int(max(0, (1.0 - sigma) * median))
    upper = int(min(255, (1.0 + sigma) * median))
    return lower, upper


MAX_DOCUMENT_AREA_RATIO = 0.90  # kuadrilateral yang hampir menutupi seluruh foto = deteksi gagal
BORDER_MARGIN_RATIO = 0.02       # sudut yang menempel di tepi foto dianggap bukan sudut dokumen


def _quad_is_plausible(quad, pad: int, width: int, height: int) -> bool:
    """Tolak kuadrilateral yang sebenarnya adalah bingkai foto, bukan dokumen."""
    corners = quad - np.array([pad, pad], dtype=np.float32)
    area = cv2.contourArea(order_quad_points(corners))
    if area > MAX_DOCUMENT_AREA_RATIO * width * height:
        return False
    margin = BORDER_MARGIN_RATIO * max(width, height)
    near_border = sum(
        x <= margin or y <= margin or x >= width - 1 - margin or y >= height - 1 - margin
        for x, y in corners
    )
    return near_border < 3


def _largest_quad_from_mask(mask: np.ndarray, min_area: float, pad: int = 0, width: int = 0, height: int = 0):
    """
    Mencari kuadrilateral terbesar dari sebuah mask tepi/biner.

    Kalau kontur tidak membentuk 4 titik yang rapi (misalnya karena
    sebagian tepi terputus akibat silau), fallback ke rotated bounding
    box (`minAreaRect`) dari kontur tersebut sebagai perkiraan
    kuadrilateral, alih-alih langsung menyerah.
    """
    contours, _ = cv2.findContours(
        mask,
        cv2.RETR_LIST,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    contours = sorted(
        contours,
        key=cv2.contourArea,
        reverse=True,
    )[:10]

    best_quad = None
    best_area = 0.0

    for contour in contours:
        area = cv2.contourArea(contour)
        if area < min_area:
            continue

        perimeter = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)

        if len(approx) == 4 and cv2.isContourConvex(approx):
            quad = approx.reshape(4, 2).astype(np.float32)
        else:
            rect = cv2.minAreaRect(contour)
            quad = cv2.boxPoints(rect).astype(np.float32)

        if width and height and not _quad_is_plausible(quad, pad, width, height):
            continue

        if area > best_area:
            best_area = area
            best_quad = quad

    return best_quad


def detect_document_quad(image_rgb: np.ndarray):
    """
    Mencari kuadrilateral dokumen terbesar pada foto lewat deteksi tepi
    dan kontur. Mengembalikan array (4, 2) jika ditemukan dengan cukup
    yakin, atau None jika tidak.

    Tiga penyesuaian dibanding versi awal, berdasarkan kasus nyata yang
    gagal terdeteksi:
    1. Foto diberi padding warna solid sebelum deteksi tepi, supaya
       dokumen yang nyaris memenuhi seluruh frame (tepi mepet ke batas
       foto) tetap punya kontras yang jelas di semua sisi.
    2. Ambang Canny dihitung otomatis dari median intensitas foto
       (bukan ambang tetap), supaya lebih tahan terhadap foto dengan
       flash/silau maupun foto redup.
    3. Kalau deteksi tepi (Canny) tidak berhasil, dicoba ulang dengan
       thresholding Otsu sebagai metode cadangan, karena kelemahan
       keduanya berbeda (Canny rentan pada tepi yang terputus akibat
       silau, threshold rentan pada pencahayaan yang tidak rata).
    """
    height, width = image_rgb.shape[:2]

    pad = max(20, int(0.05 * max(height, width)))
    padded = cv2.copyMakeBorder(
        image_rgb,
        pad,
        pad,
        pad,
        pad,
        borderType=cv2.BORDER_CONSTANT,
        value=(128, 128, 128),
    )

    padded_area = float(padded.shape[0] * padded.shape[1])
    min_area = MIN_DOCUMENT_AREA_RATIO * padded_area

    gray = cv2.cvtColor(padded, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    lower, upper = _auto_canny_thresholds(blurred)
    edge_canny = cv2.Canny(blurred, lower, upper)
    edge_canny = cv2.morphologyEx(
        edge_canny,
        cv2.MORPH_CLOSE,
        np.ones((7, 7), np.uint8),
        iterations=2,
    )

    quad = _largest_quad_from_mask(edge_canny, min_area, pad, width, height)

    if quad is None:
        _, edge_thresh = cv2.threshold(
            blurred,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU,
        )
        edge_thresh = cv2.morphologyEx(
            edge_thresh,
            cv2.MORPH_CLOSE,
            np.ones((7, 7), np.uint8),
            iterations=2,
        )
        quad = _largest_quad_from_mask(edge_thresh, min_area, pad, width, height)

    if quad is None:
        return None

    # Kembalikan koordinat ke sistem citra asli (sebelum padding).
    quad = quad - np.array([pad, pad], dtype=np.float32)
    return quad


# Citra yang sudah berupa dokumen terpotong rapi (mis. hasil CamScanner) tidak punya latar,
# sehingga tepi dokumen = tepi gambar dan tidak terdeteksi sebagai kuadrilateral di dalam foto.
# Citra seperti itu diterima apa adanya bila rasio sisinya sesuai dokumen identitas:
# kartu ID-1/KTP 85,6 x 54 mm (1,59) dan halaman data paspor 125 x 88 mm (1,42).
CROPPED_DOCUMENT_ASPECT_RANGE = (1.38, 1.70)


def looks_like_cropped_document(image_rgb: np.ndarray) -> bool:
    height, width = image_rgb.shape[:2]
    if min(height, width) < MIN_RECTIFIED_SIDE:
        return False
    aspect = max(height, width) / min(height, width)
    low, high = CROPPED_DOCUMENT_ASPECT_RANGE
    return low <= aspect <= high


def rectify_document(image_rgb: np.ndarray):

    """
    Mengembalikan (citra_hasil, rectification_applied, mode).
    mode: "detected" (sudut dokumen ditemukan dan diluruskan), "full_frame"
    (citra sudah berupa dokumen terpotong rapi), atau alasan kegagalan.

    Jika kuadrilateral dokumen tidak terdeteksi dengan yakin, atau hasil
    warp terlalu kecil, fungsi ini fallback ke citra asli apa adanya
    (rectification_applied=False) alih-alih memaksakan hasil yang keliru.
    """
    quad = detect_document_quad(image_rgb)

    if quad is None:
        if looks_like_cropped_document(image_rgb):
            return image_rgb, True, "full_frame"
        return image_rgb, False, "not_detected"

    height, width = image_rgb.shape[:2]
    quad[:, 0] = np.clip(quad[:, 0], 0, width - 1)
    quad[:, 1] = np.clip(quad[:, 1], 0, height - 1)

    try:
        rectified = warp_document_with_quad(image_rgb, quad)
    except cv2.error:
        return image_rgb, False, "warp_failed"

    if min(rectified.shape[:2]) < MIN_RECTIFIED_SIDE:
        return image_rgb, False, "too_small"

    return rectified, True, "detected"


def letterbox_white(
    image_rgb: np.ndarray,
    target_size: int = IMAGE_SIZE,
) -> np.ndarray:
    height, width = image_rgb.shape[:2]

    if height <= 0 or width <= 0:
        raise ValueError("Ukuran gambar tidak valid.")

    scale = min(
        target_size / width,
        target_size / height,
    )

    new_width = max(
        1,
        int(round(width * scale)),
    )

    new_height = max(
        1,
        int(round(height * scale)),
    )

    interpolation = (
        cv2.INTER_AREA
        if scale < 1
        else cv2.INTER_LINEAR
    )

    resized = cv2.resize(
        image_rgb,
        (new_width, new_height),
        interpolation=interpolation,
    )

    canvas = np.full(
        (target_size, target_size, 3),
        255,
        dtype=np.uint8,
    )

    x_offset = (target_size - new_width) // 2
    y_offset = (target_size - new_height) // 2

    canvas[
        y_offset:y_offset + new_height,
        x_offset:x_offset + new_width,
    ] = resized

    return canvas


def decode_image_bytes(
    image_bytes: bytes,
) -> np.ndarray:
    if not image_bytes:
        raise ValueError("File gambar kosong.")

    encoded_array = np.frombuffer(
        image_bytes,
        dtype=np.uint8,
    )

    image_bgr = cv2.imdecode(
        encoded_array,
        cv2.IMREAD_COLOR,
    )

    if image_bgr is None:
        raise ValueError(
            "File tidak dapat dibaca sebagai gambar."
        )

    image_rgb = cv2.cvtColor(
        image_bgr,
        cv2.COLOR_BGR2RGB,
    )

    return image_rgb


def preprocess_image(
    image_rgb: np.ndarray,
):
    rectified_rgb, rectification_applied, rectification_mode = rectify_document(
        image_rgb
    )

    processed_rgb = letterbox_white(
        rectified_rgb,
        target_size=IMAGE_SIZE,
    )

    residual_array = apply_srm_residual_v4(
        processed_rgb
    )

    visual_array = (
        processed_rgb.astype(np.float32) / 255.0
    )

    visual_array = (
        visual_array - IMAGENET_MEAN
    ) / IMAGENET_STD

    visual_array = np.transpose(
        visual_array,
        (2, 0, 1),
    )

    visual_tensor = torch.from_numpy(
        visual_array
    ).float().unsqueeze(0)

    residual_tensor = torch.from_numpy(
        residual_array
    ).float().unsqueeze(0)

    return visual_tensor, residual_tensor, rectification_applied, rectification_mode


def preprocess_image_bytes(
    image_bytes: bytes,
):
    image_rgb = decode_image_bytes(image_bytes)

    return preprocess_image(image_rgb)