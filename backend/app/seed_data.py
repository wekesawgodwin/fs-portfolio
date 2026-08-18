import json
from pathlib import Path


PROJECT_DATA = json.loads((Path(__file__).with_name("project_data.json")).read_text(encoding="utf-8"))


SEED_DATA = {
    "profile": {
        "name": "Your Name",
        "role": "Machine Learning Engineer",
        "location": "Nairobi, Kenya · Open to remote",
        "email": "hello@yourdomain.dev",
        "availability": "Available for ML engineering opportunities",
        "headline": "I build software that learns — and systems that last.",
        "summary": "Machine learning engineer with a software engineering foundation, focused on turning experiments into reliable, useful products. I bring production-minded engineering to every model, pipeline, and interface I build.",
        "short_bio": "My route into machine learning began with software engineering: APIs, databases, deployment, and the discipline of shipping dependable systems. Today, I apply that foundation to intelligent products—from computer vision to forecasting and semantic search.",
        "years_engineering": "3+",
        "projects_shipped": "12",
        "technologies": "25+",
    },
    "socials": [
        {"label": "GitHub", "url": "https://github.com/yourusername"},
        {"label": "LinkedIn", "url": "https://linkedin.com/in/yourusername"},
    ],
    "principles": [
        {"number": "01", "title": "Engineer the whole system", "text": "A model is only valuable when the surrounding data, APIs, tests, and observability are dependable."},
        {"number": "02", "title": "Start with the user", "text": "I choose metrics and architecture based on the decision the product needs to improve—not novelty."},
        {"number": "03", "title": "Make learning visible", "text": "Clear experiments, honest trade-offs, and documented results turn project work into repeatable engineering knowledge."},
    ],
    "experiences": [
        {
            "period": "2023 — Present",
            "role": "Software Engineer",
            "company": "Company Name",
            "location": "Nairobi / Remote",
            "summary": "Built reliable backend services and user-facing features while strengthening the engineering foundations now applied to machine learning systems.",
            "achievements": [
                "Designed and maintained REST APIs, relational data models, and asynchronous workflows.",
                "Improved delivery quality through automated testing, containerized development, and code review.",
                "Collaborated across product and engineering to translate ambiguous needs into shipped features.",
            ],
            "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "React"],
        },
        {
            "period": "2021 — 2023",
            "role": "Junior Software Engineer",
            "company": "Previous Company",
            "location": "Nairobi, Kenya",
            "summary": "Developed full-stack product features and learned to treat maintainability, performance, and user experience as one engineering problem.",
            "achievements": [
                "Delivered reusable frontend components and integrated them with documented APIs.",
                "Diagnosed production issues using logs, metrics, and structured root-cause analysis.",
            ],
            "technologies": ["JavaScript", "React", "Python", "SQL", "Git"],
        },
    ],
    "projects": PROJECT_DATA,
    "skill_groups": [
        {"title": "Machine learning", "caption": "From problem framing to evaluation", "skills": ["PyTorch", "scikit-learn", "Feature engineering", "Model evaluation", "Computer vision", "NLP", "Time series"]},
        {"title": "ML systems", "caption": "Making models useful in production", "skills": ["FastAPI", "MLflow", "Docker", "CI/CD", "Monitoring", "Experiment tracking", "Batch pipelines"]},
        {"title": "Software engineering", "caption": "The foundation underneath", "skills": ["Python", "JavaScript", "React", "PostgreSQL", "REST APIs", "Testing", "Git"]},
        {"title": "Cloud & data", "caption": "Reliable paths from raw data to decisions", "skills": ["AWS", "SQL", "pgvector", "Pandas", "Airflow", "Linux", "Data modeling"]},
    ],
    "education": [
        {"period": "2024", "qualification": "Machine Learning Specialization", "institution": "Institution / Learning Platform", "detail": "Supervised learning, neural networks, unsupervised learning, and ML system design."},
        {"period": "2021", "qualification": "B.Sc. in Computer Science", "institution": "University Name", "detail": "Software engineering, algorithms, databases, distributed systems, and applied mathematics."},
    ],
}
