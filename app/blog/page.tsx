import type { Metadata } from "next";
import BlogIndex from "../BlogIndex";

export const metadata: Metadata = {
  title: "Field Notes | Machine Learning Engineer Portfolio",
  description: "Practical writing on machine learning engineering, reliable software, and honest model evaluation.",
};

export default function BlogPage() {
  return <BlogIndex />;
}
