"""
Creative Task Service: Handles AI-based processing using Azure OpenAI.
Implements image generation (DALL-E) and document summarization (GPT).
Stores outputs in Azure Blob Storage.
"""
import os
import logging
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from openai import AzureOpenAI
from azure.storage.blob import BlobServiceClient, ContentSettings
import requests

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Creative Task Service", version="1.0.0")

# Configuration
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")
AZURE_OPENAI_DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4")
AZURE_OPENAI_DALLE_DEPLOYMENT = os.getenv("AZURE_OPENAI_DALLE_DEPLOYMENT", "dall-e-3")

AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
AZURE_STORAGE_CONTAINER_NAME = os.getenv("AZURE_STORAGE_CONTAINER_NAME", "outputs")

# Initialize Azure OpenAI client
client = None
if AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY:
    client = AzureOpenAI(
        azure_endpoint=AZURE_OPENAI_ENDPOINT,
        api_key=AZURE_OPENAI_API_KEY,
        api_version=AZURE_OPENAI_API_VERSION
    )


class ImageGenerationRequest(BaseModel):
    prompt: str
    size: Optional[str] = "1024x1024"


class DocumentSummaryRequest(BaseModel):
    content: str
    filename: Optional[str] = "document.txt"


def upload_to_blob_storage(data: bytes, filename: str, content_type: str = "application/octet-stream") -> str:
    """Upload data to Azure Blob Storage and return the URL."""
    if not AZURE_STORAGE_CONNECTION_STRING or "your-account" in AZURE_STORAGE_CONNECTION_STRING:
        logger.warning("Azure Storage not configured properly, skipping upload")
        return f"local://{filename}"
    
    try:
        blob_service_client = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
        container_client = blob_service_client.get_container_client(AZURE_STORAGE_CONTAINER_NAME)
        
        # Create container if it doesn't exist
        try:
            container_client.create_container()
        except Exception:
            pass  # Container already exists
        
        # Generate unique blob name
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        blob_name = f"{timestamp}_{filename}"
        
        # Upload the blob
        blob_client = container_client.get_blob_client(blob_name)
        blob_client.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type)
        )
        
        blob_url = blob_client.url
        logger.info(f"Uploaded to blob storage: {blob_url}")
        return blob_url
    
    except Exception as e:
        logger.error(f"Failed to upload to blob storage: {str(e)}")
        raise


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "service": "Creative Task Service",
        "status": "running",
        "version": "1.0.0"
    }


@app.post("/generate-image")
async def generate_image(request: ImageGenerationRequest):
    """
    Generate an image using Azure OpenAI DALL-E.
    Returns the blob storage URL of the generated image.
    """
    if not client:
        raise HTTPException(status_code=500, detail="Azure OpenAI not configured")
    
    try:
        logger.info(f"Generating image with prompt: {request.prompt}")
        
        # Generate image using DALL-E
        response = client.images.generate(
            model=AZURE_OPENAI_DALLE_DEPLOYMENT,
            prompt=request.prompt,
            size=request.size,
            n=1
        )
        
        # Get the image URL from the response
        image_url = response.data[0].url
        logger.info(f"Image generated: {image_url}")
        
        # Download the image
        image_response = requests.get(image_url)
        image_data = image_response.content
        
        # Create a unique filename with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        safe_prompt = "".join(c for c in request.prompt if c.isalnum() or c in (' ', '-', '_')).rstrip()
        safe_prompt = safe_prompt.replace(' ', '_')[:50]  # Limit length
        local_filename = f"{timestamp}_{safe_prompt}.png"
        local_path = f"/app/outputs/{local_filename}"
        
        # Create outputs directory if it doesn't exist
        import os
        os.makedirs("/app/outputs", exist_ok=True)
        
        # Save the image locally (this will be in your workspace's generated_images folder)
        with open(local_path, "wb") as f:
            f.write(image_data)
        logger.info(f"Image saved to workspace: ./generated_images/{local_filename}")
        
        # Try to upload to blob storage (will skip if not configured)
        try:
            blob_url = upload_to_blob_storage(image_data, local_filename, "image/png")
        except Exception as e:
            logger.warning(f"Blob storage upload failed: {e}")
            blob_url = f"local://generated_images/{local_filename}"
        
        return {
            "status": "success",
            "prompt": request.prompt,
            "original_azure_url": image_url,
            "local_filename": local_filename,
            "workspace_path": f"./generated_images/{local_filename}",
            "blob_url": blob_url,
            "size": request.size
        }
    
    except Exception as e:
        logger.error(f"Image generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Image generation failed: {str(e)}")


@app.post("/summarize-document")
async def summarize_document(request: DocumentSummaryRequest):
    """
    Summarize a document using Azure OpenAI GPT.
    Returns the summary text and stores it in blob storage.
    """
    if not client:
        raise HTTPException(status_code=500, detail="Azure OpenAI not configured")
    
    try:
        logger.info(f"Summarizing document: {request.filename}")
        
        # Create the prompt for summarization
        messages = [
            {
                "role": "system",
                "content": "You are a helpful assistant that creates concise summaries of documents."
            },
            {
                "role": "user",
                "content": f"Please summarize the following document:\n\n{request.content}"
            }
        ]
        
        # Generate summary using GPT
        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT_NAME,
            messages=messages,
            temperature=0.7,
            max_tokens=500
        )
        
        summary = response.choices[0].message.content
        logger.info(f"Document summarized successfully")
        
        # Upload summary to blob storage
        summary_data = summary.encode("utf-8")
        filename = f"summary_{request.filename}.txt"
        blob_url = upload_to_blob_storage(summary_data, filename, "text/plain")
        
        return {
            "status": "success",
            "filename": request.filename,
            "summary": summary,
            "summary_url": blob_url
        }
    
    except Exception as e:
        logger.error(f"Document summarization failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Document summarization failed: {str(e)}")


@app.get("/health")
async def health():
    """Detailed health check with dependency status."""
    health_status = {
        "api": "healthy",
        "azure_openai": "configured" if client else "not configured",
        "blob_storage": "configured" if AZURE_STORAGE_CONNECTION_STRING else "not configured"
    }
    
    return health_status


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
