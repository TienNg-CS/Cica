// Vietnamese provinces after the 2025 merger (34 units) and an offline "which province am I in" lookup.
//
// Each former provincial capital (63, plus Phú Quốc) maps to the new province it now belongs to.
// The nearest reference point is used, so results near a border can be off; the person can always edit.
// Coordinates never leave the browser.

import type { Text } from "./i18n";


export const PROVINCES = [
  "Hà Nội",
  "Huế",
  "Hải Phòng",
  "Đà Nẵng",
  "TP. Hồ Chí Minh",
  "Cần Thơ",
  "An Giang",
  "Bắc Ninh",
  "Cà Mau",
  "Cao Bằng",
  "Đắk Lắk",
  "Điện Biên",
  "Đồng Nai",
  "Đồng Tháp",
  "Gia Lai",
  "Hà Tĩnh",
  "Hưng Yên",
  "Khánh Hòa",
  "Lai Châu",
  "Lâm Đồng",
  "Lạng Sơn",
  "Lào Cai",
  "Nghệ An",
  "Ninh Bình",
  "Phú Thọ",
  "Quảng Ngãi",
  "Quảng Ninh",
  "Quảng Trị",
  "Sơn La",
  "Tây Ninh",
  "Thái Nguyên",
  "Thanh Hóa",
  "Tuyên Quang",
  "Vĩnh Long",
] as const;

export type Province = (typeof PROVINCES)[number];

// [latitude, longitude, province it belongs to now] for each former provincial capital.
const REFERENCE_POINTS: [number, number, Province][] = [
  [21.03, 105.85, "Hà Nội"],
  [22.82, 104.98, "Tuyên Quang"], // Hà Giang
  [21.82, 105.21, "Tuyên Quang"],
  [22.67, 106.26, "Cao Bằng"],
  [22.15, 105.83, "Thái Nguyên"], // Bắc Kạn
  [21.59, 105.84, "Thái Nguyên"],
  [22.49, 103.97, "Lào Cai"],
  [21.72, 104.9, "Lào Cai"], // Yên Bái
  [22.4, 103.46, "Lai Châu"],
  [21.39, 103.02, "Điện Biên"],
  [21.33, 103.91, "Sơn La"],
  [21.85, 106.76, "Lạng Sơn"],
  [21.32, 105.4, "Phú Thọ"], // Việt Trì
  [21.31, 105.6, "Phú Thọ"], // Vĩnh Phúc
  [20.82, 105.34, "Phú Thọ"], // Hòa Bình
  [21.27, 106.19, "Bắc Ninh"], // Bắc Giang
  [21.19, 106.08, "Bắc Ninh"],
  [20.95, 107.08, "Quảng Ninh"],
  [20.86, 106.68, "Hải Phòng"],
  [20.94, 106.33, "Hải Phòng"], // Hải Dương
  [20.65, 106.05, "Hưng Yên"],
  [20.45, 106.34, "Hưng Yên"], // Thái Bình
  [20.54, 105.91, "Ninh Bình"], // Hà Nam
  [20.42, 106.17, "Ninh Bình"], // Nam Định
  [20.25, 105.97, "Ninh Bình"],
  [19.81, 105.78, "Thanh Hóa"],
  [18.67, 105.68, "Nghệ An"],
  [18.34, 105.91, "Hà Tĩnh"],
  [17.47, 106.62, "Quảng Trị"], // Quảng Bình
  [16.82, 107.1, "Quảng Trị"],
  [16.46, 107.59, "Huế"],
  [16.05, 108.2, "Đà Nẵng"],
  [15.57, 108.47, "Đà Nẵng"], // Quảng Nam
  [15.12, 108.8, "Quảng Ngãi"],
  [14.35, 108.0, "Quảng Ngãi"], // Kon Tum
  [13.78, 109.22, "Gia Lai"], // Bình Định
  [13.98, 108.0, "Gia Lai"],
  [13.09, 109.3, "Đắk Lắk"], // Phú Yên
  [12.67, 108.04, "Đắk Lắk"],
  [12.24, 109.19, "Khánh Hòa"],
  [11.56, 108.99, "Khánh Hòa"], // Ninh Thuận
  [12.0, 107.69, "Lâm Đồng"], // Đắk Nông
  [11.94, 108.44, "Lâm Đồng"],
  [10.93, 108.1, "Lâm Đồng"], // Bình Thuận
  [11.53, 106.88, "Đồng Nai"], // Bình Phước
  [10.95, 106.82, "Đồng Nai"],
  [11.31, 106.1, "Tây Ninh"],
  [10.54, 106.41, "Tây Ninh"], // Long An
  [10.98, 106.65, "TP. Hồ Chí Minh"], // Bình Dương
  [10.78, 106.7, "TP. Hồ Chí Minh"],
  [10.5, 107.17, "TP. Hồ Chí Minh"], // Bà Rịa - Vũng Tàu
  [10.36, 106.36, "Đồng Tháp"], // Tiền Giang
  [10.46, 105.63, "Đồng Tháp"],
  [10.24, 106.38, "Vĩnh Long"], // Bến Tre
  [10.25, 105.97, "Vĩnh Long"],
  [9.93, 106.35, "Vĩnh Long"], // Trà Vinh
  [10.39, 105.44, "An Giang"],
  [10.01, 105.08, "An Giang"], // Kiên Giang
  [10.23, 103.96, "An Giang"], // Phú Quốc
  [10.03, 105.78, "Cần Thơ"],
  [9.78, 105.47, "Cần Thơ"], // Hậu Giang
  [9.6, 105.97, "Cần Thơ"], // Sóc Trăng
  [9.29, 105.72, "Cà Mau"], // Bạc Liêu
  [9.18, 105.15, "Cà Mau"],
  // Places far from their provincial capital
  [8.68, 106.61, "TP. Hồ Chí Minh"], // Côn Đảo
  [21.53, 107.97, "Quảng Ninh"], // Móng Cái
  [10.38, 104.48, "An Giang"], // Hà Tiên
  [10.7, 105.12, "An Giang"], // Châu Đốc
  [22.18, 102.45, "Điện Biên"], // Mường Nhé
  [8.62, 104.72, "Cà Mau"], // Mũi Cà Mau
];

