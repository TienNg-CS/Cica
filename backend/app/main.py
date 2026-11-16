from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.catalog import get_catalog
from app.engine.models import QuizAnswers
from app.engine.profile import build_profile
from app.engine.routine import build_routine

app = FastAPI(title="Skincare Routine API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/products")
def list_products(category: str | None = None):
    """Danh sách sản phẩm (tạm thời, để kiểm tra kết nối database)."""
    try:
        products = db.get_products(category)
    except db.DatabaseNotConfigured as e:
        raise HTTPException(status_code=503, detail=str(e))
    return {"count": len(products), "products": products}


@app.post("/api/routine")
def make_routine(answers: QuizAnswers):
    """Nhận đáp án quiz, trả về routine sáng/tối."""
    try:
        products, source = get_catalog()
    except Exception as e:  # lỗi kết nối database
        raise HTTPException(status_code=502, detail=f"Không đọc được dữ liệu sản phẩm: {e}")
    return build_routine(build_profile(answers), products, source)
