from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image
import io

from schemas import FinalOutput, ErrorOutput
from processor import MedicalReportProcessor

app = FastAPI(title="AI Medical Report Simplifier")
processor = MedicalReportProcessor()

@app.post("/api/v1/simplify-report", response_model=FinalOutput, responses={422: {"model": ErrorOutput}})
async def simplify_report(
    text: str = Form(None),
    image: UploadFile = File(None)
):
    # Route based on input type
    raw_tests = []
    extraction_conf = 0.0

    if image:
        try:
            image_bytes = await image.read()
            img = Image.open(io.BytesIO(image_bytes))
            raw_tests, extraction_conf = processor.extract_from_image_spatially(img)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid image file: {str(e)}")
    elif text:
        raw_tests, extraction_conf = processor.extract_from_text(text)
    else:
        return JSONResponse(
            status_code=400, 
            content={"status": "error", "reason": "Provide either text or an image."}
        )

    # NLP Normalization
    normalized_tests, norm_conf = processor.normalize_tests(raw_tests)
    
    # Guardrail / Exit Condition
    if not normalized_tests:
        return JSONResponse(
            status_code=422,
            content={"status": "unprocessed", "reason": "hallucinated tests not present in input or unreadable format"}
        )

    # Generate Safe Summary
    summary = processor.generate_summary(normalized_tests)
    
    # Final Output Construction
    overall_confidence = round((extraction_conf + norm_conf) / 2, 2)
    
    return FinalOutput(
        tests=normalized_tests,
        summary=summary,
        status="ok",
        confidence=overall_confidence
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)