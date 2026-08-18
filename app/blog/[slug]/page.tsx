import type { Metadata } from "next";
import BlogPost from "../../BlogPost";

export const metadata: Metadata = {
  title: "Field Note | Machine Learning Engineer Portfolio",
};

export default async function BlogArticlePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <BlogPost slug={slug} />;
}
