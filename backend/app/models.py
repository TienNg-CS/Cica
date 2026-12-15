"""Pydantic models: the shared contract between the database, the scoring core,
the HTTP API, the frontend and the external RAG service."""

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .i18n import T


class SkinType(str, Enum):
    oily = "oily"
    dry = "dry"
    combination = "combination"
    normal = "normal"


class Sensitivity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class Experience(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


class Weather(str, Enum):
    """Where the person spends most of the day. Same values as the AI advisor's solver."""

    hot_humid = "hot_humid"
    ac_office = "ac_office"
    cold_dry = "cold_dry"


class Makeup(str, Enum):
    none = "none"
    sometimes = "sometimes"
    daily = "daily"
    heavy = "heavy"


class Concern(str, Enum):
    acne = "acne"
    pores = "pores"
    dark_spots = "dark_spots"
    dullness = "dullness"
    dehydration = "dehydration"
    aging = "aging"
    redness = "redness"
    oiliness = "oiliness"


class Category(str, Enum):
    makeup_remover = "makeup_remover"
    cleanser = "cleanser"
    toner = "toner"
    essence = "essence"
    serum = "serum"
    treatment = "treatment"
    eye_cream = "eye_cream"
    moisturizer = "moisturizer"
    sunscreen = "sunscreen"


class Texture(str, Enum):
    liquid = "liquid"
    gel = "gel"
    foam = "foam"
    lotion = "lotion"
    cream = "cream"
    balm = "balm"
    oil = "oil"


class ActiveClass(str, Enum):
    retinoid = "retinoid"
    aha = "aha"
    bha = "bha"
    pha = "pha"
    vitamin_c = "vitamin_c"
    vitamin_c_derivative = "vitamin_c_derivative"
    niacinamide = "niacinamide"
    benzoyl_peroxide = "benzoyl_peroxide"
    azelaic_acid = "azelaic_acid"
    tranexamic_acid = "tranexamic_acid"
    arbutin = "arbutin"
    hyaluronic_acid = "hyaluronic_acid"
    ceramide = "ceramide"
    centella = "centella"
    panthenol = "panthenol"
    peptide = "peptide"
    zinc = "zinc"
    sulfur = "sulfur"
    bakuchiol = "bakuchiol"
    kojic_acid = "kojic_acid"
    thiamidol = "thiamidol"
    glutathione = "glutathione"
    # From the AI advisor's 55-active table (#20 ... #55)
    coq10 = "coq10"
    melasyl = "melasyl"
    clay = "clay"
    hydrocolloid = "hydrocolloid"
    ipmp = "ipmp"
    hocl = "hocl"
    liposome = "liposome"
    nad_nmn = "nad_nmn"
    peeling_gel = "peeling_gel"
    uv_filter = "uv_filter"
    vitamin_k = "vitamin_k"
    plant_oil = "plant_oil"
    ferulic = "ferulic"
    symwhite = "symwhite"
    nag_astaxanthin = "nag_astaxanthin"
    squalane = "squalane"
    urea_nmf = "urea_nmf"
    ectoin = "ectoin"
    collagen = "collagen"
    snail = "snail"
    propolis_green_tea = "propolis_green_tea"
    tea_tree_heartleaf = "tea_tree_heartleaf"
    ferment = "ferment"
    enzyme = "enzyme"
    spicule = "spicule"
    pdrn = "pdrn"
    exosome = "exosome"
    caffeine = "caffeine"


Session = Literal["am", "pm"]


# ---------------------------------------------------------------- products


class ActiveSpec(BaseModel):
    """An active the product declares explicitly, usually with a known strength."""

    name: ActiveClass
    percent: float | None = Field(default=None, ge=0, le=100)


class Product(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$", max_length=120)
    name: str
    brand: str
    category: Category
    texture: Texture | None = None
    price_vnd: int | None = Field(default=None, ge=0)
    size: str | None = None
    skin_types: list[SkinType] = Field(
        default_factory=list,
        description="Loại da nhà sản xuất khuyên dùng. Để trống nếu dùng được cho mọi loại da.",
    )
    ingredients: list[str] = Field(default_factory=list, description="INCI, theo thứ tự trên bao bì")
    actives: list[ActiveSpec] = Field(default_factory=list)
    verified: bool = Field(default=False, description="Đã đối chiếu INCI và giá với nguồn chính thức")
    source_url: str | None = None
    shopee_url: str | None = None
    image_url: str | None = None


ProductFlag = Literal["fragrance", "drying_alcohol", "essential_oil", "comedogenic", "harsh_surfactant"]


class ProductOut(Product):
    """Product as returned by the API, with what the analyzer detected."""

    active_classes: list[ActiveClass] = Field(default_factory=list)
    flags: list[ProductFlag] = Field(default_factory=list)
    custom: bool = Field(default=False, description="Sản phẩm khách tự thêm, chỉ chủ sở hữu thấy")


# ---------------------------------------------------------------- products customers add themselves

USER_PRODUCT_PREFIX = "u-"
MAX_INGREDIENTS = 150
MAX_INGREDIENT_LENGTH = 200


def _clean_ingredients(value: list[str]) -> list[str]:
    cleaned = [item.strip() for item in value if item.strip()]
    if any(len(item) > MAX_INGREDIENT_LENGTH for item in cleaned):
        raise ValueError(T(f"Mỗi thành phần tối đa {MAX_INGREDIENT_LENGTH} ký tự", f"Each ingredient can have at most {MAX_INGREDIENT_LENGTH} characters"))
    if len(cleaned) > MAX_INGREDIENTS:
        raise ValueError(T(f"Tối đa {MAX_INGREDIENTS} thành phần", f"At most {MAX_INGREDIENTS} ingredients"))
    return cleaned


class UserProductIn(BaseModel):
    """What a customer sends to add or edit one of their own products."""

    name: str
    brand: str
    category: Category
    texture: Texture | None = None
    price_vnd: int | None = Field(default=None, ge=0, le=100_000_000)
    size: str | None = None
    skin_types: list[SkinType] = Field(default_factory=list)
    ingredients: list[str]
    actives: list[ActiveSpec] = Field(default_factory=list, max_length=20)

    @field_validator("name", "brand")
    @classmethod
    def _required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(T("Không được để trống", "This field is required"))
        if len(value) > 120:
            raise ValueError(T("Tối đa 120 ký tự", "At most 120 characters"))
        return value

    @field_validator("size")
    @classmethod
    def _size(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        if len(value) > 40:
            raise ValueError(T("Tối đa 40 ký tự", "At most 40 characters"))
        return value or None

    @field_validator("ingredients")
    @classmethod
    def _ingredients(cls, value: list[str]) -> list[str]:
        cleaned = _clean_ingredients(value)
        if not cleaned:
            raise ValueError(T("Cần ít nhất một thành phần", "Add at least one ingredient"))
        return cleaned


class PreviewIn(BaseModel):
    """Ingredients typed so far, to show detected actives and flags before saving.

    Name, category and texture change what the analysis finds (a sunscreen's UV filters, a pimple
    patch or a peeling gel told by its name, an oil), so the preview matches the builder and the AI."""

    ingredients: list[str] = Field(default_factory=list)
    actives: list[ActiveSpec] = Field(default_factory=list, max_length=20)
    name: str = ""
    category: Category | None = None
    texture: Texture | None = None

    @field_validator("ingredients")
    @classmethod
    def _ingredients(cls, value: list[str]) -> list[str]:
        return _clean_ingredients(value)


class Detected(BaseModel):
    active_classes: list[ActiveClass] = Field(default_factory=list)
    flags: list[ProductFlag] = Field(default_factory=list)


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int


# ---------------------------------------------------------------- profile & routine


class AllergenGroup(str, Enum):
    """Common contact allergens and irritants a person can mark to avoid (fragrance has its own flag)."""

    essential_oil = "essential_oil"
    drying_alcohol = "drying_alcohol"
    paraben = "paraben"
    isothiazolinone = "isothiazolinone"
    formaldehyde_releaser = "formaldehyde_releaser"
    lanolin = "lanolin"
    propylene_glycol = "propylene_glycol"
    cocamidopropyl_betaine = "cocamidopropyl_betaine"
    sulfate = "sulfate"
    chemical_uv_filter = "chemical_uv_filter"


MAX_AVOID_INGREDIENTS = 30


class Profile(BaseModel):
    skin_type: SkinType
    sensitivity: Sensitivity = Sensitivity.low
    concerns: list[Concern] = Field(default_factory=list)
    experience: Experience = Experience.beginner
    weather: Weather = Field(default=Weather.hot_humid, description="Thời tiết, môi trường sống phần lớn thời gian")
    makeup: Makeup = Field(default=Makeup.none, description="Tần suất trang điểm")
    budget_vnd: int | None = Field(default=None, ge=0, description="Tổng ngân sách cho cả routine")
    avoid_fragrance: bool = False
    allergens: list[AllergenGroup] = Field(default_factory=list, description="Nhóm chất bị dị ứng hoặc muốn tránh")
    avoid_actives: list[ActiveClass] = Field(default_factory=list, description="Hoạt chất da bị kích ứng hoặc dị ứng")
    avoid_ingredients: list[str] = Field(
        default_factory=list, description="Tên thành phần (INCI) tự nhập, ví dụ Lanolin, Niacinamide"
    )

    @field_validator("avoid_ingredients")
    @classmethod
    def _clean_ingredients(cls, names: list[str]) -> list[str]:
        cleaned: list[str] = []
        for name in names:
            name = " ".join(name.split())[:80]
            if len(name) >= 3 and name.lower() not in {n.lower() for n in cleaned}:
                cleaned.append(name)
        if len(cleaned) > MAX_AVOID_INGREDIENTS:
            raise ValueError(T(f"Tối đa {MAX_AVOID_INGREDIENTS} thành phần", f"At most {MAX_AVOID_INGREDIENTS} ingredients"))
        return cleaned


ALL_DAYS: tuple[int, ...] = tuple(range(7))  # 0 = Thứ 2 ... 6 = Chủ nhật


class Routine(BaseModel):
    am: list[str] = Field(default_factory=list, description="id sản phẩm buổi sáng, theo thứ tự dùng")
    pm: list[str] = Field(default_factory=list, description="id sản phẩm buổi tối, theo thứ tự dùng")
    pm_days: dict[str, list[int]] = Field(
        default_factory=dict,
        description="Lịch tuần cho sản phẩm buổi tối (skin cycling): id -> các ngày dùng, 0 = Thứ 2 ... 6 = Chủ nhật. "
        "Sản phẩm không có trong đây được dùng mọi tối.",
    )

    @field_validator("pm_days")
    @classmethod
    def _valid_days(cls, value: dict[str, list[int]]) -> dict[str, list[int]]:
        for pid, days in value.items():
            if any(d not in ALL_DAYS for d in days):
                raise ValueError(T(f"Ngày không hợp lệ cho {pid}: dùng 0 (Thứ 2) đến 6 (Chủ nhật)", f"Invalid day for {pid}: use 0 (Monday) to 6 (Sunday)"))
        return {pid: sorted(set(days)) for pid, days in value.items()}

    @model_validator(mode="after")
    def _only_pm_products(self) -> "Routine":
        # Drop schedules of products no longer in the evening routine, and "every day" entries.
        self.pm_days = {
            pid: days for pid, days in self.pm_days.items() if pid in self.pm and tuple(days) != ALL_DAYS
        }
        return self

    def days_for(self, pid: str) -> list[int]:
        return self.pm_days.get(pid, list(ALL_DAYS))

    def night(self, day: int) -> list[str]:
        """Products used on the evening of `day`, in routine order."""
        return [pid for pid in self.pm if day in self.days_for(pid)]


class ScoreRequest(BaseModel):
    profile: Profile
    routine: Routine


class UserState(BaseModel):
    """What a signed-in user saved: their profile and the routine they are building."""

    profile: Profile | None = None
    routine: Routine | None = None


class Fix(BaseModel):
    """A one-click change the builder can apply to resolve an issue."""

    label: str
    pm_days: dict[str, list[int]] = Field(default_factory=dict, description="Đặt lịch tuần mới cho các sản phẩm này")
    move_to_pm: list[str] = Field(default_factory=list, description="Chuyển các sản phẩm này từ sáng sang tối")
    move_to_am: list[str] = Field(
        default_factory=list,
        description="Chuyển các sản phẩm này từ tối sang sáng (nếu buổi sáng đã có thì chỉ bỏ khỏi buổi tối)",
    )
    remove: list[str] = Field(default_factory=list, description="Bỏ các sản phẩm này khỏi routine")


class Issue(BaseModel):
    severity: Literal["danger", "warning", "info"]
    code: str
    message: str
    session: Session | None = None
    product_ids: list[str] = Field(default_factory=list)
    days: list[int] = Field(default_factory=list, description="Các tối bị ảnh hưởng; trống = mọi ngày hoặc không áp dụng")
    fix: Fix | None = None


class CriterionScore(BaseModel):
    key: str
    label: str
    score: int = Field(ge=0, le=100)
    weight: float
    reasons: list[str] = Field(default_factory=list)


class ProductScore(BaseModel):
    product_id: str
    sessions: list[Session]
    total: int = Field(ge=0, le=100)
    criteria: list[CriterionScore]


class ScoreResult(BaseModel):
    total: int = Field(ge=0, le=100)
    grade: str
    criteria: list[CriterionScore]
    issues: list[Issue]
    products: list[ProductScore]
    total_cost_vnd: int


# ---------------------------------------------------------------- RAG contract


class FrameStep(BaseModel):
    category: Category
    suggested_actives: list[ActiveClass] = Field(default_factory=list)
    note: str | None = None


class RoutineFrame(BaseModel):
    """Khung routine do RAG tạo ra; công cụ build dùng nó làm điểm xuất phát."""

    profile: Profile
    am: list[FrameStep] = Field(default_factory=list)
    pm: list[FrameStep] = Field(default_factory=list)
    notes: str | None = None
    source: str = "rag"


class FrameCreated(BaseModel):
    id: str
    builder_path: str


class StoredFrame(RoutineFrame):
    id: str
