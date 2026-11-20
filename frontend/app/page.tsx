import Link from "next/link";

export default function Home() {
  return (
    <>
      <section className="hero">
        <div>
          <h1>Routine skincare hợp với làn da của bạn</h1>
          <p className="muted">
            Chọn sản phẩm có bán ở Việt Nam, sắp thành routine sáng và tối, rồi xem điểm ngay: độ hợp da, kích ứng,
            xung đột hoạt chất, thứ tự các bước và ngân sách. Đổi một món hay đổi profile, điểm cập nhật tức thì.
          </p>
          <div className="row" style={{ marginTop: 16, flexWrap: "wrap" }}>
            <Link href="/quiz" className="btn btn-primary">
              Làm quiz da (1 phút)
            </Link>
            <Link href="/builder" className="btn">
              Vào thẳng công cụ build
            </Link>
          </div>
        </div>
        <div className="card">
          <h2>Điểm được chấm thế nào?</h2>
          <ul className="small muted" style={{ paddingLeft: 18, margin: 0 }}>
            <li>Độ hợp với loại da, độ nhạy cảm và mối lo của bạn</li>
            <li>Tổng mức kích ứng mỗi buổi so với ngưỡng của bạn</li>
            <li>Xung đột hoạt chất (retinoid, AHA/BHA, vitamin C, BPO...)</li>
            <li>Đủ bước: làm sạch, dưỡng ẩm, chống nắng</li>
            <li>Thứ tự các bước và ngân sách</li>
          </ul>
        </div>
      </section>

      <section className="steps">
        <div className="card">
          <div className="step-num">1</div>
          <h3>Tạo profile da</h3>
          <p className="small muted">Làm quiz ngắn, hoặc nhận khung routine từ trợ lý tư vấn.</p>
        </div>
        <div className="card">
          <div className="step-num">2</div>
          <h3>Build routine</h3>
          <p className="small muted">Tìm sản phẩm, thêm vào buổi sáng hoặc buổi tối, sắp xếp thứ tự.</p>
        </div>
        <div className="card">
          <div className="step-num">3</div>
          <h3>Xem điểm và sửa</h3>
          <p className="small muted">Mỗi cảnh báo đi kèm lý do và cách điều chỉnh.</p>
        </div>
      </section>
    </>
  );
}
