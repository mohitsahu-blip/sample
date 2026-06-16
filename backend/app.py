import os
import json
import io
import jwt
from datetime import datetime, timedelta
from fastapi import FastAPI, UploadFile, Form, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from PyPDF2 import PdfReader
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
import google.generativeai as genai

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure Gemini with user-provided key
genai.configure(api_key="AIzaSyB7dFxnlOhPsP7Y_zYMnHfCrBzrQfYt6mc")
model = genai.GenerativeModel('gemini-2.5-pro')

def extract_text_from_pdf(pdf_file) -> str:
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text += extracted + "\n"
    return text

@app.post("/generate")
async def generate_content(
    prompt: str = Form(...),
    content_type: str = Form(...),
    guideline_file: UploadFile = File(...)
):
    try:
        if content_type == "deck_image":
            import base64
            image_model = genai.GenerativeModel('gemini-3.1-flash-image-preview')
            image_prompt = f"{prompt}\n\nImportant: Any text included in this image must be strictly in Arabic only. Do not use any other language."
            res = image_model.generate_content(image_prompt)
            part = res.candidates[0].content.parts[0]
            if hasattr(part, 'inline_data') and part.inline_data:
                mime_type = part.inline_data.mime_type
                b64_data = base64.b64encode(part.inline_data.data).decode('utf-8')
                img_html = f'<img src="data:{mime_type};base64,{b64_data}" style="max-width:100%; border-radius:8px;">'
                return {
                    "english": img_html,
                    "arabic": img_html
                }
            else:
                return {
                    "english": "<p>Failed to generate image.</p>",
                    "arabic": "<p>فشل في إنشاء الصورة.</p>"
                }

        # Extract brand guidelines
        guideline_text = extract_text_from_pdf(guideline_file.file)
        
        # Build prompt
        system_instruction = f"""
        You are an expert brand content generator. Your task is to generate {content_type} based on the provided user prompt and strictly following the provided Brand Guidelines.
        You must generate the output in TWO languages: English and Arabic.
        The Arabic content should be appropriate for an RTL (Right-to-Left) layout.
        
        Brand Guidelines:
        {guideline_text}
        
        User Prompt:
        {prompt}
        """

        if content_type == "investor_deck":
            system_instruction += """
            Return the output STRICTLY as a JSON object representing the slides. Do not use markdown blocks for the JSON output. 
            Format:
            {
              "bg_keyword": "A short 2-3 word visual theme keyword for the background image based on the prompt (e.g., 'finance abstract', 'healthcare technology')",
              "slides": [
                {
                  "title_en": "Slide Title English",
                  "content_en": "Slide body text English",
                  "title_ar": "Slide Title Arabic",
                  "content_ar": "Slide body text Arabic"
                }
              ]
            }
            """
        elif content_type == "email_template":
            system_instruction += """
            Return the output STRICTLY as a JSON object containing HTML content for an Email Template. Do not use markdown blocks for the JSON output.
            You must understand the prompt and generate a complete Email layout in HTML.
            If the prompt mentions an image or there is a need to generate an image, use an HTML <img> tag pointing to a dynamic image generator:
            <img src="https://image.pollinations.ai/prompt/[highly-detailed-visual-description-of-the-image]?width=800&height=400&nologo=true" alt="Email Image" style="max-width:100%; border-radius:8px;">
            Format:
            {
              "english": "<div class='email-container' dir='ltr' style='text-align: left;'><h1>Email Subject/Title</h1><p>Content...</p><img src='...'></div>",
              "arabic": "<div class='email-container' dir='rtl' style='text-align: right;'><h1>عنوان البريد الإلكتروني</h1><p>محتوى...</p><img src='...'></div>"
            }
            """
        else:
            system_instruction += """
            Return the output STRICTLY as a JSON object containing HTML content. Do not use markdown blocks for the JSON output.
            Format:
            {
              "english": "<h1>Title</h1><p>Content...</p>",
              "arabic": "<div dir='rtl'><h1>عنوان</h1><p>محتوى...</p></div>"
            }
            """

        response = model.generate_content(system_instruction)
            
        result_text = response.text.strip()
        
        # Clean up markdown code blocks if the model still outputs them
        if result_text.startswith("```json"):
            result_text = result_text[7:-3].strip()
        elif result_text.startswith("```"):
            result_text = result_text[3:-3].strip()
            
        parsed_json = json.loads(result_text)
        
        if content_type == "investor_deck":
            prs = Presentation()
            for slide_data in parsed_json.get("slides", []):
                slide_layout = prs.slide_layouts[1]
                slide = prs.slides.add_slide(slide_layout)
                
                background = slide.background
                fill = background.fill
                fill.solid()
                fill.fore_color.rgb = RGBColor(30, 31, 43)
                
                title = slide.shapes.title
                title.text = f"{slide_data.get('title_en', '')} / {slide_data.get('title_ar', '')}"
                if title.text_frame.paragraphs:
                    title.text_frame.paragraphs[0].font.color.rgb = RGBColor(167, 139, 250)
                
                content = slide.placeholders[1]
                content.text = f"{slide_data.get('content_en', '')}\n\n{slide_data.get('content_ar', '')}"
                for p in content.text_frame.paragraphs:
                    p.font.color.rgb = RGBColor(255, 255, 255)
            
            safe_prompt = "".join(c if c.isalnum() else "_" for c in prompt)[:30]
            prs.save(f"investor_deck_{safe_prompt}.pptx")
            
        return parsed_json

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/refine")
async def refine_content(
    original_prompt: str = Form(...),
    content_type: str = Form(...),
    current_english: str = Form(...),
    current_arabic: str = Form(...),
    feedback: str = Form(...),
    guideline_file: UploadFile = File(...)
):
    try:
        if content_type == "deck_image":
            import base64
            image_model = genai.GenerativeModel('gemini-3.1-flash-image-preview')
            image_prompt = f"Original Request: {original_prompt}\nFeedback for Refinement: {feedback}\n\nPlease generate a new image strictly incorporating the feedback.\nImportant: Any text included in this image must be strictly in Arabic only. Do not use any other language."
            res = image_model.generate_content(image_prompt)
            part = res.candidates[0].content.parts[0]
            if hasattr(part, 'inline_data') and part.inline_data:
                mime_type = part.inline_data.mime_type
                b64_data = base64.b64encode(part.inline_data.data).decode('utf-8')
                img_html = f'<img src="data:{mime_type};base64,{b64_data}" style="max-width:100%; border-radius:8px;">'
                return {
                    "english": img_html,
                    "arabic": img_html
                }
            else:
                return {
                    "english": "<p>Failed to generate image.</p>",
                    "arabic": "<p>فشل في إنشاء الصورة.</p>"
                }

        guideline_text = extract_text_from_pdf(guideline_file.file)
        
        system_instruction = f"""
        You are an expert brand content generator. You previously generated {content_type}.
        The user has provided feedback for refinement. You must apply this feedback strictly while maintaining adherence to the Brand Guidelines.
        Generate the refined output in TWO languages: English and Arabic.
        
        Brand Guidelines:
        {guideline_text}
        
        Original Prompt: {original_prompt}
        
        Current English Content: {current_english}
        Current Arabic Content: {current_arabic}
        
        User Feedback to apply: {feedback}
        """

        if content_type == "investor_deck":
            system_instruction += """
            Return the output STRICTLY as a JSON object representing the slides. Do not use markdown blocks for the JSON output. 
            Format:
            {
              "bg_keyword": "A short 2-3 word visual theme keyword for the background image based on the prompt (e.g., 'finance abstract', 'healthcare technology')",
              "slides": [
                {
                  "title_en": "Slide Title English",
                  "content_en": "Slide body text English",
                  "title_ar": "Slide Title Arabic",
                  "content_ar": "Slide body text Arabic"
                }
              ]
            }
            """
        elif content_type == "email_template":
            system_instruction += """
            Return the output STRICTLY as a JSON object containing HTML content for an Email Template. Do not use markdown blocks for the JSON output.
            You must understand the prompt and generate a complete Email layout in HTML.
            If the prompt mentions an image or there is a need to generate an image, use an HTML <img> tag pointing to a dynamic image generator:
            <img src="https://image.pollinations.ai/prompt/[highly-detailed-visual-description-of-the-image]?width=800&height=400&nologo=true" alt="Email Image" style="max-width:100%; border-radius:8px;">
            Format:
            {
              "english": "<div class='email-container' dir='ltr' style='text-align: left;'><h1>Email Subject/Title</h1><p>Content...</p><img src='...'></div>",
              "arabic": "<div class='email-container' dir='rtl' style='text-align: right;'><h1>عنوان البريد الإلكتروني</h1><p>محتوى...</p><img src='...'></div>"
            }
            """
        else:
            system_instruction += """
            Return the output STRICTLY as a JSON object containing HTML content. Do not use markdown blocks for the JSON output.
            Format:
            {
              "english": "<h1>Title</h1><p>Content...</p>",
              "arabic": "<div dir='rtl'><h1>عنوان</h1><p>محتوى...</p></div>"
            }
            """

        response = model.generate_content(system_instruction)
            
        result_text = response.text.strip()
        
        if result_text.startswith("```json"):
            result_text = result_text[7:-3].strip()
        elif result_text.startswith("```"):
            result_text = result_text[3:-3].strip()
            
        return json.loads(result_text)

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

