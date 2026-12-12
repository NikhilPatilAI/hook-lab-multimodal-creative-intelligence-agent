import { ImageResponse } from "next/og";

import { CardImage } from "@/components/share/card-image";
import { fetchPublic } from "@/lib/share-server";

const SIZE = { width: 1080, height: 1920 };

/** The Stories card: a 1080 x 1920 PNG a creator can save and post. */
export async function GET(_request: Request, { params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const report = await fetchPublic(token);
  const image = new ImageResponse(<CardImage report={report} story />, {
    ...SIZE,
    status: report ? 200 : 404,
    headers: {
      "Content-Disposition": 'inline; filename="hooklab-story.png"',
      "Cache-Control": "no-store",
    },
  });
  return image;
}
