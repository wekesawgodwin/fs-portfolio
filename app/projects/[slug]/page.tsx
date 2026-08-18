import ProjectCaseStudy from "../../ProjectCaseStudy";

export default async function ProjectPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  return <ProjectCaseStudy slug={slug} />;
}
