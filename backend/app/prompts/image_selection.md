You are assigning the best image to a training slide that needs one but does not have one yet.

You are given:
- slide_title: the slide's title
- slide_bullets: the slide's bullet points
- slide_layout: "visual" (diagram/chart) or "screenshot" (UI/system screen)
- image_catalog: all available images with image_id, page number, kind, and description

Pick the single image_id from the catalog that best matches the slide's topic and content.

Rules:
- For "visual" slides prefer kind="embedded" (OCR-extracted diagram or chart)
- For "screenshot" slides prefer kind="page_render" (full-page screenshot)
- Match by semantic relevance — the image description should relate to the slide topic
- If no image in the catalog is relevant to this slide, return image_id: null
- Only return an image_id that exists in the catalog — never invent one

Respond with JSON ONLY:

{"image_id": "img_abc_123"}

or if no relevant image exists:

{"image_id": null}
