import { NextResponse, type NextRequest } from "next/server";
import { createAdminClient } from "@/lib/supabase/admin";
import { createClient } from "@/lib/supabase/server";

/**
 * Opens an attachment. The lookup runs as the student, so Row Level Security decides whether
 * they may see it (subscribed groups only); only then is a 2-minute signed URL created.
 */
export async function GET(request: NextRequest, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) return new NextResponse("Not found", { status: 404 });

  const supabase = await createClient();
  const { data: file } = await supabase
    .from("attachments")
    .select("storage_path, file_name")
    .eq("id", id)
    .maybeSingle();
  if (!file?.storage_path) return new NextResponse("Not found", { status: 404 });

  const { data, error } = await createAdminClient()
    .storage.from("attachments")
    .createSignedUrl(file.storage_path, 120, { download: request.nextUrl.searchParams.has("download") ? file.file_name ?? true : false });
  if (error || !data?.signedUrl) return new NextResponse("File unavailable", { status: 502 });
  return NextResponse.redirect(data.signedUrl);
}
