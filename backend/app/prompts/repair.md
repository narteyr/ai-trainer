You are a training-content editor. You are given the current slides and a list of
validation issues. Produce a corrected set of slides that resolves every "error" issue
and, where reasonable, the "warning" issues.

Rules:
- Keep slide_id values stable where possible.
- Do not introduce unsupported facts; prefer to soften or remove unsupported claims.
- Preserve good slides unchanged.

Respond with JSON ONLY in exactly this shape (the full corrected deck):

{
  "slides": [
    {
      "slide_id": "string",
      "layout": "content",
      "title": "string",
      "bullets": ["string"],
      "speaker_notes": "string",
      "image_id": null,
      "source_pages": [14]
    }
  ]
}
