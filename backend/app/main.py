import hmac
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import account, ai, ai_chats, auth, avatars, catalog, ingredients, label_reads, labels, mailer, repository, user_products
from .config import settings
from .i18n import LanguageMiddleware, T, get_lang
from .db import UserRow, UserStateRow, get_session
from .label_reader import LabelReadError, read_label
from .models import (
    MAX_AVOID_INGREDIENTS,
    USER_PRODUCT_PREFIX,
    ActiveClass,
    AllergenGroup,
    Concern,
    SkinType,
    Category,
    Detected,
    FrameCreated,
    Product,
    ProductOut,
    ProductPage,
    Profile,
    RoutineFrame,
    ScoreRequest,
    ScoreResult,
    PreviewIn,
    StoredFrame,
    UserProductIn,
    UserState,
)
from .scoring import UnknownProductsError, analyze, score
from .scoring.allergens import Avoid
from .scoring.scorer import grade


def to_out(product: Product, custom: bool = False) -> ProductOut:
    a = analyze(product)
    flags = [
        name
        for name, present in (
            ("fragrance", a.fragrance),
            ("drying_alcohol", a.drying_alcohol),
            ("essential_oil", bool(a.essential_oils)),
            ("comedogenic", bool(a.comedogenic)),
            ("harsh_surfactant", bool(a.harsh_surfactants)),
        )
        if present
    ]
    return ProductOut(
        **{**product.model_dump(), "name": repository.localized_name(product), "size": repository.localized_size(product)},
        active_classes=sorted(a.active_classes, key=lambda c: c.value),
        flags=flags,
        custom=custom,
    )


log = logging.getLogger(__name__)


def _is_user_product(product_id: str) -> bool:
    return product_id.startswith(USER_PRODUCT_PREFIX)


def _lookup(session: Session, user: UserRow | None, ids: list[str]) -> dict[str, Product]:
    """Catalog products, plus the signed-in person's own products. Nobody else's are ever found."""
    found = repository.get_products(session, [i for i in ids if not _is_user_product(i)])
    own = [i for i in ids if _is_user_product(i)]
    if user is not None and own:
        found.update(user_products.get_for(session, user.id, own))
    return found


def _warm_catalog_cache() -> None:
    """Analyse every product once in the background, so the first products page is fast too."""
    from .db import SessionLocal

    try:
        with SessionLocal() as session:
            catalog.facets(session)
            from .ai.active_learning import hydrate_ml_artifacts_from_db

            hydrate_ml_artifacts_from_db(session)
    except Exception:  # noqa: BLE001 - e.g. tables not migrated yet; requests will just warm it later
        logging.getLogger(__name__).info("Catalog cache not warmed", exc_info=True)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    threading.Thread(target=_warm_catalog_cache, name="warm-catalog", daemon=True).start()
    yield


