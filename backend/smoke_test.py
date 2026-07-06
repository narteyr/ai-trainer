"""Standalone smoke test: drives the running API end-to-end over HTTP."""

import io
import time

import fitz
import httpx

BASE = "http://localhost:8000"


def make_pdf() -> bytes:
    doc = fitz.open()
    pages = [
        ("GTP Business Overview", "GTP model overview. Direct vs indirect fulfillment."),
        ("Validation Rule", "The End Client ID must be entered. It must match the End Customer."),
        ("Creating a Contract", "Step 1: Select Transaction Indicator = GTP. Step 2: Enter End Client ID."),
    ]
    for title, body in pages:
        p = doc.new_page()
        p.insert_text((72, 72), title, fontsize=18)
        p.insert_text((72, 110), body, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def main() -> None:
    with httpx.Client(timeout=60) as c:
        print("health:", c.get(f"{BASE}/api/health").json())
        print("config:", c.get(f"{BASE}/api/generation/config").json())

        up = c.post(
            f"{BASE}/api/documents/upload",
            files={"file": ("smoke.pdf", make_pdf(), "application/pdf")},
        ).json()
        print("upload:", up)

        job = c.post(
            f"{BASE}/api/jobs",
            json={
                "document_id": up["document_id"],
                "audience": "Key users",
                "training_goal": "Teach GTP contract configuration",
                "outputs": ["pptx", "speaker_notes", "quiz"],
            },
        ).json()
        print("job:", job)
        job_id = job["job_id"]

        status = {}
        for _ in range(60):
            status = c.get(f"{BASE}/api/jobs/{job_id}").json()
            print(f"  -> {status['progress']:>3}% {status['status']}: {status['current_step']}")
            if status["status"] in ("completed", "failed"):
                break
            time.sleep(0.5)

        assert status["status"] == "completed", status
        preview = c.get(f"{BASE}/api/jobs/{job_id}/preview").json()
        print("slides:", len(preview["deck"]["slides"]))
        print("validation valid:", preview["validation"]["valid"])

        out = c.get(f"{BASE}/api/jobs/{job_id}/output")
        print("output bytes:", len(out.content), "content-type:", out.headers.get("content-type"))
        assert out.content[:2] == b"PK", "not a valid pptx/zip"
        print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
