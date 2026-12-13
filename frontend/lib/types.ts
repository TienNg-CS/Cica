// Mirrors backend/app/models.py. Keep the two in sync.

export type SkinType = "oily" | "dry" | "combination" | "normal";
export type Sensitivity = "low" | "medium" | "high";
export type Experience = "beginner" | "intermediate" | "advanced";
export type Concern =
  | "acne"
  | "pores"
  | "dark_spots"
  | "dullness"
  | "dehydration"
  | "aging"
  | "redness"
  | "oiliness";
export type Category =
  | "makeup_remover"
  | "cleanser"
  | "toner"
  | "essence"
  | "serum"
  | "treatment"
  | "eye_cream"
  | "moisturizer"
  | "sunscreen";
export type Session = "am" | "pm";

export interface Profile {
  skin_type: SkinType;
  sensitivity: Sensitivity;
  concerns: Concern[];
  experience: Experience;
  /** Where the person spends most of the day; same values as the AI advisor (AiWeather). */
  weather: AiWeather;
  makeup: Makeup;
  budget_vnd: number | null;
  avoid_fragrance: boolean;
  /** Allergen groups to avoid (paraben, isothiazolinone, ...); see GET /meta "allergens". */
  allergens: string[];
  /** Active classes the skin reacts to (retinoid, aha, ...). */
  avoid_actives: string[];
  /** Ingredient names typed by the person (INCI), matched anywhere in the ingredient list. */
  avoid_ingredients: string[];
}

export type Makeup = "none" | "sometimes" | "daily" | "heavy";

export interface Routine {
  am: string[];
  pm: string[];
  /** Weekly evening schedule (skin cycling): product id -> nights used, 0 = T2 ... 6 = CN. Missing = every night. */
  pm_days?: Record<string, number[]>;
}

export interface Product {
  id: string;
  name: string;
  brand: string;
  category: Category;
  texture: string | null;
  price_vnd: number | null;
  size: string | null;
  skin_types: SkinType[];
  ingredients: string[];
  verified: boolean;
  source_url?: string | null;
  shopee_url?: string | null;
  image_url?: string | null;
  /** Declared concentrations, e.g. { name: "niacinamide", percent: 10 }. */
  actives?: ActiveSpec[];
  active_classes: string[];
  flags: string[];
  /** True for a product the signed-in person added themselves (only they can see it). */
  custom?: boolean;
}

export interface ActiveSpec {
  name: string;
  percent: number | null;
}

/** Body of POST/PUT /me/products. */
export interface UserProductInput {
  name: string;
  brand: string;
  category: Category;
  texture: string | null;
  price_vnd: number | null;
  size: string | null;
  skin_types: SkinType[];
  ingredients: string[];
  actives: ActiveSpec[];
}

/** What the analyzer finds in an ingredient list (POST /me/products/preview). */
export interface Detected {
  active_classes: string[];
  flags: string[];
}

/** What the AI read from the two photos; the person checks it before saving. */
export interface LabelDraft {
  is_skincare_product: boolean;
  /** False when the label has no English ingredient list (ingredients is then empty). */
  english_label: boolean;
  name: string | null;
  brand: string | null;
  category: Category | null;
  texture: string | null;
  size: string | null;
  skin_types: SkinType[];
  ingredients: string[];
  actives: ActiveSpec[];
  warnings: string[];
}

export interface LabelReadResult extends Detected {
  draft: LabelDraft;
}

export type IngredientFlag =
  | "fragrance"
  | "fragrance_allergen"
  | "drying_alcohol"
  | "essential_oil"
  | "comedogenic"
  | "harsh_surfactant"
  | "allergen";

export interface IngredientInfo {
  position: number;
  name: string;
  role: string;
  role_label: string;
  description: string;
  active: string | null;
  active_label: string | null;
  irritation: number | null;
  flags: IngredientFlag[];
  notes: string[];
}

export interface ProductDetail extends Product {
  ingredient_details: IngredientInfo[];
  roles: Record<string, string>;
}

export interface ProductPage {
  items: Product[];
  total: number;
}

/** One reason behind a product's skin-fit score; negative deltas are drawbacks. */
export interface FitNote {
  delta: number;
  text: string;
}

/** A catalog product with how well it suits the current skin profile on its own (0-100). */
export interface RankedProduct extends Product {
  fit: number;
  fit_grade: string;
  fit_notes: FitNote[];
}

export interface RankedProductPage {
  items: RankedProduct[];
  total: number;
}

export interface Fix {
  label: string;
  pm_days: Record<string, number[]>;
  move_to_pm: string[];
  /** Move from the evening to the morning; if already in the morning, only drop it from the evening. */
  move_to_am?: string[];
  remove?: string[];
}

export interface Issue {
  severity: "danger" | "warning" | "info";
  code: string;
  message: string;
  session: Session | null;
  product_ids: string[];
  /** Nights affected; empty = every day or not applicable. */
  days: number[];
  fix: Fix | null;
}

