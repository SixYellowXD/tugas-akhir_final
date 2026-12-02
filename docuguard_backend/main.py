from contextlib import asynccontextmanager
from pathlib import Path
import hashlib
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ml.inference import DocuGuardPredictor


BASE_DIR = Path(__file__).resolve().parent

WEIGHTS_PATH = (
    BASE_DIR
    / "models"
    / "phase2_best_auc_weights.pt"
)

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "application/octet-stream",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Memuat model DocuGuard...")

    app.state.predictor = DocuGuardPredictor(
        weights_path=WEIGHTS_PATH,
        threshold=0.420,  # model final seed 42 (naskah: Tabel 4)
    )

    print("Model DocuGuard berhasil dimuat.")

    yield

    app.state.predictor = None


app = FastAPI(
    title="DocuGuard API",
    version="1.0.0",
    description=(
        "API deteksi manipulasi citra dokumen "
        "menggunakan CNN Dual-Stream dan Noise Attention."
    ),
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "status": "online",
        "service": "DocuGuard API",
        "model_loaded": True,
    }


@app.get("/health")
async def health(request: Request):
    predictor = getattr(
        request.app.state,
        "predictor",
        None,
    )

    return {
        "status": "healthy",
        "model_loaded": predictor is not None,
        "device": (
            str(predictor.device)
            if predictor is not None
            else None
        ),
    }


@app.post("/analyze")
async def analyze_document(
    request: Request,
    file: UploadFile = File(...),
):
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=(
                "Format tidak didukung. "
                "Gunakan JPG, JPEG, atau PNG."
            ),
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="File gambar kosong.",
        )

    if len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Ukuran file maksimal 10 MB.",
        )

    predictor = getattr(
        request.app.state,
        "predictor",
        None,
    )

    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Model belum tersedia.",
        )

    try:
        result = predictor.predict(image_bytes)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        print(
            f"Kesalahan inferensi: "
            f"{type(error).__name__}: {error}"
        )

        raise HTTPException(
            status_code=500,
            detail="Terjadi kesalahan saat inferensi.",
        ) from error
        
    print(f"[analyze] {file.filename} | {len(image_bytes)/1024:.0f} KB | "
          f"md5={hashlib.md5(image_bytes).hexdigest()[:10]} | "
          f"mode={result.get('rectification_mode')} | forged={result.get('forged_probability')}%")
    
    return {
        "status": "success",
        "filename": file.filename,
        **result,
    }