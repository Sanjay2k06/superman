"""Phase 9 & 10 tests: Admin CRUD, bulk CSV upload, RAG monitoring, analytics, flagged interviews, and quota enforcement."""

import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from interviews.models import Interview
from platform_core.models import Subscription
from services.rag.vector_store import reset_chroma_client_cache

User = get_user_model()


class AdminAndQuotaPhase9And10Tests(TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="admin_rag_")
        self.chroma_dir = os.path.join(self.tmp_dir, "chroma")
        os.makedirs(self.chroma_dir, exist_ok=True)
        reset_chroma_client_cache()

        self.student = User.objects.create_user(
            username="student_u", email="stu@example.com", password="Password123!", role="student"
        )
        self.admin = User.objects.create_user(
            username="admin_u", email="adm@example.com", password="Password123!", role="admin", is_staff=True
        )
        self.stu_client = APIClient()
        self.stu_client.force_authenticate(user=self.student)
        self.adm_client = APIClient()
        self.adm_client.force_authenticate(user=self.admin)

    def tearDown(self):
        reset_chroma_client_cache()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_admin_crud_visible_in_student_ui_and_student_forbidden(self):
        with override_settings(CHROMA_PERSIST_DIR=self.chroma_dir):
            # Student cannot access admin endpoints
            self.assertEqual(self.stu_client.get("/api/platform/admin/companies/").status_code, 403)
            self.assertEqual(self.stu_client.get("/api/platform/admin/rag-monitoring/").status_code, 403)
            self.assertEqual(self.stu_client.get("/api/platform/admin/analytics/").status_code, 403)

            # Admin creates company + role
            c_res = self.adm_client.post(
                "/api/platform/admin/companies/",
                {"name": "Stripe", "industry": "Fintech", "description": "Payments", "interview_style": "Practical APIs"},
                format="json",
            )
            self.assertEqual(c_res.status_code, 201)
            comp_id = c_res.data["id"]

            r_res = self.adm_client.post(
                "/api/platform/admin/roles/",
                {"title": "Backend Platform Engineer", "company_ids": [comp_id], "key_skills": "Python, Postgres"},
                format="json",
            )
            self.assertEqual(r_res.status_code, 201)

            # Student setup-options immediately sees Stripe and Backend Platform Engineer
            setup = self.stu_client.get("/api/platform/setup-options/")
            self.assertEqual(setup.status_code, 200)
            self.assertTrue(any(c["name"] == "Stripe" for c in setup.data["companies"]))
            self.assertTrue(any(r["title"] == "Backend Platform Engineer" for r in setup.data["roles"]))

            # Admin adds question + bulk CSV upload
            q_res = self.adm_client.post(
                "/api/platform/admin/questions/",
                {
                    "category": "aptitude",
                    "section": "quantitative",
                    "topic": "Percentages",
                    "text": "What is 25% of 80?",
                    "option_a": "15",
                    "option_b": "20",
                    "option_c": "25",
                    "option_d": "30",
                    "correct_option": "b",
                },
                format="json",
            )
            self.assertEqual(q_res.status_code, 201)

            csv_content = b"category,section,topic,text,option_a,option_b,option_c,option_d,correct_option,difficulty\naptitude,logical,Series,2 4 6 ?,7,8,9,10,b,easy\n"
            csv_file = SimpleUploadedFile("qs.csv", csv_content, content_type="text/csv")
            bulk = self.adm_client.post("/api/platform/admin/questions/bulk-upload/", {"file": csv_file}, format="multipart")
            self.assertEqual(bulk.status_code, 201)
            self.assertEqual(bulk.data["created"], 1)

            # Admin adds coding problem
            prob = self.adm_client.post(
                "/api/platform/admin/coding-problems/",
                {
                    "title": "Multiply Two",
                    "difficulty": "easy",
                    "statement": "Print a * b",
                    "sample_input": "3 4",
                    "sample_output": "12",
                    "test_cases": [
                        {"input_data": "3 4", "expected_output": "12", "is_sample": True, "points": 50},
                        {"input_data": "5 6", "expected_output": "30", "is_sample": False, "points": 50},
                    ],
                },
                format="json",
            )
            self.assertEqual(prob.status_code, 201)

            # Admin updates student subscription session limit to 1 -> enforced on 2nd interview start
            sub = Subscription.get_or_create_for_user(self.student)
            sub_res = self.adm_client.patch(
                f"/api/platform/admin/subscriptions/{sub.id}/",
                {"daily_session_limit": 1},
                format="json",
            )
            self.assertEqual(sub_res.status_code, 200)

            s1 = self.stu_client.post(
                "/api/interviews/start/",
                {"interview_type": "technical", "interactive": False, "question_count": 2},
                format="json",
            )
            self.assertEqual(s1.status_code, 201)
            s2 = self.stu_client.post(
                "/api/interviews/start/",
                {"interview_type": "technical", "interactive": False, "question_count": 2},
                format="json",
            )
            self.assertEqual(s2.status_code, 429)

            # Flag interview + check RAG monitoring & analytics
            iv_id = s1.data["id"]
            flag_res = self.adm_client.patch(
                f"/api/platform/admin/interviews/{iv_id}/flag/",
                {"is_flagged": True, "flag_reason": "Manual audit review"},
                format="json",
            )
            self.assertEqual(flag_res.status_code, 200)
            self.assertTrue(flag_res.data["is_flagged"])

            rag_mon = self.adm_client.get("/api/platform/admin/rag-monitoring/")
            self.assertEqual(rag_mon.status_code, 200)
            self.assertGreaterEqual(rag_mon.data["summary"]["indexed_documents"], 2)

            analytics = self.adm_client.get("/api/platform/admin/analytics/")
            self.assertEqual(analytics.status_code, 200)
            self.assertIn("sessions_per_round", analytics.data)