export interface CriterionScore {
  key: string;
  label: string;
  score: number;
  weight: number;
  reasons: string[];
}

export interface ProductScore {
  product_id: string;
  sessions: Session[];
  total: number;
  criteria: CriterionScore[];
}

export interface ScoreResult {
  total: number;
  grade: string;
  criteria: CriterionScore[];
  issues: Issue[];
  products: ProductScore[];
  total_cost_vnd: number;
}

export interface FrameStep {
  category: Category;
  suggested_actives: string[];
  note: string | null;
}

export interface StoredFrame {
  id: string;
  profile: Profile;
  am: FrameStep[];
  pm: FrameStep[];
  notes: string | null;
  source: string;
}

export interface Option {
  value: string;
  label: string;
}

export interface Meta {
  skin_types: Option[];
  sensitivities: Option[];
  experiences: Option[];
  weathers: Option[];
  makeups: Option[];
  concerns: Option[];
  categories: Option[];
  textures: Option[];
  actives: Option[];
  allergens: Option[];
  disclaimer: string;
  /** Photo label reading is configured on the server (OPENROUTER_API_KEY). */
  label_reader_enabled: boolean;
  /** Climate -> texture -> score delta for leave-on products, as the scorer uses it. */
  texture_fit_weather?: Record<string, Record<string, number>>;
}

export interface Preferences {
  language: "vi" | "en" | null;
  theme: "system" | "light" | "dark";
  motion: "system" | "reduce";
  show_today: boolean;
  security_emails: boolean;
}

export interface DeviceSession {
  id: string;
  current: boolean;
  device: "desktop" | "mobile" | "tablet";
  browser: string;
  os: string;
  created_at: string;
  last_used_at: string | null;
}

