import ProcedurePage from "@/features/procedures/ProcedurePage";

// /procedures/{slug}: one service's guide.
export default async function ProcedureDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <ProcedurePage key={slug} slug={slug} />;
}
