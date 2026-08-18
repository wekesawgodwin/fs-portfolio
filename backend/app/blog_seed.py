from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import BlogComment, BlogPost, PostLike


SAMPLE_POSTS = [
    {
        "slug": "from-software-engineer-to-ml-engineer",
        "title": "From software engineer to ML engineer: the systems advantage",
        "excerpt": "Why APIs, databases, testing, and deployment discipline are the path from an experiment to a product.",
        "content_html": '<p>Machine learning work often begins in a notebook, but its value begins when another person can use it reliably. My software engineering background shapes how I approach that transition.</p><h2>The model is one component</h2><p>A useful ML product also needs dependable data contracts, reproducible training, observable inference, and an interface that makes uncertainty understandable.</p><blockquote>Good ML engineering turns uncertainty into a system people can inspect, operate, and improve.</blockquote><h2>A practical delivery loop</h2><ol><li>Frame the decision the product should improve.</li><li>Establish a simple baseline.</li><li>Build the smallest reliable inference path.</li><li>Observe real usage.</li></ol><h2>A small API contract</h2><pre><code class="language-python">@app.post("/predict")\nasync def predict(payload: PredictionRequest):\n    score = model.predict_proba(payload.features)[0, 1]\n    return {"score": score, "model_version": MODEL_VERSION}</code></pre>',
        "tags": ["ML Engineering", "Software Engineering"],
        "status": "published",
        "reading_minutes": 4,
        "published_at": datetime(2026, 8, 12, 8, 0, tzinfo=timezone.utc),
    },
    {
        "slug": "honest-forecasting-baselines",
        "title": "Forecasting honestly: why the baseline belongs on the dashboard",
        "excerpt": "Chronological tests and naive baselines make financial ML results more useful—and harder to exaggerate.",
        "content_html": '<p>Time-series charts can look convincing even when the model has learned nothing useful. The fastest defense is to place the forecast beside a defensible baseline.</p><h2>What the test must preserve</h2><table><thead><tr><th>Risk</th><th>Control</th><th>Question</th></tr></thead><tbody><tr><td>Future leakage</td><td>Chronological split</td><td>Did training see the test period?</td></tr><tr><td>Easy price levels</td><td>Last-value baseline</td><td>Does the model beat carrying the last price forward?</td></tr><tr><td>Regime dependence</td><td>Rolling evaluation</td><td>Does performance survive changing volatility?</td></tr></tbody></table>',
        "tags": ["Forecasting", "Evaluation"],
        "status": "published",
        "reading_minutes": 3,
        "published_at": datetime(2026, 8, 5, 8, 0, tzinfo=timezone.utc),
    },
]


async def seed_blog(session: AsyncSession) -> None:
    if await session.scalar(select(BlogPost.id).limit(1)) is not None:
        return
    posts = [BlogPost(**item) for item in SAMPLE_POSTS]
    session.add_all(posts)
    await session.flush()
    first_comment = BlogComment(
        post_id=posts[0].id,
        name="Amina",
        email="reader@example.com",
        body="How do you decide when a notebook is ready to become a service?",
        status="approved",
    )
    session.add(first_comment)
    await session.flush()
    session.add(BlogComment(
        post_id=posts[0].id,
        parent_id=first_comment.id,
        name="Portfolio author",
        email="admin@example.com",
        body="I look for a stable decision target, a baseline worth beating, and at least one real user workflow.",
        status="approved",
    ))
    session.add_all(PostLike(post_id=posts[0].id, visitor_id=f"seed-{index}") for index in range(6))
