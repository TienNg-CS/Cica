// Prepare a profile picture in the browser: centre-crop to a square, shrink, re-encode as JPEG.
// Re-encoding also drops metadata such as the GPS position phones store in photos.

import { getLang } from "./i18n";

const msg = (vi: string, en: string) => (getLang() === "en" ? en : vi);
const SIZE = 256;
const MAX_INPUT_BYTES = 15 * 1024 * 1024;

export class AvatarError extends Error {}

export async function prepareAvatar(file: File): Promise<Blob> {
  if (!file.type.startsWith("image/")) throw new AvatarError(msg("Hãy chọn một tệp ảnh (JPG, PNG, WebP...).", "Please choose an image file (JPG, PNG, WebP...)."));
  if (file.size > MAX_INPUT_BYTES) throw new AvatarError(msg("Ảnh quá lớn, hãy chọn ảnh dưới 15MB.", "The image is too large; choose one under 15MB."));

  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    throw new AvatarError(msg("Không đọc được ảnh này. Hãy thử ảnh JPG hoặc PNG khác.", "Could not read this image. Try another JPG or PNG."));
  }
  const side = Math.min(bitmap.width, bitmap.height);
  const canvas = document.createElement("canvas");
  canvas.width = SIZE;
  canvas.height = SIZE;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new AvatarError(msg("Trình duyệt không xử lý được ảnh.", "Your browser could not process the image."));
  ctx.fillStyle = "#ffffff"; // transparent PNGs become white, not black
  ctx.fillRect(0, 0, SIZE, SIZE);
  ctx.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, SIZE, SIZE);
  bitmap.close();

  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.86));
  if (!blob) throw new AvatarError(msg("Không nén được ảnh.", "Could not compress the image."));
  return blob;
}
