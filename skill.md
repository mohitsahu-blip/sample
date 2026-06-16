# Brand Content Generator prototype

## Project Overview
A web-based prototype demonstrating a "Canva-style" interface for generating brand-compliant content using LLMs.

## Frontend
- **Technology:** Simple HTML, CSS, JavaScript.
- **Layout:**
  - **Left/Center Pane:** Canva-style workspace.
  - **Prompt Bar:** Dropdown to select content type (Heropage content, Investor Deck, Blog) and an input field for prompts.
  - **File/Image Upload:** Option to upload files and images.
  - **Right Sidebar:** Option to submit Brand Guidelines (PDF format).

## Backend
- **Technology:** Python (e.g., Flask or FastAPI).

## Features & Logic
1. **Heropage Generation**
   - User selects "Heropage content" and writes a prompt.
   - User uploads a Brand Guideline PDF on the right side.
   - Backend takes the prompt + Brand Guideline PDF and uses an LLM to generate heropage content exactly following the brand guidelines.
2. **Investor Deck Generation**
   - User selects "Investor Deck", provides a prompt and Brand Guideline PDF.
   - Backend generates an Investor Deck in PPT format.
3. **Blog Generation**
   - User selects "Generate Blog", provides a prompt and Brand Guideline PDF.
   - Backend generates an attractive blog post.

## Core Workflow & Constraints (STRICT)
- **Brand Compliance:** All generated content MUST strictly follow the uploaded Brand Guideline document.
- **Human-in-the-Loop (HITL) Validation:** 
  - ALWAYS ask the human to validate the generated content.
  - If approved: Make the content downloadable and reveal/enable a "Publish" button (currently a dummy button).
  - If rejected/not validated: Take user feedback, generate again, and repeat the approval process until the human approves it.
- **NO SKIPPING STEPS:** The validation loop is mandatory.
