// Shrink a product photo in the browser before it is sent to read the label:
// long side at most 1600px, re-encoded as JPEG (which also drops GPS and other metadata).

import { getLang } from "./i18n";

const msg = (vi: string, en: string) => (getLang() === "en" ? en : vi);
const MAX_SIDE = 1600;
const QUALITY = 0.85;
const MAX_INPUT_BYTES = 25 * 1024 * 1024;

export class PhotoError extends Error {}

export async function preparePhoto(file: File): Promise<Blob> {
  if (!file.type.startsWith("image/")) throw new PhotoError(msg("Hãy chọn một tệp ảnh (JPG, PNG, WebP...).", "Please choose an image file (JPG, PNG, WebP...)."));
  if (file.size > MAX_INPUT_BYTES) throw new PhotoError(msg("Ảnh quá lớn, hãy chọn ảnh dưới 25MB.", "The image is too large; choose one under 25MB."));

  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    // e.g. HEIC photos from iPhones in browsers that cannot decode them.
    throw new PhotoError(
      msg(
        "Không đọc được ảnh này (ảnh HEIC chẳng hạn). Hãy chụp lại hoặc chọn ảnh JPG/PNG.",
        "Could not read this image (a HEIC photo, for example). Take it again or choose a JPG/PNG.",
      ),
    );
  }
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const width = Math.max(1, Math.round(bitmap.width * scale));
  const height = Math.max(1, Math.round(bitmap.height * scale));
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new PhotoError(msg("Trình duyệt không xử lý được ảnh.", "Your browser could not process the image."));
  ctx.fillStyle = "#ffffff"; // transparent PNGs become white, not black
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();

  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", QUALITY));
  if (!blob) throw new PhotoError(msg("Không nén được ảnh.", "Could not compress the image."));
  return blob;
}
