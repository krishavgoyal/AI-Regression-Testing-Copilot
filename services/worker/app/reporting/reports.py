import html
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as PdfImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.engine.models import BugFinding, PageInventory, TestPlan


BRAND = {
    "ink": colors.HexColor("#17202A"),
    "muted": colors.HexColor("#526173"),
    "line": colors.HexColor("#D7DEE8"),
    "panel": colors.HexColor("#F7F8FB"),
    "green": colors.HexColor("#0F9F8D"),
    "red": colors.HexColor("#E85D4F"),
    "amber": colors.HexColor("#F59E0B"),
    "blue": colors.HexColor("#2563EB"),
}


class ReportGenerator:
    def __init__(self, artifact_dir: Path):
        self.artifact_dir = artifact_dir

    def generate(self, run_id: str, target_url: str, plan: TestPlan, inventories: list[PageInventory], bugs: list[BugFinding], auth_result: dict | None = None) -> dict[str, str]:
        report_dir = self.artifact_dir / run_id / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)

        payload = self._payload(run_id, target_url, plan, inventories, bugs, auth_result)
        json_path = report_dir / "regression-report.json"
        xlsx_path = report_dir / "regression-report.xlsx"
        pdf_path = report_dir / "regression-report.pdf"

        json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self._excel(xlsx_path, payload)
        self._pdf(pdf_path, payload)
        return {"json": str(json_path), "xlsx": str(xlsx_path), "pdf": str(pdf_path)}

    def _payload(self, run_id: str, target_url: str, plan: TestPlan, inventories: list[PageInventory], bugs: list[BugFinding], auth_result: dict | None = None) -> dict:
        generated_at = datetime.now(timezone.utc).isoformat()
        page_titles = {item.url: self._display_name(item.url, item.title) for item in inventories}
        issues = self._dedupe_issues([
            self._issue_from_bug(index, bug, target_url, page_titles, generated_at)
            for index, bug in enumerate(bugs, start=1)
        ])

        severity_counts = Counter(issue["severity"] for issue in issues)
        failed_pages = {issue["url"] for issue in issues}
        summary = {
            "pagesTested": len(inventories),
            "pagesPassed": max(len(inventories) - len(failed_pages), 0),
            "pagesFailed": len(failed_pages),
            "criticalBugs": severity_counts.get("Critical", 0),
            "highBugs": severity_counts.get("High", 0),
            "mediumBugs": severity_counts.get("Medium", 0),
            "lowBugs": severity_counts.get("Low", 0),
            "totalIssues": len(issues),
            "overallApplicationHealth": self._health(len(inventories), severity_counts),
        }

        return {
            "report": {
                "name": "AI Regression Testing Copilot QA Report",
                "generatedAt": generated_at,
                "tool": "AI Regression Testing Copilot",
                "branding": {"companyName": "Your Company", "logoPlaceholder": "Company branding placeholder"},
            },
            "run": {
                "id": run_id,
                "targetUrl": target_url,
                "browser": "Chromium via Playwright",
                "environment": "Docker",
                "status": "Fail" if issues else "Pass",
                "testPlan": {"objective": plan.objective, "flows": plan.flows, "risks": plan.risks},
                "authentication": self._auth_summary(auth_result),
            },
            "executiveSummary": summary,
            "severityDistribution": {
                "Critical": severity_counts.get("Critical", 0),
                "High": severity_counts.get("High", 0),
                "Medium": severity_counts.get("Medium", 0),
                "Low": severity_counts.get("Low", 0),
            },
            "issues": issues,
            "pages": [
                {
                    "url": item.url,
                    "name": page_titles.get(item.url, self._page_name(item.url)),
                    "status": "Issues found" if item.url in failed_pages else "Working",
                    "links": len(item.links),
                    "buttons": len(item.buttons),
                    "forms": len(item.forms),
                    "screenshotPath": item.screenshot_path,
                    "fullScreenshotPath": getattr(item, "full_screenshot_path", None),
                    "interactions": [
                        {
                            "label": interaction.get("label", "Interaction"),
                            "status": interaction.get("status", "ok"),
                            "detail": interaction.get("detail", ""),
                            "screenshotPath": interaction.get("screenshot_path"),
                        }
                        for interaction in (getattr(item, "interactions", None) or [])
                    ],
                }
                for item in inventories
            ],
            "recommendations": self._recommendations(summary, issues),
        }

    def _issue_from_bug(
        self,
        index: int,
        bug: BugFinding,
        target_url: str,
        page_titles: dict[str, str],
        timestamp: str,
    ) -> dict:
        evidence = bug.evidence or {}
        url = evidence.get("url") or evidence.get("page_url") or target_url
        severity = self._normalize_severity(bug.severity.value)
        category = evidence.get("category") or self._category(bug)
        title = self._human_title(bug.title, category)
        description = self._human_description(bug, category)
        expected, actual = self._human_expected_actual(bug, category, description)
        impact = self._impact(category, severity)

        return {
            "issueId": f"ISSUE-{index:03d}",
            "page": page_titles.get(url, self._page_name(url)),
            "url": url,
            "severity": severity,
            "priorityScore": severity,
            "category": category,
            "title": title,
            "description": description,
            "whatUserSaw": description,
            "expectedBehaviour": expected,
            "actualBehaviour": actual,
            "impactOnUser": impact,
            "possibleRootCause": self._root_cause(category),
            "suggestedFix": self._suggested_fix(bug, category),
            "confidenceScore": round(float(evidence.get("confidence", 0.82)), 2),
            "timestamp": timestamp,
            "screenshotPath": evidence.get("screenshot_path"),
            "duplicateCount": 1,
        }

    def _dedupe_issues(self, issues: list[dict]) -> list[dict]:
        merged: dict[tuple[str, str, str, str], dict] = {}
        for issue in issues:
            key = (issue["url"], issue["category"], issue["severity"], self._dedupe_text(issue["title"]))
            if key not in merged:
                merged[key] = issue
                continue
            existing = merged[key]
            existing["description"] = f"{existing['description']} This same issue appeared more than once on the page, so duplicate findings were merged into one report entry."
            existing["duplicateCount"] = existing.get("duplicateCount", 1) + 1
        for index, issue in enumerate(merged.values(), start=1):
            issue["issueId"] = f"ISSUE-{index:03d}"
        return list(merged.values())

    def _pdf(self, path: Path, payload: dict) -> None:
        styles = self._styles()
        doc = SimpleDocTemplate(str(path), pagesize=letter, rightMargin=38, leftMargin=38, topMargin=44, bottomMargin=42)
        story = []
        story.extend(self._pdf_cover(payload, styles))
        story.append(PageBreak())
        story.extend(self._pdf_summary(payload, styles))
        story.extend(self._pdf_journey(payload, styles))   # journey starts with PageBreak
        story.extend(self._pdf_issue_summary(payload, styles))
        story.extend(self._pdf_issue_details(payload, styles))
        story.extend(self._pdf_coverage(payload, styles))
        story.extend(self._pdf_final(payload, styles))
        doc.build(story, onFirstPage=self._footer, onLaterPages=self._footer)

    def _pdf_cover(self, payload: dict, styles) -> list:
        run = payload["run"]
        summary = payload["executiveSummary"]
        score = self._health_score(summary)
        meta = [
            ["Website", self._link(run["targetUrl"], run["targetUrl"])],
            ["Testing Date", self._friendly_date(payload["report"]["generatedAt"])],
            ["Website Health Score", f"{score}/100"],
            ["Overall Recommendation", self._overall_recommendation(summary)],
        ]
        table = Table([[self._p(a, styles["CellBold"]), self._p(str(b), styles["Cell"])] for a, b in meta], colWidths=[1.8 * inch, 4.9 * inch])
        table.setStyle(self._table_style())
        return [
            Spacer(1, 0.8 * inch),
            Paragraph("YOUR COMPANY", styles["Brand"]),
            Paragraph("Website QA Report", styles["Title"]),
            Paragraph("Prepared by AI Regression Testing Copilot", styles["Subtitle"]),
            Spacer(1, 0.35 * inch),
            table,
            Spacer(1, 0.35 * inch),
            Paragraph("This report shows only issues that a visitor could see while using the website.", styles["Body"]),
        ]

    def _pdf_summary(self, payload: dict, styles) -> list:
        run = payload["run"]
        summary = payload["executiveSummary"]
        auth = run.get("authentication", {})
        score = self._health_score(summary)

        config_rows = [
            ["Website Tested", self._link(run["targetUrl"], run["targetUrl"])],
            ["Login Provided", "Yes" if auth.get("status") != "guest" else "No"],
            ["Authentication Result", auth.get("display", "Not attempted")],
            ["Browser Used", run.get("browser", "Chromium via Playwright")],
            ["Test Date", self._friendly_date(payload["report"]["generatedAt"])],
        ]
        config_table = Table(
            [[self._p(k, styles["CellBold"]), self._p(str(v), styles["Cell"])] for k, v in config_rows],
            colWidths=[1.8 * inch, 4.9 * inch],
        )
        config_table.setStyle(self._table_style())

        results_rows = [
            ["Website Health Score", f"{score}/100"],
            ["Pages Tested", summary["pagesTested"]],
            ["Critical Issues", summary["criticalBugs"] + summary["highBugs"]],
            ["Medium Issues", summary["mediumBugs"]],
            ["Minor Issues", summary["lowBugs"]],
            ["Overall Recommendation", self._overall_recommendation(summary)],
        ]
        results_table = Table(
            [[self._p(k, styles["CellBold"]), self._p(str(v), styles["Cell"])] for k, v in results_rows],
            colWidths=[1.8 * inch, 4.9 * inch],
        )
        results_table.setStyle(self._table_style())

        return [
            Paragraph("Executive Summary", styles["Heading1"]),
            Paragraph(
                "This summary is written for clients, QA teams, and business users. "
                "It avoids technical logs and focuses on visible website problems.",
                styles["Body"],
            ),
            Spacer(1, 10),
            Paragraph("Test Configuration", styles["Heading2"]),
            config_table,
            Spacer(1, 10),
            Paragraph("Results at a Glance", styles["Heading2"]),
            results_table,
        ]

    def _pdf_issue_summary(self, payload: dict, styles) -> list:
        rows = [["Bug Title", "Page", "Severity", "Why it matters"]]
        for issue in payload["issues"]:
            rows.append([
                self._short(issue["title"], 42),
                self._short(issue["page"], 26),
                self._client_severity(issue["severity"]),
                self._short(issue["impactOnUser"], 58),
            ])
        if len(rows) == 1:
            rows.append(["No visible issues found", "-", "-", "The tested pages looked healthy during this run."])
        table = Table(rows, colWidths=[2.0 * inch, 1.5 * inch, 0.85 * inch, 2.35 * inch], repeatRows=1)
        table.setStyle(self._table_style())
        return [Paragraph("Issue Overview", styles["Heading1"]), table, PageBreak()]

    def _pdf_issue_details(self, payload: dict, styles) -> list:
        story = [Paragraph("Issue Details", styles["Heading1"])]
        if not payload["issues"]:
            return story + [Paragraph("No issues were detected during this run.", styles["Body"])]

        for issue in payload["issues"]:
            header_block = [
                Paragraph(html.escape(issue["title"]), styles["IssueTitle"]),
                self._issue_meta_table(issue, styles),
                Spacer(1, 8),
            ]
            story.append(KeepTogether(header_block))
            screenshot = self._annotated_screenshot(issue.get("screenshotPath"))
            if screenshot:
                story.append(KeepTogether([
                    Paragraph("Screenshot", styles["Heading2"]),
                    self._pdf_screenshot(screenshot),
                    Paragraph(
                        f"Screenshot showing the visible problem on {html.escape(self._short(issue.get('page', 'the page'), 50))}. "
                        "The red border marks the area that was reviewed.",
                        styles["Caption"],
                    ),
                    Spacer(1, 6),
                ]))
            story.append(PageBreak())
        return story

    def _pdf_coverage(self, payload: dict, styles) -> list:
        pages = payload.get("pages", [])
        if not pages:
            return []
        story: list = [
            PageBreak(),
            Paragraph("Pages Tested — Visual Coverage", styles["Heading1"]),
            Paragraph(
                "Every page visited during this test is shown below with a full-page screenshot and the "
                "results of all interactive features that were tested. Each section begins with a header "
                "showing the page name and its working status.",
                styles["Body"],
            ),
            Spacer(1, 10),
        ]

        # Quick-reference index table
        index_rows = [["#", "Page Name", "URL Path", "Status"]]
        for idx, page in enumerate(pages, start=1):
            path_display = urlparse(page["url"]).path or "/"
            index_rows.append([
                str(idx),
                self._short(page["name"], 30),
                self._short(path_display, 32),
                page.get("status", "Working"),
            ])
        overview = Table(index_rows, colWidths=[0.35 * inch, 2.25 * inch, 2.6 * inch, 1.45 * inch], repeatRows=1)
        overview.setStyle(self._table_style())
        story.append(overview)
        story.append(PageBreak())

        for index, page in enumerate(pages, start=1):
            status = page.get("status", "Working")
            status_ok = status.lower() in ("working", "ok", "passed")
            name_display = html.escape(page["name"])

            # ── Dark header band: page number + name on left, status badge on right ──
            band = Table(
                [[
                    self._p(f"{index}.  {name_display}", styles["PageBandName"]),
                    self._p(
                        f"{'●' if status_ok else '✗'}  {html.escape(status)}",
                        styles["PageBandStatus"],
                    ),
                ]],
                colWidths=[5.2 * inch, 1.45 * inch],
            )
            band.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), BRAND["ink"]),
                ("LEFTPADDING", (0, 0), (0, 0), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]))
            story.append(band)

            # URL row
            url_row = Table(
                [[self._p("URL", styles["CellBold"]), self._p(self._link(page["url"], page["url"]), styles["Cell"])]],
                colWidths=[0.65 * inch, 5.95 * inch],
            )
            url_row.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.25, BRAND["line"]),
                ("BACKGROUND", (0, 0), (-1, -1), BRAND["panel"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            story.append(url_row)
            story.append(Spacer(1, 8))

            # ── Full-page screenshot ──
            page_shot = page.get("fullScreenshotPath") or page.get("screenshotPath")
            if self._image_exists(page_shot):
                story.append(KeepTogether([
                    Paragraph("Full Page Screenshot", styles["Heading2"]),
                    self._coverage_image(page_shot),
                    Paragraph(
                        f"Complete view of {name_display} as rendered in the test browser.",
                        styles["Caption"],
                    ),
                ]))

            # ── Interactive features ──
            # Skip interactions on auth/login pages — they show post-redirect content
            # that is already covered in the marketplace/dashboard page section.
            interactions = page.get("interactions", [])
            if interactions and not self._is_auth_url(page["url"]):
                story.append(Spacer(1, 8))
                story.append(Paragraph("Interactive Features Tested", styles["Heading2"]))

                for interaction in interactions:
                    label = interaction.get("label", "Interaction")
                    detail = interaction.get("detail", "")
                    int_status = interaction.get("status", "ok")
                    shot = interaction.get("screenshotPath")

                    passed = int_status == "ok"
                    result_text = (
                        "Passed — the feature returned a complete response."
                        if passed
                        else f"Issue detected — {html.escape(detail)}"
                    )

                    qa_tbl = Table(
                        [
                            [self._p("Feature", styles["CellBold"]), self._p(html.escape(label), styles["Cell"])],
                            [self._p("Result", styles["CellBold"]), self._p(result_text, styles["Cell"])],
                        ],
                        colWidths=[0.65 * inch, 5.95 * inch],
                    )
                    qa_tbl.setStyle(TableStyle([
                        ("GRID", (0, 0), (-1, -1), 0.25, BRAND["line"]),
                        ("BACKGROUND", (0, 0), (-1, -1), BRAND["panel"]),
                        ("LEFTPADDING", (0, 0), (-1, -1), 7),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]))

                    int_block: list = [Spacer(1, 6), qa_tbl]
                    if self._image_exists(shot):
                        int_block.append(self._coverage_image(shot))
                        int_block.append(Paragraph(
                            f"Screenshot of the result for: {html.escape(self._short(label, 80))}",
                            styles["Caption"],
                        ))
                    story.append(KeepTogether(int_block))

            story.append(PageBreak())
        return story

    def _is_auth_url(self, url: str) -> bool:
        path = urlparse(url).path.rstrip("/").lower()
        return path in {"/auth", "/login", "/signin", "/sign-in", "/signup", "/register"}

    def _image_exists(self, path: str | None) -> bool:
        return bool(path) and Path(path).exists()

    def _coverage_image(self, path: str) -> PdfImage:
        width, height = self._fit_image(Path(path), max_width=6.6 * inch, max_height=6.0 * inch)
        return PdfImage(str(path), width=width, height=height)

    def _issue_meta_table(self, issue: dict, styles) -> Table:
        rows = [
            ["Page URL", self._link(issue["url"], issue["url"])],
            ["Bug Title", issue["title"]],
            ["Severity", self._client_severity(issue["severity"])],
            ["What the User Saw", issue["whatUserSaw"]],
            ["Why it Matters", issue["impactOnUser"]],
            ["Suggested Fix", issue["suggestedFix"]],
        ]
        table = Table([[self._p(k, styles["CellBold"]), self._p(str(v), styles["Cell"])] for k, v in rows], colWidths=[1.55 * inch, 5.1 * inch])
        table.setStyle(self._table_style())
        return table

    def _pdf_journey(self, payload: dict, styles) -> list:
        steps = self._build_journey_steps(payload)
        rows: list = [
            [
                self._p("#", styles["CellBold"]),
                self._p("Action Performed", styles["CellBold"]),
                self._p("Outcome", styles["CellBold"]),
            ]
        ]
        for step in steps:
            rows.append([
                self._p(str(step["number"]), styles["Cell"]),
                self._p(html.escape(step["action"]), styles["Cell"]),
                self._p(html.escape(step["result"]), styles["Cell"]),
            ])
        table = Table(rows, colWidths=[0.38 * inch, 3.15 * inch, 3.12 * inch], repeatRows=1)
        table.setStyle(self._table_style())
        return [
            PageBreak(),
            Paragraph("Testing Journey", styles["Heading1"]),
            Paragraph(
                "The table below shows every step the automated tester performed, in the order it happened. "
                "Full-page screenshots and interactive-feature evidence for each step are in the "
                "Pages Tested — Visual Coverage section.",
                styles["Body"],
            ),
            Spacer(1, 10),
            table,
        ]

    def _build_journey_steps(self, payload: dict) -> list[dict]:
        pages = payload.get("pages", [])
        auth = payload["run"].get("authentication", {})

        def path_of(url: str) -> str:
            return urlparse(url).path.rstrip("/").lower()

        AUTH_PATHS = {"/auth", "/login", "/signin", "/sign-in", "/signup", "/register"}
        PUBLIC_PATHS = {
            "", "/about-us", "/about", "/terms", "/privacy",
            "/pricing", "/contact", "/how-it-works", "/benefits",
        }

        steps: list[dict] = []
        n = 1

        # Step: Homepage
        homepage = next((p for p in pages if path_of(p["url"]) == ""), None)
        if homepage:
            steps.append({
                "number": n, "action": "Opened the website homepage",
                "url": homepage["url"],
                "result": "The homepage loaded successfully and was checked for visible problems.",
                "screenshot": homepage.get("fullScreenshotPath") or homepage.get("screenshotPath"),
                "caption": "The homepage as it appeared when the tester first opened the website.",
            })
            n += 1

        # Step: Login page (if in inventory)
        auth_page = next((p for p in pages if path_of(p["url"]) in AUTH_PATHS), None)
        if auth_page:
            steps.append({
                "number": n, "action": "Visited the login page",
                "url": auth_page["url"],
                "result": "The login page was displayed.",
                "screenshot": None,   # Screenshot shows post-auth content — skip to avoid confusion
                "caption": None,
            })
            n += 1

        # Step: Login attempt
        auth_status = auth.get("status", "guest")
        auth_display = auth.get("display", "No login was attempted.")
        steps.append({
            "number": n, "action": "Entered login credentials and clicked Sign In",
            "url": None,
            "result": auth_display,
            "screenshot": None,
            "caption": None,
        })
        n += 1

        # Step: Post-login landing page
        visited: set[str] = set()
        if homepage:
            visited.add(homepage["url"])
        if auth_page:
            visited.add(auth_page["url"])

        landing: dict | None = None
        if auth_status == "success":
            landing = next(
                (p for p in pages if "marketplace" in path_of(p["url"]) or path_of(p["url"]) in ("/dashboard", "/home")),
                None,
            )
            if landing:
                steps.append({
                    "number": n, "action": f"Arrived at the main application area after login",
                    "url": landing["url"],
                    "result": f"Login was successful. The {landing['name']} page was displayed.",
                    "screenshot": landing.get("fullScreenshotPath") or landing.get("screenshotPath"),
                    "caption": f"The {landing['name']} page as it appeared immediately after signing in.",
                })
                n += 1
                visited.add(landing["url"])

                # Steps: AI/chat interactions on the landing page
                for interaction in landing.get("interactions", []):
                    label = interaction.get("label", "Interaction")
                    ok = interaction.get("status", "ok") == "ok"
                    steps.append({
                        "number": n, "action": f"Tested interactive feature: {label}",
                        "url": landing["url"],
                        "result": "The feature returned a complete answer." if ok else f"The feature had a problem: {interaction.get('detail', '')}",
                        "screenshot": interaction.get("screenshotPath"),
                        "caption": f"Result after asking: {self._short(label, 80)}",
                    })
                    n += 1

        # Remaining pages
        for page in pages:
            if page["url"] in visited:
                continue
            p = path_of(page["url"])
            interactions = page.get("interactions", [])
            has_issues = page.get("status", "Working").lower() not in ("working", "ok")
            result_suffix = "" if not has_issues else " Some visible problems were noted."

            if interactions:
                steps.append({
                    "number": n, "action": f"Visited and tested {page['name']}",
                    "url": page["url"],
                    "result": f"Page loaded. Tested {len(interactions)} interactive feature(s).{result_suffix}",
                    "screenshot": interactions[0].get("screenshotPath"),
                    "caption": f"Result of the first interactive test on {page['name']}.",
                })
                n += 1
                # Sub-steps for additional interactions
                for interaction in interactions[1:]:
                    label = interaction.get("label", "Interaction")
                    ok = interaction.get("status", "ok") == "ok"
                    steps.append({
                        "number": n, "action": f"Tested: {label}",
                        "url": page["url"],
                        "result": "Returned a complete answer." if ok else f"Had a problem: {interaction.get('detail', '')}",
                        "screenshot": interaction.get("screenshotPath"),
                        "caption": f"Result after: {self._short(label, 80)}",
                    })
                    n += 1
            else:
                steps.append({
                    "number": n, "action": f"Navigated to {page['name']}",
                    "url": page["url"],
                    "result": f"Page loaded and was checked for visible problems.{result_suffix}",
                    "screenshot": None,
                    "caption": None,
                })
                n += 1
            visited.add(page["url"])

        return steps

    def _journey_image(self, path: str) -> PdfImage:
        """Smaller screenshot for the journey section — leaves room for heading and caption."""
        width, height = self._fit_image(Path(path), max_width=6.6 * inch, max_height=5.0 * inch)
        return PdfImage(str(path), width=width, height=height)

    def _pdf_final(self, payload: dict, styles) -> list:
        story = [Paragraph("Overall Recommendation", styles["Heading1"])]
        story.append(Paragraph(self._overall_recommendation(payload["executiveSummary"]), styles["Body"]))
        story.append(Spacer(1, 10))
        story.append(Paragraph("Next Steps", styles["Heading1"]))
        for item in payload["recommendations"]:
            story.append(Paragraph(f"- {html.escape(item)}", styles["Body"]))
        story.append(Spacer(1, 18))
        story.append(Paragraph("Generated by AI Regression Testing Copilot", styles["Muted"]))
        return story

    def _excel(self, path: Path, payload: dict) -> None:
        wb = Workbook()
        ws = wb.active
        ws.title = "Issues"
        ws.append([
            "Issue ID",
            "Page",
            "URL",
            "Severity",
            "Category",
            "Description",
            "Expected Behaviour",
            "Actual Behaviour",
            "Suggested Fix",
            "Screenshot Path",
            "Timestamp",
        ])
        for issue in payload["issues"]:
            ws.append([
                issue["issueId"],
                issue["page"],
                issue["url"],
                issue["severity"],
                issue["category"],
                issue["description"],
                issue["expectedBehaviour"],
                issue["actualBehaviour"],
                issue["suggestedFix"],
                issue["screenshotPath"] or "",
                issue["timestamp"],
            ])
        self._format_sheet(ws)
        summary = wb.create_sheet("Executive Summary")
        summary.append(["Metric", "Value"])
        for key, value in payload["executiveSummary"].items():
            summary.append([self._label(key), value])
        self._format_sheet(summary)

        coverage = wb.create_sheet("Pages Tested")
        coverage.append(["#", "Page", "URL", "Status", "Interactions Tried", "Screenshot Path"])
        for index, page in enumerate(payload.get("pages", []), start=1):
            interactions = "; ".join(f"{item['label']} -> {item['status']}" for item in page.get("interactions", []))
            coverage.append([
                index,
                page["name"],
                page["url"],
                page.get("status", "Working"),
                interactions,
                page.get("fullScreenshotPath") or page.get("screenshotPath") or "",
            ])
        self._format_sheet(coverage)
        wb.save(path)

    def _format_sheet(self, ws) -> None:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.fill = PatternFill("solid", fgColor="17202A")
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center")
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(max_len + 2, 14), 70)
        if ws.title == "Issues" and ws.max_row > 1:
            ws.conditional_formatting.add("D2:D500", CellIsRule(operator="equal", formula=['"Critical"'], fill=PatternFill("solid", fgColor="F87171")))
            ws.conditional_formatting.add("D2:D500", CellIsRule(operator="equal", formula=['"High"'], fill=PatternFill("solid", fgColor="FB923C")))
            ws.conditional_formatting.add("D2:D500", CellIsRule(operator="equal", formula=['"Medium"'], fill=PatternFill("solid", fgColor="FACC15")))

    def _styles(self):
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name="Brand", parent=styles["Normal"], fontSize=10, leading=12, alignment=TA_CENTER, textColor=BRAND["blue"], fontName="Helvetica-Bold"))
        styles.add(ParagraphStyle(name="Subtitle", parent=styles["Normal"], fontSize=13, leading=18, alignment=TA_CENTER, textColor=BRAND["muted"]))
        styles.add(ParagraphStyle(name="Body", parent=styles["BodyText"], fontSize=9.5, leading=13, textColor=BRAND["ink"]))
        styles.add(ParagraphStyle(name="Muted", parent=styles["BodyText"], fontSize=8, leading=11, textColor=BRAND["muted"]))
        styles.add(ParagraphStyle(name="Cell", parent=styles["BodyText"], fontSize=8.5, leading=11, textColor=BRAND["ink"]))
        styles.add(ParagraphStyle(name="CellBold", parent=styles["Cell"], fontName="Helvetica-Bold"))
        styles.add(ParagraphStyle(name="IssueTitle", parent=styles["Heading2"], fontSize=14, leading=18, textColor=BRAND["ink"], spaceBefore=8, spaceAfter=8))
        styles.add(ParagraphStyle(name="StepTitle", parent=styles["BodyText"], fontSize=10, leading=14,
            fontName="Helvetica-Bold", textColor=BRAND["ink"], spaceBefore=8, spaceAfter=4))
        styles.add(ParagraphStyle(name="Caption", parent=styles["BodyText"], fontSize=7.5, leading=10,
            textColor=BRAND["muted"], spaceBefore=2, spaceAfter=4))
        styles.add(ParagraphStyle(name="Heading2Plain", parent=styles["Heading2"], textColor=BRAND["ink"],
            fontSize=10, leading=14, spaceBefore=6, spaceAfter=2))
        styles.add(ParagraphStyle(name="PageBandName", parent=styles["BodyText"], fontSize=11, leading=14,
            fontName="Helvetica-Bold", textColor=colors.white))
        styles.add(ParagraphStyle(name="PageBandStatus", parent=styles["BodyText"], fontSize=9, leading=12,
            fontName="Helvetica-Bold", textColor=colors.white, alignment=TA_CENTER))
        styles["Title"].fontSize = 24
        styles["Title"].leading = 30
        styles["Title"].textColor = BRAND["ink"]
        styles["Title"].alignment = TA_CENTER
        styles["Heading1"].textColor = BRAND["ink"]
        styles["Heading2"].textColor = BRAND["blue"]
        return styles

    def _table_style(self) -> TableStyle:
        return TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND["ink"]),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.25, BRAND["line"]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BRAND["panel"]]),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])

    def _pdf_screenshot(self, path: Path) -> PdfImage:
        width, height = self._fit_image(path, max_width=6.75 * inch, max_height=4.85 * inch)
        return PdfImage(str(path), width=width, height=height)

    def _fit_image(self, path: Path, max_width: float, max_height: float) -> tuple[float, float]:
        with Image.open(path) as img:
            image_width, image_height = img.size
        ratio = min(max_width / image_width, max_height / image_height)
        return image_width * ratio, image_height * ratio

    def _annotated_screenshot(self, screenshot_path: str | None) -> Path | None:
        if not screenshot_path:
            return None
        source = Path(screenshot_path)
        if not source.exists():
            return None
        target = source.with_name(f"{source.stem}-qa-annotated{source.suffix}")
        try:
            with Image.open(source) as img:
                annotated = img.copy()
                draw = ImageDraw.Draw(annotated)
                width, height = annotated.size
                inset = max(12, min(width, height) // 80)
                draw.rectangle((inset, inset, width - inset, height - inset), outline="red", width=max(6, inset // 2))
                draw.text((inset * 2, inset * 2), "QA Review Area", fill="red")
                annotated.save(target, quality=100)
            return target
        except Exception:
            return source

    def _footer(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(BRAND["muted"])
        canvas.drawString(38, 24, "AI Regression Testing Copilot")
        canvas.drawRightString(letter[0] - 38, 24, f"Page {doc.page}")
        canvas.setStrokeColor(BRAND["line"])
        canvas.line(38, 36, letter[0] - 38, 36)
        canvas.restoreState()

    def _category(self, bug: BugFinding) -> str:
        text = f"{bug.title} {bug.description} {bug.actual_behavior}".lower()
        if "status code" in text or "link" in text or "404" in text:
            return "Broken Link"
        if "auth" in text or "login" in text or "credential" in text:
            return "Functional Bug"
        if "image" in text or "visual" in text or "layout" in text:
            return "Visual Regression"
        if "slow" in text or "timeout" in text or "performance" in text:
            return "Performance"
        if "accessibility" in text or "aria" in text:
            return "Accessibility"
        if "security" in text or "mixed content" in text:
            return "Security Warning"
        return "Functional Bug"

    def _human_title(self, title: str, category: str) -> str:
        if "Authentication flow failed" in title:
            return "Login did not complete successfully"
        if "Page returned failing status code" in title:
            return "A page could not be loaded successfully"
        if "Broken images" in title:
            return "Images did not load correctly"
        if "button" in title.lower() and "timeout" in title.lower():
            return "A button did not respond when clicked"
        return title or category

    def _human_description(self, bug: BugFinding, category: str) -> str:
        title = bug.title.lower()
        if "authentication" in title:
            reason = (bug.evidence or {}).get("auth_reason", "the website did not confirm a signed-in session")
            return f"Login could not be completed because {reason}. A real user may be unable to access account-only pages."
        if category == "Broken Link":
            return "The page returned an unsuccessful response. A user who opens this page or link may see an error instead of the expected content."
        if category == "Visual Regression":
            return "A visual element did not render as expected. Users may see missing images, broken layout, or incomplete page content."
        if "button" in title and "timeout" in title:
            return "A button did not respond after being clicked for several seconds. A user would assume the application has frozen or that their action was ignored."
        if "timeout" in title:
            return "The page took too long to respond during the test. Users may experience the screen as stuck or unreliable."
        return bug.description or "The tested page did not behave as expected from a visitor's point of view."

    def _human_expected_actual(self, bug: BugFinding, category: str, description: str) -> tuple[str, str]:
        expected = bug.expected_behavior or "The page should load and behave reliably for users."
        actual = bug.actual_behavior or description
        if category == "Visual Regression":
            expected = "All visible content should render clearly and consistently."
        elif category == "Functional Bug":
            expected = "The user journey should complete without confusing errors or blocked progress."
        return expected, actual

    def _suggested_fix(self, bug: BugFinding, category: str) -> str:
        if category == "API Failure":
            return "Ensure the visible page content loads correctly and users receive a helpful message if something cannot be displayed."
        if category == "Console Error":
            return "Ensure the affected page interaction works reliably for visitors without visible interruption."
        if category == "Visual Regression":
            return "Verify the missing or broken visual asset, update responsive styling if needed, and capture a new approved screenshot baseline."
        if category == "Broken Link":
            return "Update the broken route or link target and add a link validation check to prevent the issue from returning."
        if category == "Functional Bug":
            return "Reproduce the journey manually, identify the component or validation logic that blocked the user, fix it, and rerun the regression test."
        return bug.recommendation or "Investigate the issue, fix the root cause, and rerun the regression suite."

    def _root_cause(self, category: str) -> str:
        return {
            "UI Bug": "A visible component may have incorrect state, styling, or rendering logic.",
            "Accessibility": "The page may be missing accessible labels, keyboard support, or semantic markup.",
            "Performance": "The page may be waiting on slow scripts, large assets, or delayed network responses.",
            "Broken Link": "The route, redirect, or linked resource may be missing or returning an error.",
            "JavaScript Error": "A visible page interaction may be failing before the user receives feedback.",
            "Console Error": "A visible page interaction may be unstable or incomplete.",
            "API Failure": "The page may not be receiving the content it needs to display a complete experience.",
            "Visual Regression": "An asset, layout rule, or responsive breakpoint may not be rendering correctly.",
            "Responsive Layout": "The layout may not adapt cleanly to the tested viewport.",
            "Functional Bug": "The user flow may be blocked by validation, routing, state, or event-handling logic.",
            "Security Warning": "The page may be loading unsafe content or triggering browser security warnings.",
        }.get(category, "The issue likely comes from a broken page contract or incomplete user flow.")

    def _normalize_severity(self, severity: str) -> str:
        return {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}.get(severity.lower(), "Medium")

    def _health(self, pages: int, counts: Counter) -> str:
        if counts.get("Critical", 0) or counts.get("High", 0) >= 3:
            return "Poor"
        if counts.get("High", 0) or counts.get("Medium", 0) >= max(3, pages):
            return "Fair"
        if counts.get("Medium", 0) or counts.get("Low", 0):
            return "Good"
        return "Excellent"

    def _recommendations(self, summary: dict, issues: list[dict]) -> list[str]:
        if not issues:
            return ["No issues were detected. Save this report as a healthy baseline for future regression comparisons."]
        recommendations = ["Fix Critical and High priority issues before release." if summary["criticalBugs"] or summary["highBugs"] else "Schedule Medium and Low priority issues for the next stabilization pass."]
        recommendations.append("Re-run the regression suite after fixes and compare the new PDF, Excel, and JSON reports.")
        recommendations.append("Use the screenshots in this report as visual evidence during triage.")
        return recommendations

    def _auth_summary(self, auth_result: dict | None) -> dict:
        if not auth_result or auth_result.get("mode") == "guest":
            return {"status": "guest", "display": "Guest session"}
        if auth_result.get("authenticated"):
            return {"status": "success", "display": "Login Successful"}
        reason = auth_result.get("reason") or "Authentication timeout"
        return {"status": "failed", "display": f"Login could not be completed because {reason}."}

    def _impact(self, category: str, severity: str) -> str:
        if severity == "Critical":
            return "Users may be unable to complete an important journey on this page."
        if category in ["Functional Bug", "Broken Link"]:
            return "Users may become blocked, confused, or unable to continue."
        if category in ["Visual Regression", "Responsive Layout", "UI Bug"]:
            return "Users may lose trust because the page appears unfinished or difficult to use."
        if category == "Performance":
            return "Users may abandon the page because it appears slow or stuck."
        return "Users may experience confusion or reduced confidence in the website."

    def _client_severity(self, severity: str) -> str:
        if severity in ["Critical", "High"]:
            return "High"
        if severity == "Medium":
            return "Medium"
        return "Low"

    def _health_score(self, summary: dict) -> int:
        score = 100
        score -= int(summary.get("criticalBugs", 0)) * 25
        score -= int(summary.get("highBugs", 0)) * 18
        score -= int(summary.get("mediumBugs", 0)) * 9
        score -= int(summary.get("lowBugs", 0)) * 4
        return max(0, min(100, score))

    def _overall_recommendation(self, summary: dict) -> str:
        score = self._health_score(summary)
        if score >= 90:
            return "The website looks healthy. Keep monitoring it with regular regression tests."
        if score >= 75:
            return "The website is mostly healthy. Fix the listed issues before sharing it with a wider audience."
        if score >= 50:
            return "The website needs attention. Fix the high and medium issues before client review."
        return "The website is not ready for client use. Fix the critical user-facing issues first."

    def _friendly_date(self, value: str) -> str:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d %b %Y, %H:%M UTC")
        except Exception:
            return value

    def _page_name(self, url: str) -> str:
        parsed = urlparse(url)
        return parsed.path.strip("/").replace("-", " ").replace("_", " ").title() or parsed.netloc

    def _display_name(self, url: str, title: str | None) -> str:
        """A distinct, human-friendly name per page. SPAs reuse one <title> for
        every route, so we prefer the URL path segment (e.g. 'License Chatbot')
        and only fall back to the title for the home page."""
        import re
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if path:
            segment = path.split("/")[-1]
            # UUID segment — use the parent path segment or title instead
            if re.match(
                r'^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$',
                segment, re.IGNORECASE,
            ):
                parts = path.split("/")
                parent = parts[-2] if len(parts) >= 2 else ""
                if parent and not re.match(r'^[0-9a-f]{8}', parent, re.IGNORECASE):
                    return parent.replace("-", " ").replace("_", " ").title()
                return (title or "Detail Page").strip()
            return segment.replace("-", " ").replace("_", " ").title()
        return (title or "Home").strip()

    def _dedupe_text(self, text: str) -> str:
        return " ".join(text.lower().split())[:120]

    def _short(self, text: str, max_len: int) -> str:
        return text if len(text) <= max_len else f"{text[:max_len - 3]}..."

    def _label(self, value: str) -> str:
        return "".join([f" {char}" if char.isupper() else char for char in value]).strip().title()

    def _link(self, href: str, label: str) -> str:
        safe_href = html.escape(href, quote=True)
        safe_label = html.escape(label)
        return f'<a href="{safe_href}" color="blue">{safe_label}</a>'

    def _p(self, text: str, style) -> Paragraph:
        value = str(text)
        if "<a href=" not in value:
            value = html.escape(value)
        return Paragraph(value, style)

    def _json_safe(self, value):
        try:
            json.dumps(value)
            return value
        except TypeError:
            return json.loads(json.dumps(value, default=str))
