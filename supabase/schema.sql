-- Schema cho web skincare (theo docs/data-schema.md). Chạy được nhiều lần.
-- Dán vào Supabase -> SQL Editor -> Run.

create extension if not exists "pgcrypto";

-- ---------- ingredients ----------
create table if not exists ingredients (
  id          uuid primary key default gen_random_uuid(),
  inci_name   text not null unique,
  aliases     text[] not null default '{}',
  "group"     text not null default 'other'
    check ("group" in ('bha','aha','pha','retinoid','vitamin_c','niacinamide','azelaic',
                       'benzoyl_peroxide','hyaluronic','ceramide','peptide','soothing',
                       'humectant','emollient','uv_filter','other')),
  is_active   boolean not null default false
);

-- ---------- products ----------
create table if not exists products (
  id                   uuid primary key default gen_random_uuid(),
  name                 text not null,
  brand                text not null,
  category             text not null
    check (category in ('oil_cleanser','cleanser','toner','essence','serum','treatment',
                        'moisturizer','sunscreen','mask','exfoliant')),
  price_vnd            integer not null check (price_vnd >= 0),
  size_ml              integer not null default 0,
  style                text not null default 'neutral'
    check (style in ('western','korean','neutral')),
  origin_country       text,
  texture              text
    check (texture is null or texture in ('gel','lotion','cream','oil','foam','water','balm')),
  skin_types           text[] not null default '{}',
  concerns             text[] not null default '{}',
  has_fragrance        boolean not null default false,
  has_drying_alcohol   boolean not null default false,
  has_essential_oils   boolean not null default false,
  is_comedogenic_risk  boolean,
  spf                  integer,
  pa                   text,
  sunscreen_type       text
    check (sunscreen_type is null or sunscreen_type in ('chemical','mineral','hybrid')),
  strength             text not null default 'none'
    check (strength in ('none','mild','moderate','strong')),
  time_of_day          text not null default 'both'
    check (time_of_day in ('am','pm','both')),
  ingredients_raw      text not null,
  image_url            text,
  buy_url              text,
  source               text not null,
  verified             boolean not null default false,
  created_at           timestamptz not null default now(),
  unique (name, brand, size_ml)
);

create index if not exists products_category_idx   on products (category);
create index if not exists products_price_idx      on products (price_vnd);
create index if not exists products_style_idx      on products (style);
create index if not exists products_skin_types_idx on products using gin (skin_types);
create index if not exists products_concerns_idx   on products using gin (concerns);

-- ---------- product_ingredients ----------
create table if not exists product_ingredients (
  product_id        uuid not null references products(id) on delete cascade,
  ingredient_id     uuid not null references ingredients(id) on delete cascade,
  position          integer not null,
  concentration_pct numeric,
  primary key (product_id, ingredient_id)
);

create index if not exists product_ingredients_ingredient_idx on product_ingredients (ingredient_id);

-- ---------- bảo mật ----------
-- Bật RLS: chỉ backend (service_role key) ghi được; ai cũng đọc được dữ liệu sản phẩm.
alter table ingredients         enable row level security;
alter table products            enable row level security;
alter table product_ingredients enable row level security;

do $$ begin
  if not exists (select 1 from pg_policies where tablename = 'products' and policyname = 'public read products') then
    create policy "public read products" on products for select using (true);
  end if;
  if not exists (select 1 from pg_policies where tablename = 'ingredients' and policyname = 'public read ingredients') then
    create policy "public read ingredients" on ingredients for select using (true);
  end if;
  if not exists (select 1 from pg_policies where tablename = 'product_ingredients' and policyname = 'public read product_ingredients') then
    create policy "public read product_ingredients" on product_ingredients for select using (true);
  end if;
end $$;