app = FastAPI(title="Skincare Routine API", version="0.1.0", lifespan=_lifespan)
app.add_middleware(LanguageMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/meta")
def meta() -> dict:
    """Enum values with Vietnamese labels, the fixed disclaimer, and which optional features are on."""
    from .scoring.scorer import TEXTURE_FIT_WEATHER

    return {
        **labels.meta(),
        "label_reader_enabled": bool(settings.openrouter_api_key),
        # The scorer's own table, so the product list marks textures exactly as they are scored.
        "texture_fit_weather": {w.value: {t.value: d for t, d in table.items()} for w, table in TEXTURE_FIT_WEATHER.items()},
    }


@app.get("/products", response_model=ProductPage)
def products(
    q: str | None = Query(default=None, max_length=100),
    category: list[Category] = Query(default=[], description="Một hoặc nhiều loại sản phẩm"),
    brand: list[str] = Query(default=[], description="Một hoặc nhiều thương hiệu"),
    skin_type: SkinType | None = Query(default=None, description="Hợp với loại da này"),
    concern: list[Concern] = Query(default=[], description="Có hoạt chất cho từng mối lo"),
    active: list[ActiveClass] = Query(default=[], description="Có tất cả các hoạt chất này"),
    exclude: list[catalog.Flag] = Query(default=[], description="Không chứa: fragrance, drying_alcohol, ..."),
    allergen: list[AllergenGroup] = Query(default=[], description="Không chứa các nhóm chất gây dị ứng này"),
    avoid_active: list[ActiveClass] = Query(default=[], description="Không chứa các hoạt chất này"),
    avoid_ingredient: list[str] = Query(default=[], max_length=MAX_AVOID_INGREDIENTS, description="Không chứa các thành phần (INCI) này"),
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    sort: catalog.Sort = "name",
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> ProductPage:
    filters = catalog.Filters(
        q=q, categories=category, brands=brand, skin_type=skin_type, concerns=concern, actives=active,
        exclude=list(exclude), min_price=min_price, max_price=max_price, sort=sort,
        avoid=Avoid.build(allergen, avoid_active, [n[:80] for n in avoid_ingredient]),
    )
    items, total = catalog.search(session, filters, limit=limit, offset=offset)
    return ProductPage(items=[to_out(p) for p in items], total=total)


class ProductsForRequest(BaseModel):
    profile: Profile


@app.post("/products/for-me", response_model=catalog.RankedProductPage)
def products_for_me(
    request: ProductsForRequest,
    q: str | None = Query(default=None, max_length=100),
    category: list[Category] = Query(default=[], description="Một hoặc nhiều loại sản phẩm"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> catalog.RankedProductPage:
    """Catalog search for the routine builder: products that suit this skin profile come first,
    each with its skin-fit score (0-100) and the main reasons for it."""
    filters = catalog.Filters(q=q, categories=category)
    page, total = catalog.search_for(session, filters, request.profile, limit=limit, offset=offset)
    items = [
        catalog.RankedProduct(
            **to_out(p).model_dump(), fit=fit, fit_grade=grade(fit),
            fit_notes=[catalog.FitNote(delta=d, text=text) for d, text in notes],
        )
        for p, fit, notes in page
    ]
    return catalog.RankedProductPage(items=items, total=total)


@app.get("/products/facets", response_model=catalog.Facets)
def product_facets(session: Session = Depends(get_session)) -> catalog.Facets:
    """Options and counts for the catalog filter panel."""
    return catalog.facets(session)


@app.get("/products/{product_id}/ingredients", response_model=ingredients.ProductDetail)
def product_ingredients(
    product_id: str,
    allergen: list[AllergenGroup] = Query(default=[], description="Không chứa các nhóm chất gây dị ứng này"),
    avoid_active: list[ActiveClass] = Query(default=[], description="Không chứa các hoạt chất này"),
    avoid_ingredient: list[str] = Query(default=[], max_length=MAX_AVOID_INGREDIENTS, description="Không chứa các thành phần (INCI) này"),
    user: UserRow | None = Depends(auth.optional_user),
    session: Session = Depends(get_session),
) -> ingredients.ProductDetail:
    """The product plus a plain-language note for every INCI ingredient.

    Pass the person's allergies to have matching ingredients marked. A product the
    signed-in person added themselves is found too, for them only."""
    found = _lookup(session, user, [product_id])
    if product_id not in found:
        raise HTTPException(status_code=404, detail=T("Không tìm thấy sản phẩm", "Product not found"))
    avoid = Avoid.build(allergen, avoid_active, [n[:80] for n in avoid_ingredient])
    return ingredients.explain(to_out(found[product_id], custom=_is_user_product(product_id)), avoid)


@app.get("/products/{product_id}", response_model=ProductOut)
def product(product_id: str, session: Session = Depends(get_session)) -> ProductOut:
    found = repository.get_products(session, [product_id])
    if product_id not in found:
        raise HTTPException(status_code=404, detail=T("Không tìm thấy sản phẩm", "Product not found"))
    return to_out(found[product_id])


@app.post("/score", response_model=ScoreResult)
def score_routine(
    request: ScoreRequest,
    user: UserRow | None = Depends(auth.optional_user),
    session: Session = Depends(get_session),
) -> ScoreResult:
    ids = list(dict.fromkeys(request.routine.am + request.routine.pm))
    catalog = _lookup(session, user, ids)
    try:
        return score(request.profile, request.routine, catalog)
    except UnknownProductsError as exc:
        raise HTTPException(
            status_code=422, detail={"message": T("Có sản phẩm không tồn tại", "Some products do not exist"), "unknown_ids": exc.ids}
        ) from exc


@app.post("/frames", response_model=FrameCreated, status_code=201)
def create_frame(frame: RoutineFrame, session: Session = Depends(get_session)) -> FrameCreated:
    """Entry point for the external RAG service: store a routine frame for the builder."""
    frame_id = repository.create_frame(session, frame)
    return FrameCreated(id=frame_id, builder_path=f"/builder?frame={frame_id}")


# ---------------------------------------------------------------- accounts


@app.post("/auth/register", response_model=auth.RegisterPendingResponse, status_code=201)
def register(
    request: auth.RegisterRequest, background: BackgroundTasks, session: Session = Depends(get_session)
) -> auth.RegisterPendingResponse:
    user, code = auth.register(session, request)
    minutes = int(auth.VERIFY_CODE_TTL.total_seconds() // 60)
    background.add_task(mailer.send_register_verification, user.email, code, minutes, get_lang())
    return auth.RegisterPendingResponse(email=user.email, expires_in_minutes=minutes)


@app.post("/auth/verify-email", response_model=auth.AuthResponse)
def verify_email(
    request: auth.VerifyEmailRequest, http: Request, response: Response, session: Session = Depends(get_session)
) -> auth.AuthResponse:
    user = auth.verify_registration(session, request)
    token = auth.issue_token(session, user, http.headers.get("user-agent"))
    auth.set_session_cookie(response, token, http)
    return auth.AuthResponse(token=token, user=auth.to_out(user))


@app.post("/auth/resend-verification", status_code=202)
def resend_verification(
    request: auth.ResendVerificationRequest, background: BackgroundTasks, session: Session = Depends(get_session)
) -> dict:
    pending = auth.resend_registration_code(session, request.email)
    minutes = int(auth.VERIFY_CODE_TTL.total_seconds() // 60)
    if pending is not None:
        email, code = pending
        background.add_task(mailer.send_register_verification, email, code, minutes, get_lang())
    return {
        "message": T(
            "Nếu email này đang chờ xác minh, mã xác minh mới đã được gửi.",
            "If this email is awaiting verification, a new code has been sent.",
        ),
        "expires_in_minutes": minutes,
    }


@app.post("/auth/login", response_model=auth.AuthResponse)
def login(
    credentials: auth.Credentials, http: Request, response: Response, session: Session = Depends(get_session)
) -> auth.AuthResponse:
    user = auth.authenticate(session, credentials)
    token = auth.issue_token(session, user, http.headers.get("user-agent"))
    auth.set_session_cookie(response, token, http)
    return auth.AuthResponse(token=token, user=auth.to_out(user))


@app.post("/auth/logout", status_code=204)
def logout(token: str = Depends(auth.bearer_token), session: Session = Depends(get_session)) -> Response:
    auth.revoke_token(session, token)
    response = Response(status_code=204)
    auth.clear_session_cookie(response)
    return response


@app.get("/auth/me", response_model=auth.UserOut)
def me(user: UserRow = Depends(auth.current_user)) -> auth.UserOut:
    return auth.to_out(user)


@app.get("/auth/config")
def auth_config() -> dict:
    """Public sign-in options for the frontend."""
    return {"google_client_id": settings.google_client_id or None}


@app.post("/auth/google", response_model=auth.AuthResponse)
def google_login(
    request: auth.GoogleLoginRequest, http: Request, response: Response, session: Session = Depends(get_session)
) -> auth.AuthResponse:
    user = auth.google_login(session, request.credential)
    token = auth.issue_token(session, user, http.headers.get("user-agent"))
    auth.set_session_cookie(response, token, http)
    return auth.AuthResponse(token=token, user=auth.to_out(user))


@app.post("/auth/change-password/request-code", status_code=202)
def request_password_change_code(
    request: auth.RequestPasswordChangeCodeRequest,
    background: BackgroundTasks,
    user: UserRow = Depends(auth.current_user),
    session: Session = Depends(get_session),
) -> dict:
    code = auth.request_password_change_code(session, user, request)
    minutes = int(auth.VERIFY_CODE_TTL.total_seconds() // 60)
    background.add_task(mailer.send_password_change_code, user.email, code, minutes, get_lang())
    return {
        "message": T(
            "Mã xác minh đã được gửi tới email của bạn.",
            "A verification code has been sent to your email.",
        ),
        "expires_in_minutes": minutes,
    }


@app.post("/auth/change-password", status_code=204)
def change_password(
    request: auth.ChangePasswordRequest,
    background: BackgroundTasks,
    token: str = Depends(auth.bearer_token),
    user: UserRow = Depends(auth.current_user),
    session: Session = Depends(get_session),
) -> Response:
    auth.change_password(session, user, request, keep_token=token)
    if account.get_preferences(user).security_emails:
        background.add_task(mailer.send_password_changed, user.email, get_lang())
    return Response(status_code=204)




@app.post("/auth/forgot-password", status_code=202)
def forgot_password(
    request: auth.ForgotPasswordRequest, background: BackgroundTasks, session: Session = Depends(get_session)
) -> dict:
    # Same answer whether or not the email exists; the email goes out in the background.
    link = auth.create_reset_link(session, request.email)
    if link is not None:
        email, url = link
        background.add_task(mailer.send_password_reset, email, url, int(auth.RESET_TTL.total_seconds() // 60), get_lang())
    return {"message": T("Nếu email này đã đăng ký, bạn sẽ nhận được liên kết đặt lại mật khẩu trong vài phút.", "If this email is registered, you will get a password reset link in a few minutes.")}


@app.post("/auth/reset-password", status_code=204)
def reset_password(
    request: auth.ResetPasswordRequest, background: BackgroundTasks, session: Session = Depends(get_session)
) -> Response:
    user = auth.reset_password(session, request)
    if account.get_preferences(user).security_emails:
        background.add_task(mailer.send_password_changed, user.email, get_lang())
    return Response(status_code=204)


# ---------------------------------------------------------------- account settings


@app.get("/me/preferences", response_model=account.Preferences)
def get_preferences(user: UserRow = Depends(auth.current_user)) -> account.Preferences:
    return account.get_preferences(user)


@app.put("/me/preferences", response_model=account.Preferences)
def put_preferences(
    prefs: account.Preferences, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> account.Preferences:
    return account.set_preferences(session, user, prefs)


@app.get("/me/info", response_model=account.PersonalInfo)
def get_info(user: UserRow = Depends(auth.current_user)) -> account.PersonalInfo:
    return account.get_info(user)


@app.put("/me/info", response_model=account.PersonalInfo)
def put_info(
    info: account.PersonalInfo, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> account.PersonalInfo:
    return account.set_info(session, user, info)


@app.get("/me/sessions", response_model=list[account.DeviceSession])
def list_sessions(
    token: str = Depends(auth.bearer_token), user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> list[account.DeviceSession]:
    """Devices signed in to this account, this one first."""
    return account.list_sessions(session, user, token)


@app.delete("/me/sessions/{session_id}", status_code=204)
def revoke_session(
    session_id: str, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> Response:
    account.revoke_session(session, user, session_id)
    return Response(status_code=204)


@app.post("/me/sessions/revoke-others")
def revoke_other_sessions(
    token: str = Depends(auth.bearer_token), user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> dict:
    return {"revoked": account.revoke_other_sessions(session, user, token)}


@app.post("/me/delete", status_code=204)
def delete_account(
    request: account.DeleteAccountRequest, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> Response:
    """Delete the account and everything saved with it. Asks for the email, and the password if there is one."""
    account.delete_account(session, user, request)
    response = Response(status_code=204)
    auth.clear_session_cookie(response)
    return response


@app.get("/me/state", response_model=UserState)
def get_state(user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)) -> UserState:
    row = session.get(UserStateRow, user.id)
    if row is None:
        return UserState()
    return UserState(profile=row.profile, routine=row.routine)


@app.put("/me/state", response_model=UserState)
def put_state(
    state: UserState, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> UserState:
    row = session.get(UserStateRow, user.id) or UserStateRow(user_id=user.id)
    data = state.model_dump(mode="json")
    row.profile = data["profile"]
    row.routine = data["routine"]
    session.add(row)
    session.commit()
    return state


@app.put("/me/profile", response_model=Profile)
def put_profile(
    profile: Profile, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> Profile:
    """Update only the skin profile; the saved routine is left as it is."""
    row = session.get(UserStateRow, user.id) or UserStateRow(user_id=user.id)
    row.profile = profile.model_dump(mode="json")
    session.add(row)
    session.commit()
    return profile


@app.put("/me/avatar", response_model=auth.UserOut)
async def put_avatar(
    request: Request, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> auth.UserOut:
    """Upload a profile picture as the raw request body (Content-Type image/jpeg, image/png or image/webp)."""
    data = await request.body()
    avatars.replace(session, user, data, request.headers.get("content-type", ""))
    return auth.to_out(user)


@app.delete("/me/avatar", response_model=auth.UserOut)
def delete_avatar(user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)) -> auth.UserOut:
    avatars.remove(session, user)
    return auth.to_out(user)


@app.get("/me/products", response_model=list[ProductOut])
def my_products(user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)) -> list[ProductOut]:
    return [to_out(p, custom=True) for p in user_products.list_for(session, user.id)]


@app.post("/me/products", response_model=ProductOut, status_code=201)
def create_my_product(
    data: UserProductIn, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> ProductOut:
    return to_out(user_products.create(session, user.id, data), custom=True)


@app.post("/me/products/preview", response_model=Detected)
def preview_my_product(data: PreviewIn, user: UserRow = Depends(auth.current_user)) -> Detected:
    return user_products.detect(data.ingredients, data.actives, name=data.name, category=data.category, texture=data.texture)


@app.post("/me/products/read-label", response_model=label_reads.LabelReadResult)
def read_product_label(
    request: label_reads.LabelReadRequest,
    user: UserRow = Depends(auth.current_user),
    session: Session = Depends(get_session),
) -> label_reads.LabelReadResult:
    """Read the label from a front and a back photo. Returns a draft for the person to check; saves nothing."""
    if not settings.openrouter_api_key:
        raise HTTPException(status_code=503, detail=T("Tính năng đọc ảnh đang tắt.", "Photo reading is turned off."))
    front = label_reads.decode_image(request.front)
    back = label_reads.decode_image(request.back)
    label_reads.check_quota(session, user.id)
    label_reads.record(session, user.id)  # counted even if the read fails: the provider may still charge
    try:
        draft = read_label(front, back, lang=get_lang())
    except LabelReadError as exc:
        log.warning("label read failed for user %s: %s", user.id, exc)
        raise HTTPException(
            status_code=502, detail=T("Không đọc được ảnh, bạn nhập tay nhé.", "Could not read the photos. Please enter the product by hand.")
        ) from exc
    kind = dict(name=draft.name or "", category=draft.category, texture=draft.texture)
    draft = draft.model_copy(update={"actives": user_products.clean_actives(draft.ingredients, draft.actives, **kind)})
    found = user_products.detect(draft.ingredients, draft.actives, **kind)
    return label_reads.LabelReadResult(draft=draft, **found.model_dump())


@app.put("/me/products/{product_id}", response_model=ProductOut)
def update_my_product(
    product_id: str,
    data: UserProductIn,
    user: UserRow = Depends(auth.current_user),
    session: Session = Depends(get_session),
) -> ProductOut:
    return to_out(user_products.update(session, user.id, product_id, data), custom=True)


@app.delete("/me/products/{product_id}", status_code=204)
def delete_my_product(
    product_id: str, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> Response:
    user_products.delete(session, user.id, product_id)
    return Response(status_code=204)


@app.get("/avatars/{avatar_id}")
def get_avatar(avatar_id: str, session: Session = Depends(get_session)) -> Response:
    row = avatars.get(session, avatar_id)
    if row is None:
        raise HTTPException(status_code=404, detail=T("Không tìm thấy ảnh", "Image not found"))
    # The id changes on every upload, so the image can be cached for good.
    return Response(
        content=row.data,
        media_type=row.content_type,
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/frames/{frame_id}", response_model=StoredFrame)
def get_frame(frame_id: str, session: Session = Depends(get_session)) -> StoredFrame:
    frame = repository.get_frame(session, frame_id)
    if frame is None:
        raise HTTPException(status_code=404, detail=T("Không tìm thấy khung routine", "Routine frame not found"))
    return frame


# ---------------------------------------------------------------- AI assistant (Hybrid RAG + CP-SAT)


@app.get("/ai/meta", response_model=ai.AiMetaResponse)
def get_ai_meta(session: Session = Depends(get_session)) -> ai.AiMetaResponse:
    """Options for the AI skincare assistant (15 goals, common existing actives, RAG KB status)."""
    return ai.ai_meta(session=session)


@app.post("/ai/chat", response_model=ai.AiChatResponse)
def ai_chat(
    request: ai.AiChatRequest,
    user: UserRow | None = Depends(auth.optional_user),
    session: Session = Depends(get_session),
) -> ai.AiChatResponse:
    """Conversational skincare advisor backed by 7-layer Hybrid RAG + Multi-Tool Agent."""
    return ai.handle_chat(request, session, lang=get_lang(), auto_lang=True, user_id=user.id if user else None)


@app.post("/ai/chat/stream")
def ai_chat_stream(
    request: ai.AiChatRequest,
    user: UserRow | None = Depends(auth.optional_user),
    session: Session = Depends(get_session),
) -> StreamingResponse:
    """Server-Sent Events streaming endpoint for AI chat (status -> delta -> done)."""
    return StreamingResponse(
        ai.stream_chat_events(request, session, lang=get_lang(), auto_lang=True, user_id=user.id if user else None),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/ai/feedback", response_model=ai.AiFeedbackResponse)
def ai_feedback(
    request: ai.AiFeedbackRequest,
    user: UserRow | None = Depends(auth.optional_user),
    session: Session = Depends(get_session),
) -> ai.AiFeedbackResponse:
    """Save or update human-in-the-loop thumbs up/down feedback on an AI reply."""
    return ai.record_feedback(request, session, user_id=user.id if user else None)


@app.get("/ai/feedback/summary", response_model=ai.AiFeedbackSummaryResponse)
def ai_feedback_summary(
    session: Session = Depends(get_session),
) -> ai.AiFeedbackSummaryResponse:
    """Aggregate human feedback counts and satisfaction rate."""
    return ai.get_feedback_summary(session)


@app.get("/ai/ml/health")
def ai_ml_health(
    session: Session = Depends(get_session),
) -> dict:
    """Live observability metrics for Supervised ML models and Active Learning loop."""
    return ai.get_ml_health(session)


def _require_ml_admin(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> None:
    expected = settings.ai_ml_admin_key
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Active Learning admin API is disabled (AI_ML_ADMIN_KEY is not configured).",
        )
    if not x_admin_key or not hmac.compare_digest(x_admin_key.strip(), expected):
        raise HTTPException(status_code=403, detail="Invalid X-Admin-Key.")


class AiOverrideCreateRequest(BaseModel):
    kind: str  # 'intent_example' | 'rag_pair'
    query: str
    target: str
    feedback_id: int | None = None
    retrain: bool = False


class AiAutoRetrainRequest(BaseModel):
    auto_judge: bool = True
    min_confidence: float = 0.85
    max_judge: int = 15
    dry_run: bool = False
    seed: int = 42


@app.get("/ai/ml/queue", dependencies=[Depends(_require_ml_admin)])
def ai_ml_queue(
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
) -> dict:
    """Mine and auto-diagnose thumbs-down feedback turns ready for Active Learning review."""
    from .ai.active_learning import mine_feedback_queue

    return mine_feedback_queue(session, limit=limit)


@app.post("/ai/ml/overrides", dependencies=[Depends(_require_ml_admin)])
def ai_ml_add_override(
    request: AiOverrideCreateRequest,
    session: Session = Depends(get_session),
) -> dict:
    """Approve a verified intent or RAG document override in DB (and optionally retrain + hot-reload)."""
    from .ai.active_learning import add_override_to_db, run_active_learning_retrain

    try:
        saved = add_override_to_db(
            session,
            kind=request.kind,
            query=request.query,
            target=request.target,
            source="human",
            confidence=1.0,
            feedback_id=request.feedback_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    out: dict = {"override": saved}
    if request.retrain:
        out["retrain"] = run_active_learning_retrain(session, auto_judge=False)
    return out


@app.post("/ai/ml/auto-retrain", dependencies=[Depends(_require_ml_admin)])
def ai_ml_auto_retrain(
    request: AiAutoRetrainRequest | None = None,
    session: Session = Depends(get_session),
) -> dict:
    """Run closed-loop Active Learning: mine 👎 feedback -> LLM-as-a-Judge -> held-out gated retrain -> DB + hot-reload."""
    from .ai.active_learning import run_active_learning_retrain

    req = request or AiAutoRetrainRequest()
    result = run_active_learning_retrain(
        session,
        auto_judge=req.auto_judge,
        min_confidence=req.min_confidence,
        max_judge=req.max_judge,
        dry_run=req.dry_run,
        seed=req.seed,
    )
    if result.get("status") == "busy":
        raise HTTPException(status_code=409, detail=result["detail"])
    return result


@app.post("/ai/solve", response_model=ai.AiSolveResponse)
def ai_solve(
    request: ai.AiSolveRequest,
    session: Session = Depends(get_session),
) -> ai.AiSolveResponse:
    """Direct deterministic OR-Tools CP-SAT routine solver that persists a RoutineFrame."""
    if not settings.ai_routine_builder_enabled:
        raise HTTPException(
            status_code=503,
            detail=T(
                "Tính năng AI tự lên routine đang tạm đóng.",
                "The AI routine builder is temporarily paused.",
            ),
        )
    return ai.handle_solve(request, session)


# ---------------------------------------------------------------- saved AI chats


@app.get("/me/ai-chats", response_model=list[ai_chats.AiChatSummary])
def list_ai_chats(
    user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> list[ai_chats.AiChatSummary]:
    return ai_chats.list_for(session, user.id)


@app.post("/me/ai-chats", response_model=ai_chats.AiChatDetail, status_code=201)
def create_ai_chat(
    data: ai_chats.AiChatSaveIn, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> ai_chats.AiChatDetail:
    return ai_chats.create_for(session, user.id, data)


@app.get("/me/ai-chats/{chat_id}", response_model=ai_chats.AiChatDetail)
def get_ai_chat(
    chat_id: str, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> ai_chats.AiChatDetail:
    return ai_chats.get_for(session, user.id, chat_id)


@app.put("/me/ai-chats/{chat_id}", response_model=ai_chats.AiChatDetail)
def update_ai_chat(
    chat_id: str,
    data: ai_chats.AiChatSaveIn,
    user: UserRow = Depends(auth.current_user),
    session: Session = Depends(get_session),
) -> ai_chats.AiChatDetail:
    return ai_chats.update_for(session, user.id, chat_id, data)


@app.patch("/me/ai-chats/{chat_id}", response_model=ai_chats.AiChatSummary)
def rename_ai_chat(
    chat_id: str,
    data: ai_chats.AiChatRenameIn,
    user: UserRow = Depends(auth.current_user),
    session: Session = Depends(get_session),
) -> ai_chats.AiChatSummary:
    return ai_chats.rename_for(session, user.id, chat_id, data.title)


@app.delete("/me/ai-chats/{chat_id}", status_code=204)
def delete_ai_chat(
    chat_id: str, user: UserRow = Depends(auth.current_user), session: Session = Depends(get_session)
) -> Response:
    ai_chats.delete_for(session, user.id, chat_id)
    return Response(status_code=204)

