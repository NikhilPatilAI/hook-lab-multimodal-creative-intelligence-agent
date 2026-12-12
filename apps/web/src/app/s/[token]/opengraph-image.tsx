import { ImageResponse } from "next/og";

import { CardImage } from "@/components/share/card-image";
import { fetchPublic } from "@/lib/share-server";

export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "A Hook Lab score card";

export default async function Image({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const report = await fetchPublic(token);
  return new ImageResponse(<CardImage report={report} story={false} />, size);
}
