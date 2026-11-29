"""Seed platform knowledge base, companies, roles, templates, and RAG documents."""

from typing import Optional

from platform_core.models import Company, JobRole, PlatformResource, TestTemplate
from .ingestion import index_document


def seed_companies_and_roles(persist_dir: Optional[str] = None) -> dict:
    companies_data = [
        {
            "name": "Google",
            "industry": "Technology",
            "description": "Search, Cloud, AI, and large-scale distributed systems.",
            "interview_style": "Focuses on algorithms, system scalability, clean coding, edge cases, and Googleyness behavioral signals.",
        },
        {
            "name": "Amazon",
            "industry": "Cloud & E-Commerce",
            "description": "AWS cloud infrastructure, retail platforms, and logistics.",
            "interview_style": "Heavily emphasizes Amazon Leadership Principles (Customer Obsession, Ownership, Dive Deep) using STAR stories plus scalable backend design.",
        },
        {
            "name": "Microsoft",
            "industry": "Enterprise & Cloud",
            "description": "Azure, developer tools, productivity software, and AI.",
            "interview_style": "Evaluates collaborative problem solving, growth mindset, data structures, and maintainable object-oriented design.",
        },
        {
            "name": "TCS / Infosys",
            "industry": "IT Services",
            "description": "Enterprise consulting, software engineering, and digital transformation.",
            "interview_style": "Evaluates core CS fundamentals (DBMS, SQL, OOP, OS), aptitude, project explanation, and adaptability.",
        },
        {
            "name": "Startup / Product",
            "industry": "High-Growth Tech",
            "description": "Fast-paced product engineering teams.",
            "interview_style": "Evaluates practical full-stack ownership, trade-offs, shipping speed, debugging, and end-to-end project depth.",
        },
    ]

    companies = {}
    for item in companies_data:
        comp, _ = Company.objects.update_or_create(
            name=item["name"],
            defaults={
                "industry": item["industry"],
                "description": item["description"],
                "interview_style": item["interview_style"],
                "is_active": True,
            },
        )
        companies[comp.name] = comp

    roles_data = [
        {
            "title": "Software Engineer",
            "key_skills": "Python, Java, Data Structures, Algorithms, REST APIs, SQL, System Design",
            "description": "Build and scale backend/full-stack services, APIs, and distributed applications.",
        },
        {
            "title": "Full Stack Developer",
            "key_skills": "React, JavaScript, TypeScript, Django, Node.js, PostgreSQL, Docker",
            "description": "Design responsive frontend interfaces and reliable REST/GraphQL backends.",
        },
        {
            "title": "AI / ML Engineer",
            "key_skills": "Python, PyTorch, NLP, RAG, Vector Databases, Scikit-Learn, LLM Evaluation",
            "description": "Develop machine learning pipelines, retrieval-augmented generation, and model evaluation.",
        },
        {
            "title": "Data Analyst",
            "key_skills": "SQL, Python, Pandas, Data Interpretation, Statistics, Visualization",
            "description": "Analyze structured datasets, build KPI dashboards, and communicate actionable insights.",
        },
        {
            "title": "Embedded / IoT Engineer",
            "key_skills": "C, C++, ESP32, Microcontrollers, Sensors, MQTT, I2C, SPI",
            "description": "Architect firmware, sensor integration, telemetry, and hardware-software debugging.",
        },
    ]

    roles = {}
    for item in roles_data:
        role, _ = JobRole.objects.update_or_create(
            title=item["title"],
            defaults={
                "key_skills": item["key_skills"],
                "description": item["description"],
                "is_active": True,
            },
        )
        role.companies.set(list(companies.values()))
        roles[role.title] = role

    # Default test templates
    TestTemplate.objects.get_or_create(
        name="Standard Placement Aptitude",
        defaults={
            "round_type": "aptitude",
            "question_count": 20,
            "duration_minutes": 25,
            "difficulty": "medium",
            "sections": ["quantitative", "logical", "verbal", "data_interpretation"],
            "negative_marking": True,
            "negative_mark_value": 0.25,
        },
    )
    TestTemplate.objects.get_or_create(
        name="Standard Coding Assessment",
        defaults={
            "round_type": "coding",
            "question_count": 3,
            "duration_minutes": 45,
            "difficulty": "medium",
            "sections": ["arrays", "strings", "hashing"],
            "negative_marking": False,
        },
    )

    # Seed platform resources & RAG knowledge base
    kb_docs = [
        (
            "Technical Interview: System Design & Backend Scalability",
            "technical_topic",
            "technical",
            "System Design",
            None,
            None,
            "Discuss horizontal vs vertical scaling, database indexing (B-Tree vs Hash), read replicas, "
            "Redis caching strategies (cache-aside, write-through), rate limiting (token bucket), and REST API idempotency.",
            "https://roadmap.sh/system-design",
        ),
        (
            "Technical Interview: Embedded Systems & IoT Architecture",
            "technical_topic",
            "technical",
            "Embedded IoT",
            None,
            roles.get("Embedded / IoT Engineer"),
            "When evaluating ESP32/microcontroller projects, probe sensor selection rationale, ADC calibration, "
            "I2C/SPI/UART protocols, power management (deep sleep), MQTT/HTTP telemetry, and hardware noise troubleshooting.",
            "https://randomnerdtutorials.com/",
        ),
        (
            "HR Behavioural: STAR Framework Guide",
            "hr_topic",
            "hr",
            "STAR Behavioral Method",
            None,
            None,
            "Strong behavioural answers follow STAR: Situation (concise context), Task (personal responsibility), "
            "Action (concrete steps YOU took, not just the team), and Result (measurable impact and lessons learned). "
            "For hackathons and team conflicts, probe individual ownership and trade-offs.",
            "https://www.themuse.com/advice/star-interview-method",
        ),
        (
            "Aptitude Prep: Quantitative, Logical, Verbal & DI Formulas",
            "aptitude_resource",
            "aptitude",
            "Aptitude Fundamentals",
            None,
            None,
            "Key placement aptitude formulas: Speed = Distance/Time; Profit % = (Profit/CP)*100; "
            "Work rate = 1/days; CI = P(1+r/100)^t - P. In Data Interpretation, approximate ratios before exact division.",
            "https://www.indiabix.com/",
        ),
        (
            "Coding Interview Patterns: Hashing, Two Pointers & Sliding Window",
            "coding_explanation",
            "coding",
            "Algorithms & Data Structures",
            None,
            roles.get("Software Engineer"),
            "Use hash maps to reduce O(n^2) lookup pairs (like Two Sum) to O(n). Use two pointers on sorted arrays "
            "and linked list cycle detection (Floyd's tortoise and hare). Always analyze time and space complexity.",
            "https://neetcode.io/",
        ),
    ]

    indexed_count = 0
    for title, doc_type, round_type, topic, comp, role, content, url in kb_docs:
        PlatformResource.objects.update_or_create(
            title=title,
            defaults={
                "topic": topic,
                "round_type": round_type,
                "company": comp,
                "role": role,
                "url": url,
                "content": content,
                "is_active": True,
            },
        )
        index_document(
            title=title,
            content=content,
            document_type=doc_type,
            source_type="platform_resource",
            source_ref_id=f"kb:{title[:40]}",
            company=comp,
            role=role,
            topic=topic,
            force_reindex=True,
            persist_dir=persist_dir,
        )
        indexed_count += 1

    # Also index company prep & role descriptions
    for comp in companies.values():
        index_document(
            title=f"Company Prep: {comp.name}",
            content=f"Company: {comp.name}\nIndustry: {comp.industry}\nOverview: {comp.description}\nInterview Style: {comp.interview_style}",
            document_type="company_prep",
            source_type="company",
            source_ref_id=f"company:{comp.id}",
            company=comp,
            topic=comp.name,
            force_reindex=True,
            persist_dir=persist_dir,
        )
        indexed_count += 1

    for role in roles.values():
        index_document(
            title=f"Role Guide: {role.title}",
            content=f"Role: {role.title}\nCore Skills: {role.key_skills}\nDescription: {role.description}",
            document_type="role_description",
            source_type="role",
            source_ref_id=f"role:{role.id}",
            role=role,
            topic=role.title,
            force_reindex=True,
            persist_dir=persist_dir,
        )
        indexed_count += 1

    return {"companies": len(companies), "roles": len(roles), "rag_documents_indexed": indexed_count}
