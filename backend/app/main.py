from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import db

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