class PPTXRequest(BaseModel):
    slides: list
    lang: str = "en"
    bg_url: str = None

@app.post("/download_pptx")
async def download_pptx(request: PPTXRequest):
    try:
        prs = Presentation()
        
        bg_image_stream = None
        if request.bg_url:
            import urllib.request
            try:
                req = urllib.request.Request(request.bg_url, headers={'User-Agent': 'Mozilla/5.0'})
                response = urllib.request.urlopen(req)
                bg_image_stream = io.BytesIO(response.read())
            except Exception as e:
                print(f"Failed to download background: {e}")

        for slide_data in request.slides:
            # We'll create two slides per data item (one English, one Arabic) or one combined slide.
            # Let's create one combined slide with two columns for simplicity.
            slide_layout = prs.slide_layouts[1] # Title and Content
            slide = prs.slides.add_slide(slide_layout)
            
            if bg_image_stream:
                bg_image_stream.seek(0)
                pic = slide.shapes.add_picture(bg_image_stream, 0, 0, prs.slide_width, prs.slide_height)
                slide.shapes._spTree.remove(pic._element)
                slide.shapes._spTree.insert(2, pic._element)
            
            title = slide.shapes.title
            content = slide.placeholders[1]
            
            if request.lang == 'en':
                title.text = slide_data.get('title_en', '')
                content.text = slide_data.get('content_en', '')
            else:
                title.text = slide_data.get('title_ar', '')
                content.text = slide_data.get('content_ar', '')
                
            if title.text_frame.paragraphs:
                title.text_frame.paragraphs[0].font.color.rgb = RGBColor(167, 139, 250)
            for p in content.text_frame.paragraphs:
                p.font.color.rgb = RGBColor(255, 255, 255)
            
            background = slide.background
            fill = background.fill
            fill.solid()
            fill.fore_color.rgb = RGBColor(30, 31, 43)
            
        ppt_stream = io.BytesIO()
        prs.save(ppt_stream)
        ppt_stream.seek(0)
        
        return Response(
            content=ppt_stream.read(),
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": "attachment; filename=investor_deck.pptx"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

SECRET_KEY = "humain_secret_key"
ALGORITHM = "HS256"

class AuthRequest(BaseModel):
    email: str
    password: str

@app.post("/api/login")
async def login(request: AuthRequest):
    if request.email == "mohit97sahu@gmail.com" and request.password == "admin":
        payload = {
            "sub": request.email,
            "exp": datetime.utcnow() + timedelta(days=1)
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return {"access_token": token, "token_type": "bearer"}
    else:
        raise HTTPException(status_code=401, detail="Invalid credentials")

import psycopg2

class SignupRequest(BaseModel):
    name: str
    role: str
    email: str
    password: str

@app.post("/api/signup")
async def signup(request: SignupRequest):
    try:
        conn = psycopg2.connect(
            dbname="Humain",
            user="postgres",
            password="root",
            host="localhost",
            port="5432"
        )
        cur = conn.cursor()
        
        # Create table if it doesn't exist
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255),
                role VARCHAR(255),
                email VARCHAR(255) UNIQUE,
                password VARCHAR(255)
            )
        """)
        
        # Insert new user
        try:
            cur.execute(
                "INSERT INTO users (name, role, email, password) VALUES (%s, %s, %s, %s) RETURNING id",
                (request.name, request.role, request.email, request.password)
            )
            new_user_id = cur.fetchone()[0]
            conn.commit()
        except psycopg2.errors.UniqueViolation:
            conn.rollback()
            raise HTTPException(status_code=400, detail="Email already registered")
        finally:
            cur.close()
            conn.close()
            
        payload = {
            "sub": request.email,
            "user_id": new_user_id,
            "exp": datetime.utcnow() + timedelta(days=1)
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return {"access_token": token, "token_type": "bearer"}
    except Exception as e:
        print(f"Database error: {e}")
        if not isinstance(e, HTTPException):
            raise HTTPException(status_code=500, detail="Internal server error during signup")
        raise e

class ChatRequest(BaseModel):
    message: str

@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    from fastapi.responses import StreamingResponse as SR
    import asyncio

    async def token_stream():
        try:
            response = model.generate_content(request.message, stream=True)
            for chunk in response:
                if chunk.text:
                    yield f"data: {json.dumps({'text': chunk.text})}\n\n"
                    await asyncio.sleep(0)
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return SR(
        token_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
