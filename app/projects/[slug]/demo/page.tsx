import ProjectDemo from "../../../ProjectDemo";

export default async function ProjectDemoPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  return <ProjectDemo slug={slug} />;
}
