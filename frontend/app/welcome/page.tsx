// Display serif for the two-tone headlines (Vietnamese glyphs included); only this page uses it.
import "@fontsource/fraunces/300.css";
import "@fontsource/fraunces/400.css";

import type { Metadata } from "next";

import { Landing } from "@/components/landing/Landing";

export const metadata: Metadata = {
  title: "Cica · Hiểu làn da, chọn đúng routine",
  description:
    "Cica chấm điểm routine chăm da theo hồ sơ da của bạn, kiểm tra hoạt chất xung đột và trả lời câu hỏi bằng kiến thức có nguồn. / Cica scores your skincare routine for your skin, checks clashing actives and answers with sourced knowledge.",
};

export default function WelcomePage() {
  return <Landing />;
}
