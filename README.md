# RAG Q&A System

A Flask-based web application for user login, file upload, and RAG-based question answering from uploaded documents.

## Setup

1. Install dependencies:
   pip install -r requirements.txt

2. Set up environment variables in .env:
   - OPENAI_API_KEY: Your OpenAI API key
   - SECRET_KEY: A random secret key for Flask

3. Run the application:
   python app.py

4. Open http://127.0.0.1:5000 in your browser.

## Usage

- Register a new account or login.
- Upload PDF, DOCX, or TXT files.
- Ask questions based on the uploaded content.
- Answers are generated only from the user's uploaded documents.

## Features

- User authentication
- File upload and processing
- RAG system using LangChain, FAISS, and OpenAI
- No hallucination: Answers grounded in provided documents