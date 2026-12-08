import Link from "next/link";

const FEATURES = [
  {
    icon: "✦",
    title: "Trợ lý AI tư vấn",
    text: "Kể về làn da của bạn, trợ lý gợi ý khung routine phù hợp và giải thích vì sao.",
    href: "/ai",
    cta: "Trò chuyện với AI",
  },
  {
    icon: "▤",
    title: "Build routine",
    text: "Chọn từ kho sản phẩm có bán ở Việt Nam, sắp xếp thành routine sáng và tối.",
    href: "/builder",
    cta: "Bắt đầu build",
  },
  {
    icon: "◎",
    title: "Chấm điểm tức thì",
    text: "Độ hợp da, kích ứng, xung đột hoạt chất, thứ tự các bước và ngân sách, cập nhật ngay khi bạn đổi một món.",
    href: "/builder",
    cta: "Xem cách chấm",
  },
  {
    icon: "▦",
    title: "Kho sản phẩm",
    text: "Tra cứu sản phẩm có bán ở Việt Nam: hoạt chất, thành phần cần lưu ý và giá tham khảo.",
    href: "/products",
    cta: "Xem kho sản phẩm",
  },
  {
    icon: "◍",
    title: "Hồ sơ da của bạn",
    text: "Lưu loại da, mối lo và ngân sách vào tài khoản, mở trên máy nào cũng còn.",
    href: "/account",
    cta: "Mở tài khoản",
  },
];

const STEPS = [
  { title: "Kể về làn da", text: "Làm quiz 1 phút hoặc trò chuyện với trợ lý AI." },
  { title: "Nhận khung routine", text: "Các bước sáng, tối và hoạt chất nên tìm." },
  { title: "Chọn sản phẩm", text: "Lấp từng bước bằng sản phẩm hợp túi tiền." },
  { title: "Xem điểm và sửa", text: "Mỗi cảnh báo kèm lý do và cách điều chỉnh." },
];

export default function Home() {
  return (
    <div className="home stack">
      <section className="home-hero">
        <div className="home-hero-text">
          <span className="eyebrow">Skincare cho người Việt</span>
          <h1>Routine chăm da hợp với chính bạn, không phải với người khác</h1>
          <p className="lead muted">
            SkinRoutine giúp bạn hiểu làn da, chọn sản phẩm có bán ở Việt Nam và biết ngay routine của mình hợp đến
            đâu, trước khi mua.
          </p>
          <div className="row" style={{ flexWrap: "wrap" }}>
            <Link href="/ai" className="btn btn-primary btn-lg">
              Hỏi trợ lý AI
            </Link>
            <Link href="/builder" className="btn btn-lg">
              Tự build routine
            </Link>
          </div>
        </div>
        <div className="home-hero-visual card" aria-hidden="true">
          <div className="mock-score">
            <div className="score-ring" style={{ ["--value" as string]: 88, ["--color" as string]: "var(--good)" }}>
              <span>88</span>
            </div>
            <div>
              <strong>Rất phù hợp</strong>
              <div className="small muted">Routine sáng · 4 bước</div>
            </div>
          </div>
          <ul className="mock-steps">
            <li><span>1</span>Sữa rửa mặt dịu nhẹ</li>
            <li><span>2</span>Serum niacinamide</li>
            <li><span>3</span>Kem dưỡng ẩm</li>
            <li><span>4</span>Kem chống nắng</li>
          </ul>
        </div>
      </section>

      <section aria-labelledby="features-heading">
        <h2 id="features-heading" className="section-title">Bạn làm được gì với SkinRoutine</h2>
        <div className="feature-grid">
          {FEATURES.map((f) => (
            <article key={f.title} className="card feature">
              <div className="feature-icon" aria-hidden="true">
                {f.icon}
              </div>
              <h3>{f.title}</h3>
              <p className="small muted">{f.text}</p>
              <Link href={f.href} className="feature-link">
                {f.cta} →
              </Link>
            </article>
          ))}
        </div>
      </section>

      <section aria-labelledby="how-heading">
        <h2 id="how-heading" className="section-title">Cách hoạt động</h2>
        <ol className="how-steps">
          {STEPS.map((s, i) => (
            <li key={s.title} className="card">
              <div className="step-num">{i + 1}</div>
              <h3>{s.title}</h3>
              <p className="small muted">{s.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="home-cta card">
        <div>
          <h2>Sẵn sàng bắt đầu?</h2>
          <p className="muted" style={{ margin: 0 }}>
            Tạo tài khoản miễn phí để lưu hồ sơ da và routine của bạn.
          </p>
        </div>
        <Link href="/login?mode=register" className="btn btn-primary btn-lg">
          Tạo tài khoản
        </Link>
      </section>
    </div>
  );
}
