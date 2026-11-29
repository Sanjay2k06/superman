"""Non-destructive command to populate 3-level Coding (78 problems) and Aptitude (4x3 levels) question banks."""

import io
import contextlib
from collections import Counter

from django.core.management.base import BaseCommand
from django.db.models import Count

from coding.curriculum import ALL_CODING_PROBLEMS
from coding.models import CodingProblem, CodingTestCase
from tests_module.curriculum import ALL_APTITUDE_EXPANSION_QUESTIONS
from tests_module.models import Question, TestCategory


def _verify_python_ref(slug: str, code: str, cases: list) -> list[str]:
    errors = []
    if not code:
        return [f"{slug}: missing python reference solution"]
    compiled = compile(code, f"<ref:{slug}>", "exec")
    for idx, (inp, exp, _, _) in enumerate(cases, 1):
        stdin_buf = io.StringIO(inp + ("\n" if not inp.endswith("\n") else ""))
        stdout_buf = io.StringIO()
        ns = {"__name__": "__main__"}
        try:
            with contextlib.redirect_stdout(stdout_buf):
                import sys
                old_stdin = sys.stdin
                sys.stdin = stdin_buf
                try:
                    exec(compiled, ns)
                finally:
                    sys.stdin = old_stdin
            actual = stdout_buf.getvalue().strip()
            if actual != str(exp).strip():
                errors.append(f"{slug} case #{idx}: expected {exp!r}, got {actual!r}")
        except Exception as exc:
            errors.append(f"{slug} case #{idx}: raised {exc}")
    return errors


class Command(BaseCommand):
    help = "Non-destructively populate 3-level Coding (26/26/26) and Aptitude (4x12/12/12) question banks."

    def handle(self, *args, **options):
        verify_errors = []
        created_coding = 0
        updated_coding = 0

        for pdata in ALL_CODING_PROBLEMS:
            py_ref = (pdata.get("reference_solution") or {}).get("python", "")
            verify_errors.extend(_verify_python_ref(pdata["slug"], py_ref, pdata["test_cases"]))

            prob, created = CodingProblem.objects.update_or_create(
                slug=pdata["slug"],
                defaults={
                    "title": pdata["title"],
                    "difficulty": pdata["difficulty"],
                    "topic": pdata["topic"],
                    "statement": pdata["statement"],
                    "constraints": pdata["constraints"],
                    "input_format": pdata["input_format"],
                    "output_format": pdata["output_format"],
                    "sample_input": pdata["sample_input"],
                    "sample_output": pdata["sample_output"],
                    "starter_code": pdata["starter_code"],
                    "hint_1": pdata["hint_1"],
                    "hint_2": pdata["hint_2"],
                    "hint_3": pdata["hint_3"],
                    "reference_solution": pdata["reference_solution"],
                    "is_active": True,
                },
            )
            if created:
                created_coding += 1
            else:
                updated_coding += 1

            prob.test_cases.all().delete()
            for order_idx, (inp, out, is_sample, pts) in enumerate(pdata["test_cases"]):
                CodingTestCase.objects.create(
                    problem=prob,
                    input_data=inp,
                    expected_output=out,
                    is_sample=is_sample,
                    points=pts,
                    order=order_idx,
                )

        if verify_errors:
            self.stderr.write(self.style.WARNING(f"Ref verification warnings ({len(verify_errors)}):"))
            for err in verify_errors[:10]:
                self.stderr.write(f"  - {err}")
        else:
            self.stdout.write(self.style.SUCCESS(f"All {len(ALL_CODING_PROBLEMS)} coding problems verified against reference solutions."))

        apt_cat, _ = TestCategory.objects.get_or_create(name="aptitude")
        created_apt = 0
        updated_apt = 0
        for qdata in ALL_APTITUDE_EXPANSION_QUESTIONS:
            existing = Question.objects.filter(category=apt_cat, text=qdata["text"]).first()
            if existing:
                changed = False
                if not existing.explanation and qdata.get("explanation"):
                    existing.explanation = qdata["explanation"]
                    changed = True
                if qdata.get("supporting_data") and not existing.supporting_data:
                    existing.supporting_data = qdata["supporting_data"]
                    changed = True
                if changed:
                    existing.save()
                    updated_apt += 1
            else:
                Question.objects.create(
                    category=apt_cat,
                    section=qdata["section"],
                    topic=qdata["topic"],
                    text=qdata["text"],
                    option_a=qdata["a"],
                    option_b=qdata["b"],
                    option_c=qdata["c"],
                    option_d=qdata["d"],
                    correct_option=qdata["correct"],
                    explanation=qdata.get("explanation", ""),
                    supporting_data=qdata.get("supporting_data") or {},
                    difficulty=qdata["difficulty"],
                    is_active=True,
                )
                created_apt += 1

        coding_counts = dict(
            CodingProblem.objects.filter(is_active=True)
            .values_list("difficulty")
            .annotate(c=Count("id"))
        )
        apt_counts = list(
            Question.objects.filter(category=apt_cat, is_active=True)
            .values("section", "difficulty")
            .annotate(count=Count("id"))
            .order_by("section", "difficulty")
        )
        self.stdout.write(self.style.SUCCESS(
            f"Coding: +{created_coding} created, {updated_coding} updated -> totals={coding_counts}"
        ))
        self.stdout.write(self.style.SUCCESS(
            f"Aptitude: +{created_apt} created, {updated_apt} updated -> breakdown={apt_counts}"
        ))