// Farther than this from every reference point: probably not in Vietnam.
const MAX_DISTANCE_KM = 120;

function distanceKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLon = (lon2 - lon1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(a));
}

/** The province for a coordinate, or null when it is not in (or near) Vietnam. */
export function provinceAt(lat: number, lon: number): Province | null {
  let best: Province | null = null;
  let bestKm = Infinity;
  for (const [pLat, pLon, province] of REFERENCE_POINTS) {
    const km = distanceKm(lat, lon, pLat, pLon);
    if (km < bestKm) {
      bestKm = km;
      best = province;
    }
  }
  return bestKm <= MAX_DISTANCE_KM ? best : null;
}

export type LocateError = "unsupported" | "insecure" | "denied" | "unavailable" | "timeout" | "outside";

export const LOCATE_MESSAGES: Record<LocateError, Text> = {
  unsupported: {
    vi: "Trình duyệt này không hỗ trợ lấy vị trí. Hãy chọn tỉnh/thành bằng tay.",
    en: "This browser cannot share your location. Please pick a province yourself.",
  },
  insecure: {
    vi: "Chỉ lấy được vị trí khi trang mở bằng https hoặc localhost.",
    en: "Location only works when the page is opened over https or on localhost.",
  },
  denied: {
    vi: "Bạn chưa cho phép truy cập vị trí. Bật lại trong cài đặt trình duyệt (biểu tượng ổ khoá cạnh địa chỉ trang).",
    en: "Location access is blocked. Allow it in your browser settings (the lock icon next to the address).",
  },
  unavailable: {
    vi: "Không xác định được vị trí lúc này. Hãy thử lại hoặc chọn bằng tay.",
    en: "Your location is not available right now. Try again or pick a province yourself.",
  },
  timeout: {
    vi: "Lấy vị trí quá lâu. Hãy thử lại hoặc chọn bằng tay.",
    en: "Getting your location took too long. Try again or pick a province yourself.",
  },
  outside: {
    vi: "Vị trí hiện tại không ở Việt Nam. Hãy chọn tỉnh/thành bằng tay.",
    en: "Your current location is outside Vietnam. Please pick a province yourself.",
  },
};

/** Ask the browser for the current position and turn it into a province. */
export function locateProvince(): Promise<Province> {
  return new Promise((resolve, reject) => {
    if (typeof window === "undefined" || !("geolocation" in navigator)) return reject("unsupported" as LocateError);
    if (!window.isSecureContext) return reject("insecure" as LocateError);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const province = provinceAt(pos.coords.latitude, pos.coords.longitude);
        if (province) resolve(province);
        else reject("outside" as LocateError);
      },
      (err) => {
        const code: LocateError =
          err.code === err.PERMISSION_DENIED ? "denied" : err.code === err.TIMEOUT ? "timeout" : "unavailable";
        reject(code);
      },
      // City-level accuracy is enough; a cached position from the last 10 minutes is fine.
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
    );
  });
}
