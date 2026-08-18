export const fallbackPosts = [
  {
    id: "demo-1",
    slug: "from-software-engineer-to-ml-engineer",
    title: "From software engineer to ML engineer: the systems advantage",
    excerpt: "Why APIs, databases, testing, and deployment discipline are not background skills in machine learning - they are the path from an experiment to a product.",
    content_html: `<p>Machine learning work often begins in a notebook, but its value begins when another person can use it reliably. My software engineering background shapes how I approach that transition.</p><h2>The model is one component</h2><p>A useful ML product also needs dependable data contracts, reproducible training, observable inference, and an interface that makes uncertainty understandable. Those concerns are not separate from modeling; they determine whether a model survives contact with production.</p><blockquote>Good ML engineering turns uncertainty into a system people can inspect, operate, and improve.</blockquote><h2>A practical delivery loop</h2><ol><li>Frame the decision the product should improve.</li><li>Establish a simple baseline and measurable acceptance criteria.</li><li>Build the smallest reliable data and inference path.</li><li>Observe real usage and retrain only when evidence supports it.</li></ol><h2>A small API contract</h2><pre><code class="language-python">@app.post("/predict")
async def predict(payload: PredictionRequest):
    features = pipeline.transform(payload)
    score = model.predict_proba(features)[0, 1]
    return {"score": score, "model_version": MODEL_VERSION}</code></pre><p>The code is short. The difficult engineering work is making every assumption around it explicit.</p>`,
    featured_image: "",
    tags: ["ML Engineering", "Software Engineering"],
    status: "published",
    published_at: "2026-08-12T08:00:00Z",
    updated_at: "2026-08-12T08:00:00Z",
    reading_minutes: 4,
    like_count: 18,
    comment_count: 3,
    views: 246,
  },
  {
    id: "demo-2",
    slug: "honest-forecasting-baselines",
    title: "Forecasting honestly: why the baseline belongs on the dashboard",
    excerpt: "A predicted line is not evidence of skill. Chronological tests and naive baselines make financial ML results more useful - and much harder to exaggerate.",
    content_html: `<p>Time-series charts can look convincing even when the model has learned nothing useful. The fastest defense is to place the forecast beside the simplest defensible baseline.</p><h2>What the test must preserve</h2><table><thead><tr><th>Risk</th><th>Control</th><th>Question</th></tr></thead><tbody><tr><td>Future leakage</td><td>Chronological split</td><td>Did training see information from the test period?</td></tr><tr><td>Easy price levels</td><td>Last-value baseline</td><td>Does the model beat simply carrying the last price forward?</td></tr><tr><td>Regime dependence</td><td>Rolling evaluation</td><td>Does performance survive changing volatility?</td></tr></tbody></table><p>When the baseline wins, the dashboard should say so. That result is not a product failure; it is useful evidence about what should not be deployed.</p>`,
    featured_image: "",
    tags: ["Forecasting", "Evaluation"],
    status: "published",
    published_at: "2026-08-05T08:00:00Z",
    updated_at: "2026-08-05T08:00:00Z",
    reading_minutes: 3,
    like_count: 11,
    comment_count: 1,
    views: 174,
  },
];

export const fallbackComments = [
  {
    id: "demo-comment-1",
    name: "Amina",
    body: "The point about deployment discipline being part of ML engineering really resonates. How do you decide when a notebook is ready to become a service?",
    created_at: "2026-08-14T10:30:00Z",
    like_count: 4,
    liked: false,
    replies: [
      { id: "demo-comment-2", name: "Portfolio author", body: "I look for a stable decision target, a baseline worth beating, and at least one real user workflow. Without those, a service usually adds infrastructure before it adds value.", created_at: "2026-08-14T12:10:00Z", like_count: 6, liked: false, replies: [] },
    ],
  },
];