export interface User {
  id: number;
  email: string;
  has_password: boolean;
  has_google: boolean;
  email_verified?: boolean;
  /** Path on the API, e.g. "/avatars/abc…"; null when there is no picture. */
  avatar_url: string | null;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface RegisterPendingResponse {
  requires_verification: boolean;
  email: string;
  expires_in_minutes: number;
}

export interface VerificationSentResponse {
  message: string;
  expires_in_minutes: number;
}

export interface UserState {
  profile: Profile | null;
  routine: Routine | null;
}

export const DEFAULT_PROFILE: Profile = {
  skin_type: "normal",
  sensitivity: "low",
  concerns: [],
  experience: "beginner",
  weather: "hot_humid",
  makeup: "none",
  budget_vnd: null,
  avoid_fragrance: false,
  allergens: [],
  avoid_actives: [],
  avoid_ingredients: [],
};

/** Fill in fields that profiles saved before they existed are missing. */
export function normalizeProfile(p: Partial<Profile> | null | undefined): Profile | null {
  if (!p || !p.skin_type) return null;
  return { ...DEFAULT_PROFILE, ...p } as Profile;
}

/** Whether a profile has anything on its allergy/avoid list (fragrance aside). */
export const hasAvoidList = (p: Profile) =>
  p.allergens.length + p.avoid_actives.length + p.avoid_ingredients.length > 0;

// Layering order, same as backend/app/scoring/rules.py CATEGORY_RANK.
export const CATEGORY_RANK: Record<Category, number> = {
  makeup_remover: 0,
  cleanser: 1,
  toner: 2,
  essence: 3,
  serum: 4,
  treatment: 4,
  eye_cream: 5,
  moisturizer: 6,
  sunscreen: 7,
};

export type FreeFrom = "fragrance" | "drying_alcohol" | "essential_oil" | "comedogenic" | "harsh_surfactant";
export type CatalogSort = "name" | "price_asc" | "price_desc";

/** Filters understood by GET /products. Arrays become repeated query parameters. */
export interface CatalogQuery {
  q?: string;
  category?: string | string[];
  brand?: string[];
  skin_type?: string | null;
  concern?: string[];
  active?: string[];
  exclude?: FreeFrom[];
  min_price?: number | null;
  max_price?: number | null;
  sort?: CatalogSort;
  allergen?: string[];
  avoid_active?: string[];
  avoid_ingredient?: string[];
}

export interface FacetCount {
  value: string;
  count: number;
}

export interface Facets {
  categories: FacetCount[];
  brands: FacetCount[];
  actives: FacetCount[];
  min_price: number | null;
  max_price: number | null;
}

// ---------------------------------------------------------------- AI assistant (Hybrid RAG + CP-SAT)

export type AiWeather = "hot_humid" | "ac_office" | "cold_dry";

export interface AiChatTurn {
  role: "user" | "assistant";
  text: string;
  /** Products the assistant showed in this turn, in order, so "cái thứ 2" can be resolved. */
  product_ids?: string[];
}

export interface AiInlinePrompt {
  question: string;
  field: string;
  options: { label: string; value: string }[];
}

export interface AiProductCardData {
  id: string;
  name: string;
  brand: string;
  category: string;
  category_label: string;
  texture: string | null;
  price_vnd: number | null;
  size: string | null;
  image_url: string | null;
  shopee_url: string | null;
  source_url: string | null;
  active_classes: string[];
  flags: string[];
  flag_labels: string[];
  allergen_warnings: string[];
  fit_score: number;
  fit_reasons: string[];
  inci_count: number;
  step_lt: string | null;
  dupe_similarity?: number | null;
  dupe_of?: string | null;
  shared_ingredients?: string[];
  price_savings_vnd?: number | null;
}

export interface AiRoutineStep {
  stage: number;
  lt: string;
  active_id: number | null;
  label: string;
  notes: string[];
  suggested_products?: AiProductCardData[];
}

export interface AiSynergy {
  pair: string[];
  mechanism: string;
  guide: string;
}

export interface AiDroppedItem {
  active: string;
  reason: string;
}

export interface AiRoutineCardData {
  eff_goal_name: string;
  eff_goal_idx: number;
  archetype: number;
  max_ring: number;
  sandwich_mode: boolean;
  fa_lock: boolean;
  skip_sunscreen_mode: boolean;
  rec_nights: string[];
  solve_ms: number;
  sessions: Record<string, AiRoutineStep[]>;
  synergies: AiSynergy[];
  kept_existing: string[];
  dropped_existing: AiDroppedItem[];
  estimated_total_vnd?: number;
}

export interface AiInteractionFact {
  active_a: string;
  active_b: string;
  relation: string;
  level: string;
  mechanism: string;
  guide: string;
}

export interface AiCitation {
  doc_id: string;
  title: string;
  section: string;
  doc_type: string;
  score: number;
  excerpt?: string;
  pubmed_ids?: string[];
  source_urls?: string[];
}

export interface AiFrameLink {
  id: string;
  builder_path: string;
}

export interface AiChatRequest {
  message: string;
  history: AiChatTurn[];
  profile?: Profile | null;
  routine?: Routine | null;
  weather?: AiWeather;
  level?: number;
  existing_actives?: number[];
  tolerated_existing_actives?: number[];
  has_barrier_damage?: boolean;
  has_fungal_acne?: boolean;
}

export interface AiChatResponse {
  intent: string;
  reply: string;
  hard_stop: boolean;
  refusal: boolean;
  routine_card: AiRoutineCardData | null;
  frame: AiFrameLink | null;
  builder_handoff_url: string | null;
  interactions: AiInteractionFact[];
  citations: AiCitation[];
  products?: AiProductCardData[];
  inline_prompt: AiInlinePrompt | null;
  tools_used?: string[];
  llm_used: boolean;
}

export interface AiSolveRequest {
  active_goal: number;
  skin_type: "oily" | "combo_oily" | "combo_dry" | "dry";
  weather: AiWeather;
  sensitivity: "low" | "med" | "high";
  experience: "new" | "mid" | "pro";
  level: number;
  budget_vnd?: number | null;
  existing_actives?: number[];
  has_barrier_damage?: boolean;
  has_fungal_acne?: boolean;
  has_eye_concern?: boolean;
  profile?: Profile | null;
  allergies?: string[];
  avoid_actives?: string[];
  avoid_ingredients?: string[];
  save_frame?: boolean;
}

export interface AiSolveResponse {
  gate_action: string;
  reason: string | null;
  routine_card: AiRoutineCardData | null;
  frame: AiFrameLink | null;
}

export interface AiMeta {
  ai_llm_enabled: boolean;
  ai_embedding_enabled: boolean;
  ai_embedding_model?: string;
  dense_index_ready?: boolean;
  ai_rerank_enabled?: boolean;
  ai_rerank_provider?: string;
  ai_routine_builder_enabled?: boolean;
  kb_chunks_count: number;
  catalog_count?: number | null;
  goals: { idx: number; label: string }[];
  popular_existing_actives: { id: number; label: string }[];
}

export interface PersonalInfo {
  name: string;
  birthday: string | null;
  gender: "" | "female" | "male" | "other";
  city: string;
}

export interface AiChatStoredMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  hardStop?: boolean;
  routineCard?: AiRoutineCardData | null;
  frame?: AiFrameLink | null;
  builderHandoffUrl?: string | null;
  interactions?: AiInteractionFact[];
  citations?: AiCitation[];
  products?: AiProductCardData[];
  inlinePrompt?: AiInlinePrompt | null;
  toolsUsed?: string[];
}

export interface AiChatSummary {
  id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface AiChatDetail extends AiChatSummary {
  messages: AiChatStoredMessage[];
}

export type AiFeedbackReason = "inaccurate" | "not_personalized" | "missing_source" | "other";

export interface AiFeedbackRequest {
  rating: 1 | -1;
  chat_id?: string | null;
  message_id?: string | null;
  user_message?: string;
  assistant_reply?: string;
  reason?: AiFeedbackReason | null;
  comment?: string | null;
}

export interface AiFeedbackResponse {
  id: number;
  rating: number;
  reason?: string | null;
}

