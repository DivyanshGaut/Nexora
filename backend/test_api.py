import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Use an isolated temporary SQLite DB during tests
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["NEXORA_DB_PATH"] = str(Path(_TMP_DIR.name) / "test_nexora.db")

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app  # noqa: E402


class NexoraEndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def test_01_health_and_samples(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["status"], "ok")

    def test_02_strong_auth_register_login_logout_and_dashboard_name(self) -> None:
        # Reject weak password
        weak = self.client.post(
            "/api/auth/register",
            json={"full_name": "Divyansh Test", "email": "weak@test.com", "password": "password123"},
        )
        self.assertEqual(weak.status_code, 400)

        # Register with strong password
        reg = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Divyansh Gupta",
                "email": "divyansh.gupta@test.com",
                "password": "StrongPass@2026!",
                "target_role": "Senior NLP & Machine Learning Engineer",
            },
        )
        self.assertEqual(reg.status_code, 201)
        token = reg.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Verify Overview Dashboard returns the logged-in user's exact name
        dash = self.client.get("/api/dashboard", headers=headers)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.get_json()["user"]["full_name"], "Divyansh Gupta")

        # Logout revokes token
        out = self.client.post("/api/auth/logout", headers=headers)
        self.assertEqual(out.status_code, 200)
        me_after = self.client.get("/api/auth/me", headers=headers)
        self.assertEqual(me_after.status_code, 401)

    def test_03_google_signin_and_dashboard_name(self) -> None:
        g_res = self.client.post(
            "/api/auth/google",
            json={
                "google_profile": {
                    "name": "Rohan Kulkarni",
                    "email": "rohan.kulkarni@gmail.com",
                    "sub": "google-test-9911",
                }
            },
        )
        self.assertEqual(g_res.status_code, 200)
        data = g_res.get_json()
        self.assertEqual(data["user"]["full_name"], "Rohan Kulkarni")
        self.assertEqual(data["user"]["auth_provider"], "google")

        dash = self.client.get("/api/dashboard", headers={"Authorization": f"Bearer {data['token']}"})
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.get_json()["user"]["full_name"], "Rohan Kulkarni")

    def test_04_rate_limit_lockout_and_password_reset(self) -> None:
        for _ in range(5):
            r = self.client.post(
                "/api/auth/login",
                json={"email": "alex.morgan@nexora.ai", "password": "WrongPassword1!"},
            )
        locked = self.client.post(
            "/api/auth/login",
            json={"email": "alex.morgan@nexora.ai", "password": "WrongPassword1!"},
        )
        self.assertEqual(locked.status_code, 429)

        # Password reset clears lockout and updates hash
        forgot = self.client.post("/api/auth/forgot-password", json={"email": "alex.morgan@nexora.ai"})
        self.assertEqual(forgot.status_code, 200)
        code = forgot.get_json()["dev_reset_code"]
        reset = self.client.post(
            "/api/auth/reset-password",
            json={"email": "alex.morgan@nexora.ai", "code": code, "new_password": "Nexora@2026New!"},
        )
        self.assertEqual(reset.status_code, 200)
        ok_login = self.client.post(
            "/api/auth/login",
            json={"email": "alex.morgan@nexora.ai", "password": "Nexora@2026New!"},
        )
        self.assertEqual(ok_login.status_code, 200)

    def test_05_resumes_samples_templates_upload_analyze_summarize(self) -> None:
        tok = self.client.post("/api/auth/demo").get_json()["token"]
        headers = {"Authorization": f"Bearer {tok}"}

        # 5 sample resumes
        samples = self.client.get("/api/samples", headers=headers).get_json()["samples"]
        self.assertEqual(len(samples), 5)

        # Download sample PDF
        dl = self.client.get(f"/api/samples/{samples[0]['id']}/download?format=pdf", headers=headers)
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(dl.data.startswith(b"%PDF-1.4"))

        # Upload sample PDF & test parser + NLP
        sample_pdf = Path(__file__).resolve().parent / "sample_resumes" / "sample-ml-nlp-engineer.pdf"
        with sample_pdf.open("rb") as fh:
            up = self.client.post(
                "/api/resumes/upload",
                headers=headers,
                data={"file": (io.BytesIO(fh.read()), "sample-ml-nlp-engineer.pdf")},
                content_type="multipart/form-data",
            )
        self.assertEqual(up.status_code, 201)
        up_json = up.get_json()
        self.assertGreaterEqual(up_json["analysis"]["ats_score"], 75)
        self.assertIn("Python", up_json["analysis"]["extracted_skills"])
        self.assertTrue(len(up_json["nlp_summary"]["executive_summary"]) > 50)

        # Apply template
        tpls = self.client.get("/api/templates", headers=headers).get_json()["templates"]
        self.assertGreaterEqual(len(tpls), 6)
        ap_tpl = self.client.post(
            "/api/templates/executive-minimal/apply",
            headers=headers,
            json={"resume_id": up_json["resume"]["id"]},
        )
        self.assertEqual(ap_tpl.status_code, 200)
        self.assertEqual(ap_tpl.get_json()["resume"]["template_id"], "executive-minimal")

        # Compare & Enhance
        cmp_res = self.client.post(
            "/api/resumes/compare",
            headers=headers,
            json={"resume_a_id": samples[0]["id"], "resume_b_id": samples[2]["id"]},
        )
        self.assertEqual(cmp_res.status_code, 200)
        self.assertIn("deltas", cmp_res.get_json()["comparison"])

        enh_res = self.client.post(
            "/api/resumes/enhance",
            headers=headers,
            json={"bullets": ["Responsible for building APIs", "Helped with UX design"], "target_role": "Senior Engineer"},
        )
        self.assertEqual(enh_res.status_code, 200)
        self.assertEqual(len(enh_res.get_json()["enhanced_bullets"]), 2)

    def test_06_notifications_skill_gaps_and_action_plan(self) -> None:
        tok = self.client.post("/api/auth/demo").get_json()["token"]
        headers = {"Authorization": f"Bearer {tok}"}

        # Notifications include paid courses
        notifs = self.client.get("/api/notifications", headers=headers)
        self.assertEqual(notifs.status_code, 200)
        items = notifs.get_json()["notifications"]
        self.assertGreater(len(items), 0)
        self.assertTrue(any(n.get("course") and n["course"]["sale_price_usd"] > 0 for n in items))

        # Generate new course alerts
        gen = self.client.post("/api/notifications/generate-course-alerts", headers=headers)
        self.assertEqual(gen.status_code, 200)

        # Skill gap analysis & Action plan CRUD
        sg = self.client.get("/api/career/skill-gaps", headers=headers)
        self.assertEqual(sg.status_code, 200)
        self.assertIn("missing_gaps", sg.get_json()["skill_gaps"])

        created = self.client.post(
            "/api/action-plan",
            headers=headers,
            json={"title": "Complete Framer Interactive Prototyping", "skill_tag": "Framer", "priority": "High"},
        )
        self.assertEqual(created.status_code, 201)
        ap_id = created.get_json()["item"]["id"]

        patched = self.client.patch(f"/api/action-plan/{ap_id}", headers=headers, json={"status": "completed"})
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.get_json()["item"]["status"], "completed")

        deleted = self.client.delete(f"/api/action-plan/{ap_id}", headers=headers)
        self.assertEqual(deleted.status_code, 200)

    def test_07_jobs_nlp_and_chatbot(self) -> None:
        tok = self.client.post("/api/auth/demo").get_json()["token"]
        headers = {"Authorization": f"Bearer {tok}"}

        jobs = self.client.get("/api/jobs", headers=headers).get_json()["jobs"]
        self.assertGreaterEqual(len(jobs), 10)
        self.assertIn("reasons", jobs[0])

        jd_cls = self.client.post(
            "/api/jobs/classify-jd",
            headers=headers,
            json={"job_description": "Remote Senior Python ML Engineer building RAG and PyTorch LLM pipelines."},
        )
        self.assertEqual(jd_cls.status_code, 200)
        self.assertEqual(jd_cls.get_json()["classification"]["work_mode"], "Remote")

        sessions = self.client.get("/api/chat/sessions", headers=headers).get_json()["sessions"]
        sid = sessions[0]["id"]
        chat_reply = self.client.post(
            f"/api/chat/sessions/{sid}/messages",
            headers=headers,
            json={"message": "What skills should I learn next?"},
        )
        self.assertEqual(chat_reply.status_code, 200)
        self.assertGreaterEqual(len(chat_reply.get_json()["messages"]), 2)


if __name__ == "__main__":
    unittest.main()
