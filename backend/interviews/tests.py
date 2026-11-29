"""Phase 4-6 tests: RAG-grounded Technical & HR AI interviews, dynamic follow-ups, fixed rubrics, and PDF reports."""

import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from interviews.ai_feedback import compute_weighted_overall_score, DEFAULT_TECH_WEIGHTS
from interviews.models import Interview, InterviewReport, SessionMessage
from platform_core.models import Company, JobRole
from resumes.models import Resume, ResumeParsedData
from services.llm import LLMFactory
from services.rag import index_resume_for_rag, seed_companies_and_roles
from services.rag.vector_store import reset_chroma_client_cache

User = get_user_model()


class InterviewsAndRubricPhase4To6Tests(TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="interview_rag_")
        self.chroma_dir = os.path.join(self.tmp_dir, "chroma")
        os.makedirs(self.chroma_dir, exist_ok=True)
        reset_chroma_client_cache()

        self.student = User.objects.create_user(
            username="sanjay_dev", email="sanjay@example.com", password="Password123!"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)

        with override_settings(CHROMA_PERSIST_DIR=self.chroma_dir):
            seed_companies_and_roles(persist_dir=self.chroma_dir)
            self.company = Company.objects.first()
            self.role = JobRole.objects.get(title="Embedded / IoT Engineer")

            self.resume = Resume.objects.create(
                user=self.student,
                original_filename="sanjay_iot.pdf",
                file_type="pdf",
                ai_consent=True,
                is_confirmed=True,
                extracted_name="Sanjay R",
                extracted_skills="ESP32, C++, Python, MQTT, I2C",
                extracted_projects="ESP32 Smart Irrigation Controller using capacitive soil moisture sensors and MQTT telemetry.",
                raw_text="Sanjay R. Built an ESP32 Smart Irrigation Controller with DHT22 and soil moisture sensors. Won 1st prize at Smart City Hackathon 2025.",
            )
            self.parsed = ResumeParsedData.objects.create(
                resume=self.resume,
                full_name="Sanjay R",
                technical_skills="ESP32, MQTT, I2C, Soil Moisture Sensors",
                programming_languages="C++, Python",
                projects="ESP32 Smart Irrigation Controller using capacitive soil moisture sensors, DHT22, and MQTT telemetry.",
                achievements="Won 1st prize at Smart City Hackathon 2025 leading a 4-person hardware-software team.",
            )
            index_resume_for_rag(self.resume, parsed_data=self.parsed, persist_dir=self.chroma_dir)

    def tearDown(self):
        reset_chroma_client_cache()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_deterministic_weighted_score_calculation(self):
        dims = {
            "technical_knowledge": 8.0,
            "depth_of_understanding": 7.0,
            "problem_solving": 6.0,
            "communication_clarity": 9.0,
            "resume_project_ownership": 8.0,
        }
        expected = round(80 * 0.30 + 70 * 0.20 + 60 * 0.20 + 90 * 0.15 + 80 * 0.15, 2)
        self.assertEqual(compute_weighted_overall_score(dims, DEFAULT_TECH_WEIGHTS), expected)

    def test_live_rag_grounded_technical_interview_turn_early_stop_and_pdf(self):
        provider = LLMFactory.get_provider(provider_name="groq")
        if not provider.is_configured():
            self.skipTest("GROQ_API_KEY not configured.")

        with override_settings(CHROMA_PERSIST_DIR=self.chroma_dir):
            # 1. Start Technical interview
            start_res = self.client.post(
                "/api/interviews/start/",
                {
                    "interview_type": "technical",
                    "company_id": self.company.id,
                    "role_id": self.role.id,
                    "resume_id": self.resume.id,
                    "experience_level": "fresher",
                    "difficulty": "medium",
                    "question_count": 3,
                    "duration_minutes": 15,
                    "interactive": True,
                },
                format="json",
            )
            self.assertEqual(start_res.status_code, 201, start_res.data)
            interview_id = start_res.data["id"]
            self.assertEqual(len(start_res.data["responses"]), 1)

            # 2. Submit Turn 1 answer mentioning ESP32 and MQTT -> dynamic follow-up/next question
            turn1 = self.client.post(
                f"/api/interviews/{interview_id}/turn/",
                {
                    "answer_text": "I built an ESP32 smart irrigation system using capacitive soil moisture sensors over ADC and MQTT over Wi-Fi.",
                    "duration_seconds": 45,
                },
                format="json",
            )
            self.assertEqual(turn1.status_code, 200, turn1.data)
            self.assertFalse(turn1.data["ready_to_complete"])
            self.assertEqual(len(turn1.data["interview"]["responses"]), 2)
            self.assertGreaterEqual(SessionMessage.objects.filter(interview_id=interview_id).count(), 3)

            # 3. Early termination -> partial report with fixed rubric & PDF export
            comp_res = self.client.post(
                f"/api/interviews/{interview_id}/complete/",
                {"duration_seconds": 90, "early_termination": True},
                format="json",
            )
            self.assertEqual(comp_res.status_code, 200, comp_res.data)
            self.assertEqual(comp_res.data["status"], "partial")
            report = comp_res.data["report"]
            self.assertTrue(report["is_partial"])
            self.assertIn("technical_knowledge", report["dimension_scores"])
            self.assertGreaterEqual(len(report["strengths"]), 3)
            self.assertGreaterEqual(len(report["weaknesses"]), 3)
            self.assertEqual(report["rubric_version"], "rubric_v1")

            # Verify PDF report downloads cleanly
            pdf_res = self.client.get(f"/api/interviews/{interview_id}/report/pdf/")
            self.assertEqual(pdf_res.status_code, 200)
            self.assertTrue(pdf_res.content.startswith(b"%PDF"))

    def test_live_rag_grounded_hr_interview_and_comparison(self):
        provider = LLMFactory.get_provider(provider_name="groq")
        if not provider.is_configured():
            self.skipTest("GROQ_API_KEY not configured.")

        with override_settings(CHROMA_PERSIST_DIR=self.chroma_dir):
            # Create a prior HR interview to test previous attempt score comparison
            Interview.objects.create(
                user=self.student,
                interview_type="hr",
                status="completed",
                overall_score=62.5,
            )

            start_res = self.client.post(
                "/api/interviews/start/",
                {
                    "interview_type": "hr",
                    "company_id": self.company.id,
                    "role_id": self.role.id,
                    "resume_id": self.resume.id,
                    "question_count": 2,
                    "interactive": True,
                },
                format="json",
            )
            self.assertEqual(start_res.status_code, 201, start_res.data)
            interview_id = start_res.data["id"]

            turn1 = self.client.post(
                f"/api/interviews/{interview_id}/turn/",
                {
                    "answer_text": "During the Smart City Hackathon 2025, I led the firmware integration, resolved a sensor calibration dispute, and delivered a working prototype in 24 hours.",
                    "duration_seconds": 40,
                },
                format="json",
            )
            self.assertEqual(turn1.status_code, 200)

            turn2 = self.client.post(
                f"/api/interviews/{interview_id}/turn/",
                {
                    "answer_text": "I want to join this company because of its engineering culture and ownership in IoT systems.",
                    "duration_seconds": 35,
                },
                format="json",
            )
            self.assertEqual(turn2.status_code, 200)
            self.assertTrue(turn2.data["ready_to_complete"])

            comp_res = self.client.post(
                f"/api/interviews/{interview_id}/complete/",
                {"duration_seconds": 120, "early_termination": False},
                format="json",
            )
            self.assertEqual(comp_res.status_code, 200)
            self.assertEqual(comp_res.data["status"], "completed")
            report = comp_res.data["report"]
            self.assertIn("star_structure", report["dimension_scores"])
            self.assertEqual(report["previous_attempt_score"], 62.5)
            self.assertIsNotNone(report["score_delta"])
