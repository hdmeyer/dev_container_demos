"""
FastAPI service for accepting requests and enqueueing messages to RabbitMQ.
"""
import os
import json
from typing import Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
import pika
import logging

try:
    from azure.servicebus import ServiceBusClient, ServiceBusMessage
    AZURE_SB_AVAILABLE = True
except ImportError:
    AZURE_SB_AVAILABLE = False

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DevContainer Demo API", version="1.0.0")

# Configuration
MESSAGE_BROKER = os.getenv("MESSAGE_BROKER", "servicebus")  # rabbitmq or servicebus

# RabbitMQ Configuration
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "message-queue")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")
QUEUE_NAME = os.getenv("QUEUE_NAME", "demo-queue")

# Azure Service Bus Configuration
SERVICE_BUS_CONNECTION_STRING = os.getenv("SERVICE_BUS_CONNECTION_STRING")
SERVICE_BUS_QUEUE_NAME = os.getenv("SERVICE_BUS_QUEUE_NAME", "queue.1")


class ImageGenerationRequest(BaseModel):
    prompt: str
    size: Optional[str] = "1024x1024"


class DocumentSummaryRequest(BaseModel):
    document_url: str


def get_rabbitmq_connection():
    """Create a RabbitMQ connection."""
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
    parameters = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials
    )
    return pika.BlockingConnection(parameters)


def send_message_to_servicebus(message_type: str, payload: dict):
    """Send a message to Azure Service Bus queue."""
    if not AZURE_SB_AVAILABLE or not SERVICE_BUS_CONNECTION_STRING:
        raise Exception("Azure Service Bus not available or not configured")
    
    message_body = {
        "type": message_type,
        "payload": payload
    }
    
    servicebus_client = ServiceBusClient.from_connection_string(SERVICE_BUS_CONNECTION_STRING)
    with servicebus_client:
        sender = servicebus_client.get_queue_sender(queue_name=SERVICE_BUS_QUEUE_NAME)
        with sender:
            message = ServiceBusMessage(json.dumps(message_body))
            sender.send_messages(message)
    
    logger.info(f"Message sent to Service Bus: {message_type}")


def send_message_to_rabbitmq(message_type: str, payload: dict):
    """Send a message to RabbitMQ queue."""
    connection = get_rabbitmq_connection()
    channel = connection.channel()
    
    # Declare the queue (creates it if it doesn't exist)
    channel.queue_declare(queue=QUEUE_NAME, durable=True)
    
    message_body = {
        "type": message_type,
        "payload": payload
    }
    
    # Publish message with persistence
    channel.basic_publish(
        exchange="",
        routing_key=QUEUE_NAME,
        body=json.dumps(message_body),
        properties=pika.BasicProperties(delivery_mode=2)  # Make message persistent
    )
    
    connection.close()
    logger.info(f"Message sent to RabbitMQ: {message_type}")


def send_message_to_queue(message_type: str, payload: dict):
    """Send a message to the configured message broker."""
    try:
        if MESSAGE_BROKER == "servicebus":
            send_message_to_servicebus(message_type, payload)
        else:
            send_message_to_rabbitmq(message_type, payload)
            
    except Exception as e:
        logger.error(f"Failed to send message to queue: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to enqueue message: {str(e)}")


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "service": "DevContainer Demo API",
        "status": "running",
        "version": "1.0.0"
    }


@app.post("/generate-image")
async def generate_image(request: ImageGenerationRequest):
    """
    Endpoint to request image generation.
    Enqueues the request to Service Bus for async processing.
    """
    payload = {
        "prompt": request.prompt,
        "size": request.size
    }
    
    send_message_to_queue("generate_image", payload)
    
    return {
        "status": "accepted",
        "message": "Image generation request queued",
        "request_id": "generated_id_here"  # In production, generate a unique ID
    }


@app.post("/summarize-document")
async def summarize_document(file: UploadFile = File(...)):
    """
    Endpoint to request document summarization.
    Enqueues the request to Service Bus for async processing.
    """
    # Read file content
    try:
        content = await file.read()
        
        payload = {
            "filename": file.filename,
            "content_type": file.content_type,
            "content": content.decode("utf-8") if file.content_type == "text/plain" else None,
            # For binary files, you'd upload to blob storage first and pass the URL
        }
        
        send_message_to_queue("summarize_document", payload)
        
        return {
            "status": "accepted",
            "message": "Document summarization request queued",
            "filename": file.filename,
            "request_id": "generated_id_here"
        }
    except Exception as e:
        logger.error(f"Failed to process document: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Failed to process document: {str(e)}")


@app.get("/health")
async def health():
    """Detailed health check with dependency status."""
    health_status = {
        "api": "healthy",
        "rabbitmq": "unknown"
    }
    
    # Check RabbitMQ connection
    try:
        connection = get_rabbitmq_connection()
        connection.close()
        health_status["rabbitmq"] = "connected"
    except Exception as e:
        health_status["rabbitmq"] = f"error: {str(e)}"
    
    return health_status


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
